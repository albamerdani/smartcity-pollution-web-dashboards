"""Forecast layer of the map, in the same structure as measured_state().

* when = now      → values at origin + `horizon` hours from the newest run;
* when = the past → what the model had predicted for that hour (from the
  newest run that started before it) — handy next to the measured layer to
  see how good the prediction was.
"""
from __future__ import annotations

from django.utils import timezone

from apps.core.services import config
from apps.core.services.config import FORECAST_PARAMS
from apps.monitoring.services.nodes import public_nodes
from apps.monitoring.services.state import city_summaries, node_entry, resolve_when

from . import forecast_service


def forecast_state(when: str = "now", horizon: int = 6, at_iso: str | None = None) -> dict:
    at, window = resolve_when(when, at_iso)
    now = timezone.now()
    keys = list(config.parameters())
    meta: dict = {}
    if window["minutes"] == 0 and not at_iso:
        run, values, target = forecast_service.values_at_horizon(horizon)
        meta = {"run": run.pk if run else None, "origin": run.origin if run else None,
                "model_version": run.model_version if run else None, "horizon": horizon}
        reference = target or now
    else:
        values, extra = forecast_service.values_predicted_for(at)
        target = extra["target_hour"]
        meta = {"horizon": None, "origins": extra["origins"], "target_hour": target}
        reference = target
    entries = []
    for n in public_nodes():
        # only parameters whose forecast is in the displayed unit
        vals = {k: (values.get(n.name, {}).get(k) if k in FORECAST_PARAMS else None) for k in keys}
        has = any(v is not None for v in vals.values())
        entry = node_entry(n, vals, reference if has else None, reference, {"usable": has, "forecast": True})
        entry["status"] = "forecast" if has else "noforecast"
        entries.append(entry)
    return {
        "source": "forecast",
        "mode": "snapshot",
        "when": window["key"],
        "at": reference,
        "generated_at": now,
        "forecast": meta,
        "nodes": entries,
        "cities": city_summaries(entries),
    }
