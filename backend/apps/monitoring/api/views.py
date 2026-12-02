"""REST controllers for public dashboards, the map and the staff node dashboard."""
from __future__ import annotations

from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.services import config

from ..services import analytics, operations, state, zones
from ..services.nodes import nodes_in_city, public_nodes

P = OpenApiParameter
MAP_CACHE_SECONDS = 10


def _param(request, default="pm25") -> str:
    key = request.query_params.get("param", default)
    if key not in config.parameters():
        raise ValidationError({"param": f"unknown parameter {key!r}"})
    return key


def _int(request, name, default, lo, hi) -> int:
    try:
        value = int(request.query_params.get(name, default))
    except ValueError as exc:
        raise ValidationError({name: "must be an integer"}) from exc
    return max(lo, min(hi, value))


class OverviewView(APIView):
    @extend_schema(tags=["dashboards"], summary="Network KPIs and current city summaries",
                   responses=OpenApiTypes.OBJECT)
    def get(self, request):
        data = cache.get_or_set("overview:v1", analytics.overview, MAP_CACHE_SECONDS)
        return Response(data)


class MapStateView(APIView):
    @extend_schema(
        tags=["map"], summary="Node/city state and coloured zones for the map", responses=OpenApiTypes.OBJECT,
        parameters=[
            P("when", str, description="Time window key from config/app.yaml: now, 1h, 3h, 6h, 12h, 1d, 2d, 3d, 1w, 2w, 1m"),
            P("mode", str, enum=["snapshot", "window"], description="State at that moment, or average over the period"),
            P("source", str, enum=["measured", "forecast"]),
            P("horizon", int, description="Forecast hours ahead (source=forecast, when=now)"),
            P("zones", str, description="Comma separated parameters to build zones for (default temperature,pm25,pm10)"),
            P("at", OpenApiTypes.DATETIME, description="Explicit ISO time instead of `when`"),
        ])
    def get(self, request):
        when = request.query_params.get("when", "now")
        mode = request.query_params.get("mode", "snapshot")
        source = request.query_params.get("source", "measured")
        horizon = _int(request, "horizon", 6, 1, 72)
        at = request.query_params.get("at")
        zone_params = [z for z in request.query_params.get("zones", "temperature,pm25,pm10").split(",") if z]
        unknown = [z for z in zone_params if z not in config.parameters()]
        if unknown or mode not in ("snapshot", "window") or source not in ("measured", "forecast"):
            raise ValidationError("invalid query parameters")
        key = f"map:v1:{when}:{mode}:{source}:{horizon}:{at}:{','.join(zone_params)}"

        def build():
            try:
                if source == "forecast":
                    from apps.forecasting.services.map_state import forecast_state

                    data = forecast_state(when, horizon, at)
                else:
                    data = state.measured_state(when, mode, at)
            except ValueError as exc:
                raise ValidationError(str(exc)) from exc
            data["zones"] = {p: zones.zones_geojson(p, data) for p in zone_params}
            return data

        return Response(cache.get_or_set(key, build, MAP_CACHE_SECONDS))


class NodeListView(APIView):
    @extend_schema(tags=["nodes"], summary="Public nodes with their current reading", responses=OpenApiTypes.OBJECT,
                   operation_id="nodes_list")
    def get(self, request):
        current = cache.get_or_set("map:v1:now:snapshot:nodes", lambda: state.measured_state("now"), MAP_CACHE_SECONDS)
        return Response({"nodes": current["nodes"], "generated_at": current["generated_at"]})


class NodeDetailView(APIView):
    @extend_schema(tags=["nodes"], summary="One node: current values and 24 h statistics", responses=OpenApiTypes.OBJECT)
    def get(self, request, name):
        node = next((n for n in public_nodes() if n.name == name), None)
        if node is None:
            raise NotFound("node not found")
        current = state.measured_state("now")
        entry = next(n for n in current["nodes"] if n["name"] == name)
        end = timezone.now()
        stats = {}
        for key, p in config.parameters().items():
            if p.get("public"):
                stats[key] = analytics.summarize(analytics.series([node], key, end - timedelta(hours=24), end, 3600))
        return Response({"node": {**node.as_dict(), "meta": None}, "current": entry, "stats_24h": stats})


