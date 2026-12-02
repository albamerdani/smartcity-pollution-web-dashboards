"""Read training / inference data straight from the SmartCity PostgreSQL schema.

`environmental_measurements` (TimescaleDB hypertable) is joined to `nodes`
and `locations` and returned in the 16-column *source frame* layout that the
rest of the pipeline was designed around (originally the LoRaWAN XLSX
export). The node name plays the role of the stable sensor identifier.

Timestamps are converted inside PostgreSQL to naive wall-clock time in the
configured zone (Europe/Tirane), which is what the feature engineering expects.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from .preprocessing import validate_source_frame

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# Database column -> model target column.
DB_TO_TARGET = {
    "humidity_pct": "humidity_pct",
    "pm10_ug_m3": "pm10_ugm3",
    "pm25_ug_m3": "pm25_ugm3",
    "pressure_hpa": "pressure_hpa",
    "rain_raw": "rain_raw",
    "sound_raw": "sound_raw",
    "temperature_c": "temperature_c",
    "uv_raw": "uv_raw",
}

_SQL = """
SELECT m.id,
       n.node_name,
       l.location_name,
       l.description,
       m.altitude_m,
       m.humidity_pct, m.pm10_ug_m3, m.pm25_ug_m3, m.pressure_hpa,
       m.rain_raw, m.sound_raw, m.temperature_c, m.uv_raw,
       (m.measured_at AT TIME ZONE %(tz)s) AS created_at
FROM {schema}.environmental_measurements m
JOIN {schema}.nodes n ON n.id = m.node_id
LEFT JOIN {schema}.locations l ON l.id = n.location_id
WHERE m.measured_at >= %(since)s
  AND (%(until)s::timestamptz IS NULL OR m.measured_at <= %(until)s::timestamptz)
  {node_filter}
ORDER BY m.measured_at, m.id
"""


def _quote_schema(schema: str) -> str:
    if not _IDENT.match(schema):
        raise ValueError(f"Invalid schema name: {schema!r}")
    return f'"{schema}"'


def rows_to_source_frame(columns: Iterable[str], rows: Iterable[tuple], config: dict) -> pd.DataFrame:
    """Convert query rows into the validated 16-column source frame."""

    db = pd.DataFrame(list(rows), columns=list(columns))
    expected = list(config["data"]["source_columns"])
    if db.empty:
        return pd.DataFrame(columns=expected)
    frame = pd.DataFrame({
        "id": db["id"].astype("int64"),
        "indoor_lora_dev_eui": db["node_name"].astype(str),
        "indoor_lora_join_eui": None,
        "indoor_lora_dev_adr": db["node_name"].astype(str),
        "place": db["location_name"],
        "description": db["description"],
        "altitude_m": pd.to_numeric(db["altitude_m"], errors="coerce"),
    })
    for db_col, target in DB_TO_TARGET.items():
        frame[target] = pd.to_numeric(db[db_col], errors="coerce").astype(float)
    frame["created_at"] = pd.to_datetime(db["created_at"]).dt.strftime("%Y-%m-%d %H:%M:%S.%f")
    return frame[expected]


def load_measurements(
    connection,
    config: dict,
    since: datetime,
    until: datetime | None = None,
    nodes: list[str] | None = None,
    schema: str = "smart_city_schema",
) -> pd.DataFrame:
    """Query measurements and return a validated source frame.

    ``connection`` is any DB-API connection whose ``cursor()`` supports
    ``%(name)s`` parameters (psycopg 3, or Django's ``connection``).
    """

    node_filter = "AND n.node_name = ANY(%(nodes)s)" if nodes else ""
    sql = _SQL.format(schema=_quote_schema(schema), node_filter=node_filter)
    params = {
        "tz": config["project"]["timezone_assumption"],
        "since": since,
        "until": until,
        "nodes": list(nodes) if nodes else None,
    }
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        columns = [col[0] for col in cursor.description]
        rows = cursor.fetchall()
    frame = rows_to_source_frame(columns, rows, config)
    if frame.empty:
        return frame
    return validate_source_frame(frame, config)


def hourly_csv_to_source_frame(path: str | Path, config: dict) -> pd.DataFrame:
    """Turn the bundled ``sensor_hourly_clean.csv`` back into a source frame.

    Each observed hourly median becomes one reading; interpolated cells are
    dropped so the pipeline sees exactly what was measured. Used to build the
    bootstrap model before the database holds enough history.
    """

    hourly = pd.read_csv(path)
    targets = list(config["data"]["targets"])
    frame = pd.DataFrame({
        "id": np.arange(1, len(hourly) + 1, dtype="int64"),
        "indoor_lora_dev_eui": hourly["sensor_id"].astype(str),
        "indoor_lora_join_eui": None,
        "indoor_lora_dev_adr": hourly["sensor_id"].astype(str),
        "place": None,
        "description": None,
        "altitude_m": np.nan,
    })
    for target in targets:
        observed = hourly.get(f"{target}__observed")
        values = hourly[target].astype(float)
        frame[target] = values.where(observed.eq(1)) if observed is not None else values
    frame["created_at"] = hourly["timestamp"].astype(str)
    return validate_source_frame(frame[list(config["data"]["source_columns"])], config)
