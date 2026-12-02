"""Public forecast charts and the staff ML console API."""
from __future__ import annotations

import csv
import io

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.services import config
from apps.core.services.config import FORECAST_PARAMS
from apps.monitoring.services.nodes import nodes_in_city, public_nodes

from ..models import ForecastRun, TrainingJob
from ..services import forecast_service, ml_bridge, training_service

P = OpenApiParameter


class PublicForecastView(APIView):
    @extend_schema(tags=["forecasts"], summary="72 h forecast for a node or a city (newest run)",
                   parameters=[P("param", str, enum=list(FORECAST_PARAMS)), P("node", str), P("city", str)],
                   responses=OpenApiTypes.OBJECT)
    def get(self, request):
        param = request.query_params.get("param", "pm25")
        if param not in FORECAST_PARAMS:
            raise ValidationError({"param": f"forecasts are published for {', '.join(FORECAST_PARAMS)}"})
        node, city = request.query_params.get("node"), request.query_params.get("city")
        if node:
            names = [n.name for n in public_nodes() if n.name == node]
        elif city:
            if not config.city(city):
                raise ValidationError({"city": "unknown city"})
            names = [n.name for n in nodes_in_city(city)]
        else:
            raise ValidationError("node or city is required")
        data = forecast_service.node_series(names, param)
        return Response({"param": param, "node": node, "city": city, **data})


# ---------------------------------------------------------------- staff
class RunSerializer(serializers.ModelSerializer):
    requested_by = serializers.CharField(source="requested_by.username", default=None, read_only=True)

    class Meta:
        model = ForecastRun
        fields = ["id", "created_at", "started_at", "finished_at", "status", "trigger", "requested_by",
                  "model_version", "origin", "history_days", "points", "duration_ms", "aliases", "error"]


class RunDetailSerializer(RunSerializer):
    class Meta(RunSerializer.Meta):
        fields = RunSerializer.Meta.fields + ["eligibility"]


class RunRequestSerializer(serializers.Serializer):
    model_version = serializers.CharField(required=False, allow_blank=True, default="")
    history_days = serializers.IntegerField(required=False, min_value=8, max_value=120)


class TrainingJobSerializer(serializers.ModelSerializer):
    requested_by = serializers.CharField(source="requested_by.username", default=None, read_only=True)

    class Meta:
        model = TrainingJob
        fields = ["id", "created_at", "started_at", "finished_at", "status", "requested_by", "source",
                  "history_days", "activate", "rows", "sensors", "model_version", "activated", "log"]
        read_only_fields = [f for f in fields if f not in ("source", "history_days", "activate")]


class StaffRunsView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Forecast runs (newest first)", responses=RunSerializer(many=True))
    def get(self, request):
        return Response(RunSerializer(ForecastRun.objects.select_related("requested_by")[:100], many=True).data)

    @extend_schema(tags=["staff"], summary="Generate a new forecast now (queued for the worker)",
                   request=RunRequestSerializer, responses={202: RunSerializer})
    def post(self, request):
        s = RunRequestSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        version = s.validated_data.get("model_version") or ""
        if version:
            try:
                ml_bridge.registry().manifest(version)
            except Exception as exc:
                raise ValidationError({"model_version": str(exc)}) from exc
        run = forecast_service.request_run(ForecastRun.Trigger.MANUAL, request.user, version,
                                           s.validated_data.get("history_days"))
        return Response(RunSerializer(run).data, status=status.HTTP_202_ACCEPTED)


class StaffRunDetailView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="One run with eligibility and per-node/param summary",
                   responses=OpenApiTypes.OBJECT)
    def get(self, request, pk):
        run = ForecastRun.objects.filter(pk=pk).first()
        if run is None:
            raise NotFound()
        summary = {}
        for p in run.forecast_points.all().order_by("horizon_hour"):
            item = summary.setdefault(f"{p.node_name}|{p.param}", {
                "node": p.node_name, "param": p.param, "model_name": p.model_name,
                "release_status": p.release_status, "first": p.value, "h24": None, "h72": None,
                "min": p.value, "max": p.value})
            item["min"], item["max"] = min(item["min"], p.value), max(item["max"], p.value)
            if p.horizon_hour == 24:
                item["h24"] = p.value
            if p.horizon_hour == 72:
                item["h72"] = p.value
        return Response({**RunDetailSerializer(run).data, "series": list(summary.values())})