class TimeSeriesView(APIView):
    @extend_schema(
        tags=["dashboards"], summary="Bucketed time series for a node or a city", responses=OpenApiTypes.OBJECT,
        parameters=[P("param", str), P("node", str), P("city", str),
                    P("period", str, enum=list(analytics.PERIODS)), P("start", OpenApiTypes.DATETIME),
                    P("end", OpenApiTypes.DATETIME), P("bucket", int, description="seconds")])
    def get(self, request):
        param = _param(request)
        node_name, city = request.query_params.get("node"), request.query_params.get("city")
        if node_name:
            nodes = [n for n in public_nodes() if n.name == node_name]
        elif city:
            if not config.city(city):
                raise ValidationError({"city": "unknown city"})
            nodes = nodes_in_city(city)
        else:
            nodes = public_nodes()
        end = parse_datetime(request.query_params["end"]) if request.query_params.get("end") else timezone.now()
        if request.query_params.get("start"):
            start = parse_datetime(request.query_params["start"])
        else:
            period = request.query_params.get("period", "24h")
            if period not in analytics.PERIODS:
                raise ValidationError({"period": "unknown period"})
            start = end - timedelta(hours=analytics.PERIODS[period])
        if not start or not end or start >= end:
            raise ValidationError("invalid start/end")
        bucket = _int(request, "bucket", 0, 0, 86400) or None
        points = analytics.series(nodes, param, start, end, bucket) if nodes else []
        return Response({"param": param, "node": node_name, "city": city, "start": start, "end": end,
                         "nodes": [n.name for n in nodes], "points": points, "summary": analytics.summarize(points)})


class TimeSeriesByNodeView(APIView):
    @extend_schema(
        tags=["dashboards"], summary="Bucketed time series of every public node (one series per node)",
        responses=OpenApiTypes.OBJECT, parameters=[P("param", str), P("period", str, enum=list(analytics.PERIODS))])
    def get(self, request):
        param = _param(request)
        period = request.query_params.get("period", "24h")
        if period not in analytics.PERIODS:
            raise ValidationError({"period": "unknown period"})

        def build():
            end = timezone.now()
            start = end - timedelta(hours=analytics.PERIODS[period])
            bucket = analytics.auto_bucket(analytics.PERIODS[period])
            nodes = analytics.dashboard_nodes()
            series = {n.name: analytics.series([n], param, start, end, bucket) for n in nodes}
            return {"param": param, "period": period, "start": start, "end": end, "bucket": bucket,
                    "node_list": [{"name": n.name, "label": n.label, "city": n.city} for n in nodes],
                    "nodes": series}

        return Response(cache.get_or_set(f"ts-nodes:v1:{param}:{period}", build, 30))


class DailyView(APIView):
    @extend_schema(tags=["dashboards"], summary="Daily mean per city and per node", responses=OpenApiTypes.OBJECT,
                   parameters=[P("param", str), P("days", int)])
    def get(self, request):
        param, days = _param(request), _int(request, "days", 30, 1, 365)
        return Response(cache.get_or_set(f"daily:v2:{param}:{days}", lambda: analytics.daily_by_city(param, days), 300))


class DiurnalView(APIView):
    @extend_schema(tags=["dashboards"], summary="Average by hour of day per city and per node", responses=OpenApiTypes.OBJECT,
                   parameters=[P("param", str), P("days", int)])
    def get(self, request):
        param, days = _param(request), _int(request, "days", 14, 1, 365)
        return Response(cache.get_or_set(f"diurnal:v2:{param}:{days}", lambda: analytics.diurnal_by_city(param, days), 300))


class ExceedanceView(APIView):
    @extend_schema(tags=["dashboards"], summary="Hours above the WHO guideline per city and day",
                   responses=OpenApiTypes.OBJECT, parameters=[P("param", str), P("days", int)])
    def get(self, request):
        param, days = _param(request), _int(request, "days", 30, 1, 365)
        if param not in ("pm25", "pm10"):
            raise ValidationError({"param": "exceedances are defined for pm25 and pm10"})
        return Response(cache.get_or_set(f"exc:{param}:{days}", lambda: analytics.exceedances(param, days), 300))


class StaffNodeHealthView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Operational health of every node (24 h)", responses=OpenApiTypes.OBJECT,
                   operation_id="staff_nodes_list")
    def get(self, request):
        return Response({"nodes": operations.node_health(_int(request, "hours", 24, 1, 720))})


class StaffNodeDetailView(APIView):
    permission_classes = [IsAdminUser]

    @extend_schema(tags=["staff"], summary="Node dashboard: health, hourly counts, recent payloads",
                   responses=OpenApiTypes.OBJECT)
    def get(self, request, name):
        data = operations.node_detail(name)
        if data is None:
            raise NotFound("node not found")
        return Response(data)
