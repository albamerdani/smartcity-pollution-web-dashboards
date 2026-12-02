"""Loader for the YAML files in the top-level `config/` folder.

Files are re-read automatically when their modification time changes, so an
edited threshold or alias takes effect within seconds, without a restart.
"""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import yaml
from django.conf import settings

_lock = threading.Lock()
_cache: dict[Path, tuple[float, Any]] = {}


def _load(relative: str, default: Any = None) -> Any:
    path = Path(settings.CONFIG_DIR) / relative
    try:
        mtime = path.stat().st_mtime
    except FileNotFoundError:
        if default is not None:
            return default
        raise
    with _lock:
        cached = _cache.get(path)
        if cached and cached[0] == mtime:
            return cached[1]
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        _cache[path] = (mtime, data)
        return data


def app_config() -> dict:
    return _load("app.yaml")


def thresholds() -> dict:
    return _load("thresholds.yaml")


def nodes_meta() -> dict[str, dict]:
    return (_load("nodes.yaml", default={"nodes": {}}) or {}).get("nodes") or {}


def ml_runtime() -> dict:
    return _load("ml/runtime.yaml", default={})


def parameters() -> dict[str, dict]:
    return thresholds()["parameters"]


def parameter(key: str) -> dict:
    params = parameters()
    if key not in params:
        raise KeyError(key)
    return params[key]


def cities() -> list[dict]:
    return app_config()["cities"]


def city(key: str) -> dict | None:
    return next((c for c in cities() if c["key"] == key), None)


def time_windows() -> list[dict]:
    return app_config()["time_windows"]


def time_window(key: str) -> dict | None:
    return next((w for w in time_windows() if w["key"] == key), None)


def public_config() -> dict:
    """Everything the front-end needs to render controls, legends and labels."""
    cfg = app_config()
    thr = thresholds()
    return {
        "site": cfg.get("site", {}),
        "cities": [
            {k: c[k] for k in ("key", "name", "center", "zoom", "zone_radius_m") if k in c}
            for c in cfg["cities"]
        ],
        "time_windows": cfg["time_windows"],
        "forecast_horizons": cfg.get("forecast_horizons", [1, 3, 6, 12, 24, 48, 72]),
        "map": {k: cfg.get("map", {}).get(k) for k in ("tile_url", "attribution", "max_zoom")},
        "levels": thr["levels"],
        "parameters": {
            key: {
                "key": key,
                **{k: p.get(k) for k in ("label", "long", "unit", "decimals", "icon", "color",
                                         "public", "zones", "level_labels")},
                "bands": p.get("bands", []),
                "forecast": key in FORECAST_PARAMS,
            }
            for key, p in thr["parameters"].items()
        },
        "aqi": thr.get("aqi", {}),
        "node_status": cfg.get("node_status", {}),
    }


# Parameters whose ML forecast is in the same unit as the displayed value.
# (UV, noise and rain are forecast as raw ADC signals: staff pages only.)
FORECAST_PARAMS = ("pm25", "pm10", "temperature", "humidity", "pressure")

