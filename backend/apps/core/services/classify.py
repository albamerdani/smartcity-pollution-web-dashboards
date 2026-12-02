"""Colour levels (green / yellow / orange / red) and the PM2.5 AQI."""
from __future__ import annotations

import math

from . import config


def level_for(param_key: str, value: float | None) -> str:
    """Return the level key for a value, or 'nodata'."""
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "nodata"
    try:
        bands = config.parameter(param_key).get("bands") or []
    except KeyError:
        return "nodata"
    for band in bands:
        if band.get("max") is None or value < float(band["max"]):
            return band["level"]
    return bands[-1]["level"] if bands else "nodata"


def level_info(param_key: str, value: float | None) -> dict:
    key = level_for(param_key, value)
    levels = config.thresholds()["levels"]
    info = dict(levels.get(key, levels["nodata"]))
    labels = (config.parameters().get(param_key) or {}).get("level_labels") or {}
    if key in labels:
        info["label"] = labels[key]
    return {"key": key, "color": info["color"], "label": info["label"], "rank": info["rank"]}


def worst_level(levels: list[str]) -> str:
    ranks = config.thresholds()["levels"]
    known = [lv for lv in levels if lv != "nodata"]
    if not known:
        return "nodata"
    return max(known, key=lambda lv: ranks[lv]["rank"])


def aqi_from_pm25(pm25: float | None) -> dict:
    """US-EPA style AQI from PM2.5 (same breakpoints as the original UI engine)."""
    if pm25 is None:
        return {"value": None, "label": config.thresholds()["levels"]["nodata"]["label"],
                "color": config.thresholds()["levels"]["nodata"]["color"], "index": -1}
    points = config.thresholds()["aqi"]["breakpoints"]
    pm_lo, aqi_lo = 0.0, 0.0
    for i, bp in enumerate(points):
        if pm25 <= bp["pm_max"] or i == len(points) - 1:
            span_pm = bp["pm_max"] - pm_lo or 1.0
            value = aqi_lo + (min(pm25, bp["pm_max"]) - pm_lo) / span_pm * (bp["aqi_max"] - aqi_lo)
            return {"value": round(value), "label": bp["label"], "color": bp["color"], "index": i}
        pm_lo, aqi_lo = bp["pm_max"], bp["aqi_max"]
    return {"value": None, "label": {}, "color": "#999", "index": -1}  # pragma: no cover
