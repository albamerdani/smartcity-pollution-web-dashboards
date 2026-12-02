"""Thin bridge between Django and the `smartcity_ml` package (ml_forecast/)."""
from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

import pandas as pd
from django.conf import settings
from django.db import connection
from django.utils import timezone

from apps.core.services import config


@lru_cache(maxsize=1)
def registry():
    from smartcity_ml.registry import ModelRegistry

    return ModelRegistry(settings.ML_ARTIFACTS_DIR)


def training_config() -> dict:
    from smartcity_ml.preprocessing import load_config

    return load_config(settings.ML_CONFIG_PATH)


def model_timezone(bundle_config: dict | None = None) -> ZoneInfo:
    cfg = bundle_config or training_config()
    return ZoneInfo(cfg["project"]["timezone_assumption"])


def load_history(bundle_config: dict, days: int, until: datetime | None = None) -> pd.DataFrame:
    """Source frame (16-column layout) with the last `days` of measurements."""
    from smartcity_ml.db_source import load_measurements

    until = until or timezone.now()
    return load_measurements(
        connection, bundle_config, since=until - timedelta(days=days), until=until,
        schema=settings.SMART_CITY_SCHEMA,
    )


def to_aware(value, tz: ZoneInfo) -> datetime | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    ts = pd.Timestamp(value)
    if pd.isna(ts):
        return None
    if ts.tzinfo is None:
        ts = ts.tz_localize(tz, ambiguous=False, nonexistent="shift_forward")
    return ts.to_pydatetime()


def aliases() -> dict[str, str]:
    return dict((config.ml_runtime() or {}).get("node_aliases") or {})
