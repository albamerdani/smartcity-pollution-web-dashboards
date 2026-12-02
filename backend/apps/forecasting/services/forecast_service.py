"""Run forecasts and query stored predictions."""
from __future__ import annotations

import logging
import math
import time
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.core.services import config

from ..models import ForecastPoint, ForecastRun, JobStatus
from . import ml_bridge

log = logging.getLogger("forecasting.service")


def _clean(value):
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def request_run(trigger: str = ForecastRun.Trigger.MANUAL, user=None, model_version: str = "",
                history_days: int | None = None) -> ForecastRun:
    days = history_days or int((config.ml_runtime().get("forecast") or {}).get("history_days", 21))
    return ForecastRun.objects.create(trigger=trigger, requested_by=user, model_version=model_version or "",
                                      history_days=days, status=JobStatus.QUEUED)


def execute_run(run: ForecastRun) -> ForecastRun:
    """Load history, forecast every eligible node and store the points."""
    from smartcity_ml.service import forecast_network

    started = time.monotonic()
    run.status, run.started_at = JobStatus.RUNNING, timezone.now()
    run.save(update_fields=["status", "started_at"])
    try:
        version, bundle = ml_bridge.registry().load(run.model_version or None)
        tz = ml_bridge.model_timezone(bundle["config"])
        frame = ml_bridge.load_history(bundle["config"], run.history_days)
        result = forecast_network(bundle, frame, ml_bridge.aliases())
        points = []
        for row in result.forecasts.itertuples(index=False):
            value = _clean(row.prediction)
            if value is None or not row.param:
                continue
            points.append(ForecastPoint(
                run=run, node_name=row.sensor_id, param=row.param, target=row.target,
                timestamp=ml_bridge.to_aware(row.timestamp, tz), horizon_hour=int(row.horizon_hour),
                value=value, lower_80=_clean(row.lower_80), upper_80=_clean(row.upper_80),
                lower_95=_clean(row.lower_95), upper_95=_clean(row.upper_95),
                model_name=row.model_name, release_status=row.release_status,
            ))
        eligibility = []
        if not result.eligibility.empty:
            cols = [c for c in ("sensor_id", "model_sensor_id", "target", "param", "eligibility_reason",
                                "age_hours", "recent_coverage", "last_valid") if c in result.eligibility]
            for rec in result.eligibility[cols].to_dict("records"):
                eligibility.append({k: (str(v) if k == "last_valid" and v is not None else
                                        _clean(v) if k in ("age_hours", "recent_coverage") else v)
                                    for k, v in rec.items()})
        with transaction.atomic():
            ForecastPoint.objects.bulk_create(points, batch_size=2000)
            run.model_version = version
            run.origin = ml_bridge.to_aware(result.origin, tz)
            run.points = len(points)
            run.aliases = result.aliases_used
            run.eligibility = eligibility
            run.status = JobStatus.SUCCEEDED
            run.finished_at = timezone.now()
            run.duration_ms = int((time.monotonic() - started) * 1000)
            run.save()
        log.info("forecast run %s: %s points, origin=%s, model=%s, %.1fs",
                 run.pk, len(points), run.origin, version, run.duration_ms / 1000)
    except Exception as exc:  # recorded on the run, worker keeps going
        log.exception("forecast run %s failed", run.pk)
        run.status, run.error = JobStatus.FAILED, f"{type(exc).__name__}: {exc}"[:4000]
        run.finished_at = timezone.now()
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.save(update_fields=["status", "error", "finished_at", "duration_ms"])
    return run


def cleanup(retention_days: int | None = None) -> int:
    days = retention_days or int((config.ml_runtime().get("forecast") or {}).get("retention_days", 30))
    latest = latest_run()
    qs = ForecastRun.objects.filter(created_at__lt=timezone.now() - timedelta(days=days))
    if latest:
        qs = qs.exclude(pk=latest.pk)
    deleted, _ = qs.delete()
    return deleted


# ------------------------------------------------------------------ queries
def latest_run() -> ForecastRun | None:
    return ForecastRun.objects.filter(status=JobStatus.SUCCEEDED, points__gt=0).order_by("-origin", "-created_at").first()


def _point_dict(p: ForecastPoint) -> dict:
    return {"t": p.timestamp, "v": p.value, "lo80": p.lower_80, "hi80": p.upper_80,
            "lo95": p.lower_95, "hi95": p.upper_95, "h": p.horizon_hour}


def values_at_horizon(horizon_h: int) -> tuple[ForecastRun | None, dict[str, dict[str, float]], datetime | None]:
    """{node: {param: value}} at origin + horizon from the newest run."""
    run = latest_run()
    if not run:
        return None, {}, None
    out: dict[str, dict] = {}
    for p in run.forecast_points.filter(horizon_hour=horizon_h):
        out.setdefault(p.node_name, {})[p.param] = p.value
    return run, out, (run.origin + timedelta(hours=horizon_h)) if run.origin else None


def values_predicted_for(target: datetime) -> tuple[dict[str, dict[str, float]], dict]:
    """What the model predicted for the hour containing `target`, using for each
    node/param the newest run whose origin was *before* that hour."""
    hour = target.replace(minute=0, second=0, microsecond=0)
    newest = (ForecastPoint.objects
              .filter(timestamp=hour, run__status=JobStatus.SUCCEEDED, run__origin__lt=hour)
              .values("node_name", "param").annotate(origin=Max("run__origin")))
    out: dict[str, dict] = {}
    meta = {"target_hour": hour, "origins": {}}
    for row in newest:
        p = (ForecastPoint.objects.filter(timestamp=hour, node_name=row["node_name"], param=row["param"],
                                          run__origin=row["origin"], run__status=JobStatus.SUCCEEDED)
             .order_by("-run__created_at").first())
        if p:
            out.setdefault(p.node_name, {})[p.param] = p.value
            meta["origins"].setdefault(p.node_name, row["origin"])
    return out, meta


def node_series(node_names: list[str], param: str) -> dict:
    """Forecast series for one node, or the average of several (a city)."""
    run = latest_run()
    if not run or not node_names:
        return {"run": None, "points": []}
    pts = list(run.forecast_points.filter(node_name__in=node_names, param=param).order_by("timestamp"))
    if len(node_names) == 1:
        series = [_point_dict(p) for p in pts]
    else:
        grouped: dict = {}
        for p in pts:
            grouped.setdefault(p.timestamp, []).append(p)
        series = []
        for ts, group in sorted(grouped.items()):
            n = len(group)
            avg = lambda attr: (sum(getattr(g, attr) for g in group if getattr(g, attr) is not None) / n) \
                if all(getattr(g, attr) is not None for g in group) else None  # noqa: E731
            series.append({"t": ts, "v": avg("value"), "lo80": avg("lower_80"), "hi80": avg("upper_80"),
                           "lo95": avg("lower_95"), "hi95": avg("upper_95"), "h": group[0].horizon_hour,
                           "nodes": n})
    model = pts[0].model_name if pts else None
    status = pts[0].release_status if pts else None
    return {"run": run.pk, "origin": run.origin, "model_version": run.model_version,
            "model_name": model, "release_status": status, "points": series}