class StaffRunSeriesView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="All points of a run for one node/parameter", responses=OpenApiTypes.OBJECT,
                   parameters=[P("node", str), P("param", str)])
    def get(self, request, pk):
        run = ForecastRun.objects.filter(pk=pk).first()
        if run is None:
            raise NotFound()
        qs = run.forecast_points.filter(node_name=request.query_params.get("node", ""),
                                        param=request.query_params.get("param", "pm25")).order_by("timestamp")
        return Response({"run": run.pk, "origin": run.origin, "points": [forecast_service._point_dict(p) for p in qs]})


class StaffModelsView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Model versions in the registry", responses=OpenApiTypes.OBJECT)
    def get(self, request):
        reg = ml_bridge.registry()
        return Response({"active": reg.active_version(), "versions": reg.list_versions(),
                         "aliases": ml_bridge.aliases()})


class StaffModelActivateView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Activate a model version", request=None, responses=OpenApiTypes.OBJECT)
    def post(self, request, version):
        reg = ml_bridge.registry()
        try:
            reg.load(version)          # verifies integrity before activating
            reg.activate(version)
        except Exception as exc:
            raise ValidationError({"version": str(exc)}) from exc
        run = forecast_service.request_run(ForecastRun.Trigger.MANUAL, request.user)
        return Response({"active": version, "queued_run": run.pk})


class StaffModelMetricsView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Held-out test metrics, interval coverage and feature importance",
                   responses=OpenApiTypes.OBJECT)
    def get(self, request, version):
        reg = ml_bridge.registry()
        try:
            manifest = reg.manifest(version)
        except Exception as exc:
            raise NotFound(str(exc)) from exc
        out_dir = reg.models_dir / version / "outputs"

        def read(name, keep=None, limit=None):
            path = out_dir / name
            if not path.is_file():
                return []
            rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
            rows = [r for r in rows if keep is None or keep(r)]
            return rows[:limit] if limit else rows

        metrics = read("model_metrics.csv", lambda r: r.get("stage") in ("test", "test_interval_coverage"))
        selection = read("model_selection_validation.csv")
        importance = []
        by_target: dict = {}
        for r in read("feature_importance.csv"):
            if len(by_target.setdefault(r["target"], [])) < 8:
                by_target[r["target"]].append(r)
        for rows in by_target.values():
            importance.extend(rows)
        targets = {t: {k: v for k, v in info.items() if k in (
            "champion_name", "best_ml_name", "release_status", "release_reason", "calibration",
            "sensor_categories", "final_training_rows", "unit", "label")}
            for t, info in (manifest.get("targets") or {}).items()}
        return Response({"version": version, "created_at_utc": manifest.get("created_at_utc"),
                         "source_data_cutoff": manifest.get("source_data_cutoff"),
                         "split": manifest.get("split"), "targets": targets,
                         "skipped_targets": manifest.get("skipped_targets", {}),
                         "library_versions": manifest.get("library_versions"),
                         "metrics": metrics, "selection": selection, "importance": importance})


class StaffTrainingView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Training jobs", responses=TrainingJobSerializer(many=True))
    def get(self, request):
        return Response(TrainingJobSerializer(TrainingJob.objects.select_related("requested_by")[:50], many=True).data)

    @extend_schema(tags=["staff"], summary="Retrain the model (queued for the worker, takes minutes)",
                   request=TrainingJobSerializer, responses={202: TrainingJobSerializer})
    def post(self, request):
        s = TrainingJobSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if TrainingJob.objects.filter(status__in=["queued", "running"]).exists():
            raise ValidationError("a training job is already queued or running")
        job = training_service.request_training(request.user, s.validated_data.get("source", "db"),
                                                s.validated_data.get("history_days"),
                                                s.validated_data.get("activate", True))
        return Response(TrainingJobSerializer(job).data, status=status.HTTP_202_ACCEPTED)
