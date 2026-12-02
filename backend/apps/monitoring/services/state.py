"""Network state at a point in time — the data behind the map and city cards.

Two modes, for every entry of `time_windows` in config/app.yaml:

* **snapshot** — each node's newest reading at or before `at = now - offset`
  (ignored when older than `node_status.validity_minutes`);
* **window** — the mean of all readings in `[now - offset, now]`.

Both return the same structure, so the front-end renders them identically.
Values are typed per parameter key (pm25, temperature …) as configured in
config/thresholds.yaml.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone

from apps.core.services import classify, config

from .nodes import NodeInfo, public_nodes, status_for

_COL = re.compile(r"^[a-z_][a-z0-9_]*$")


def param_columns() -> dict[str, str]:
    cols = {}
    for key, p in config.parameters().items():
        col = p["column"]
        if not _COL.match(col):
            raise ValueError(f"invalid column name in thresholds.yaml: {col!r}")
        cols[key] = col
    return cols


def _table() -> str:
    return f"{connection.ops.quote_name(settings.SMART_CITY_SCHEMA)}.environmental_measurements"


def resolve_when(when: str | None, at: str | None = None) -> tuple[datetime, dict]:
    """Return (reference time, time-window config) for a `when` key or ISO time."""
    now = timezone.now()
    if at:
        from django.utils.dateparse import parse_datetime

        parsed = parse_datetime(at)
        if parsed is None:
            raise ValueError("invalid 'at' datetime")
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed)
        return min(parsed, now), {"key": "custom", "minutes": int((now - parsed).total_seconds() // 60)}
    window = config.time_window(when or "now")
    if window is None:
        raise ValueError(f"unknown time window {when!r}")
    return now - timedelta(minutes=int(window["minutes"])), window


# ------------------------------------------------------------------ queries
def latest_readings(at: datetime, node_ids: list[int]) -> dict[int, dict]:
    """Newest reading of each node at or before `at` (index-friendly LATERAL)."""
    if not node_ids:
        return {}
    cols = param_columns()
    select = ", ".join(f"m.{c} AS {k}" for k, c in cols.items())
    sql = f"""
        SELECT n.id, m.measured_at, {select}
        FROM unnest(%s::bigint[]) AS n(id)
        CROSS JOIN LATERAL (
            SELECT * FROM {_table()} x
            WHERE x.node_id = n.id AND x.measured_at <= %s
            ORDER BY x.measured_at DESC LIMIT 1
        ) m
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [node_ids, at])
        names = [d[0] for d in cursor.description]
        return {row[0]: dict(zip(names, row)) for row in cursor.fetchall()}


def window_means(start: datetime, end: datetime, node_ids: list[int]) -> dict[int, dict]:
    if not node_ids:
        return {}
    cols = param_columns()
    select = ", ".join(f"avg(m.{c}) AS {k}, max(m.{c}) AS {k}__max" for k, c in cols.items())
    sql = f"""
        SELECT m.node_id AS id, max(m.measured_at) AS measured_at, count(*) AS samples, {select}
        FROM {_table()} m
        WHERE m.node_id = ANY(%s) AND m.measured_at > %s AND m.measured_at <= %s
        GROUP BY m.node_id
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [node_ids, start, end])
        names = [d[0] for d in cursor.description]
        return {row[0]: dict(zip(names, row)) for row in cursor.fetchall()}


# ------------------------------------------------------------------ assembly
def _round(key: str, value):
    if value is None:
        return None
    try:
        dec = int(config.parameter(key).get("decimals", 1))
    except KeyError:
        dec = 2
    return round(float(value), dec)


def node_entry(node: NodeInfo, values: dict[str, float | None], measured_at, at: datetime,
               extra: dict | None = None) -> dict:
    age = (at - measured_at).total_seconds() if measured_at else None
    return {
        "name": node.name,
        "label": node.label,
        "city": node.city,
        "lat": node.lat,
        "lng": node.lng,
        "technology": node.technology,
        "address": node.address,
        "status": status_for(node, age),
        "measured_at": measured_at,
        "age_seconds": round(age) if age is not None else None,
        "values": {k: _round(k, v) for k, v in values.items()},
        "levels": {k: classify.level_info(k, v) for k, v in values.items()},
        **(extra or {}),
    }


def city_summaries(node_entries: list[dict]) -> list[dict]:
    keys = list(config.parameters())
    out = []
    for c in config.cities():
        members = [n for n in node_entries if n["city"] == c["key"]]
        usable = [n for n in members if n.get("usable", True)]
        values = {}
        for k in keys:
            vals = [n["values"].get(k) for n in usable if n["values"].get(k) is not None]
            values[k] = _round(k, sum(vals) / len(vals)) if vals else None
        levels = {k: classify.level_info(k, v) for k, v in values.items()}
        out.append({
            "key": c["key"],
            "name": c["name"],
            "center": c["center"],
            "zoom": c.get("zoom", 13),
            "nodes": len(members),
            "reporting": len(usable),
            "values": values,
            "levels": levels,
            "worst": classify.worst_level([levels[k]["key"] for k in ("pm25", "pm10") if k in levels]),
            "aqi": classify.aqi_from_pm25(values.get("pm25")),
        })
    return out


def measured_state(when: str | None = "now", mode: str = "snapshot", at_iso: str | None = None) -> dict:
    at, window = resolve_when(when, at_iso)
    now = timezone.now()
    nodes = public_nodes()
    ids = [n.id for n in nodes]
    validity = timedelta(minutes=int(config.app_config().get("node_status", {}).get("validity_minutes", 180)))
    keys = list(config.parameters())
    entries = []
    if mode == "window" and window["minutes"] > 0:
        start, end = now - timedelta(minutes=int(window["minutes"])), now
        rows = window_means(start, end, ids)
        latest = latest_readings(now, ids)
        for n in nodes:
            row = rows.get(n.id)
            values = {k: (row or {}).get(k) for k in keys}
            last = latest.get(n.id, {}).get("measured_at")
            entry = node_entry(n, values, last, now, {
                "samples": (row or {}).get("samples", 0),
                "peaks": {k: _round(k, (row or {}).get(f"{k}__max")) for k in keys},
                "usable": row is not None,
            })
            entries.append(entry)
        period = {"start": start, "end": end}
        reference = now
    else:
        rows = latest_readings(at, ids)
        for n in nodes:
            row = rows.get(n.id)
            measured_at = row["measured_at"] if row else None
            fresh = measured_at is not None and at - measured_at <= validity
            values = {k: (row.get(k) if (row and fresh) else None) for k in keys}
            entry = node_entry(n, values, measured_at, at, {"usable": fresh})
            entries.append(entry)
        period = {"start": at - validity, "end": at}
        reference = at
    return {
        "source": "measured",
        "mode": "window" if mode == "window" and window["minutes"] > 0 else "snapshot",
        "when": window["key"],
        "at": reference,
        "period": period,
        "generated_at": now,
        "nodes": entries,
        "cities": city_summaries(entries),
    }
