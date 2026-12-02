"""Time series and aggregate statistics for the dashboards.

Bucketing uses PostgreSQL `date_bin` (no TimescaleDB requirement); local-time
grouping (days, hour of day) uses the site time zone (Europe/Tirane).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta

from django.db import connection
from django.utils import timezone

from apps.core.services import classify, config

from .nodes import NodeInfo, public_nodes
from .state import _round, _table, param_columns

PERIODS = {"6h": 6, "24h": 24, "3d": 72, "7d": 168, "14d": 336, "30d": 720, "90d": 2160}


def auto_bucket(hours: float) -> int:
    """Bucket size in seconds giving roughly 100–200 points."""
    if hours <= 6:
        return 300
    if hours <= 24:
        return 900
    if hours <= 72:
        return 1800
    if hours <= 336:
        return 3600
    if hours <= 720:
        return 4 * 3600
    return 24 * 3600


def _tz() -> str:
    return config.app_config()["site"].get("timezone", "Europe/Tirane")


def series(nodes: list[NodeInfo], param: str, start: datetime, end: datetime,
           bucket_seconds: int | None = None) -> list[dict]:
    col = param_columns()[param]
    bucket_seconds = bucket_seconds or auto_bucket((end - start).total_seconds() / 3600)
    sql = f"""
        SELECT date_bin(make_interval(secs => %s), m.measured_at, TIMESTAMPTZ '2000-01-01') AS b,
               avg(m.{col}), min(m.{col}), max(m.{col}), count(m.{col})
        FROM {_table()} m
        WHERE m.node_id = ANY(%s) AND m.measured_at >= %s AND m.measured_at < %s
        GROUP BY b ORDER BY b
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [bucket_seconds, [n.id for n in nodes], start, end])
        rows = cursor.fetchall()
    return [
        {"t": b, "v": _round(param, avg), "min": _round(param, lo), "max": _round(param, hi), "n": cnt}
        for b, avg, lo, hi, cnt in rows if cnt
    ]


def summarize(points: list[dict]) -> dict:
    vals = [p["v"] for p in points if p["v"] is not None]
    if not vals:
        return {"min": None, "max": None, "avg": None, "last": None, "delta": None}
    half = max(1, len(vals) // 2)
    return {
        "min": min(vals), "max": max(vals), "avg": round(sum(vals) / len(vals), 2), "last": vals[-1],
        "delta": round(sum(vals[-half:]) / half - sum(vals[:half]) / half, 2),
    }


def _per_node_group(param: str, days: int, group_sql: str) -> list[tuple]:
    col = param_columns()[param]
    sql = f"""
        SELECT m.node_id, {group_sql} AS g, avg(m.{col}), count(m.{col})
        FROM {_table()} m
        WHERE m.measured_at >= %s AND m.{col} IS NOT NULL
        GROUP BY m.node_id, g
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [timezone.now() - timedelta(days=days)])
        return cursor.fetchall()


def _to_cities(rows, nodes_by_id) -> dict[str, dict]:
    acc: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: [0.0, 0]))
    for node_id, group, avg, cnt in rows:
        node = nodes_by_id.get(node_id)
        if not node or not node.city or avg is None:
            continue
        cell = acc[node.city][group]
        cell[0] += float(avg) * cnt
        cell[1] += cnt
    return {city: {g: s / n for g, (s, n) in groups.items() if n} for city, groups in acc.items()}


def _to_nodes(rows, nodes_by_id) -> dict[str, dict]:
    """Per-node values of a grouped query: {node_name: {group: mean}}."""
    acc: dict[str, dict] = defaultdict(dict)
    for node_id, group, avg, _cnt in rows:
        node = nodes_by_id.get(node_id)
        if node and node.city and avg is not None:
            acc[node.name][group] = float(avg)
    return acc


def dashboard_nodes() -> list[NodeInfo]:
    """Public nodes that belong to a configured city, ordered by city (config order), then name."""
    order = {c["key"]: i for i, c in enumerate(config.cities())}
    nodes = [n for n in public_nodes() if n.city in order]
    return sorted(nodes, key=lambda n: (order[n.city], n.name))


def _node_list(nodes: list[NodeInfo]) -> list[dict]:
    return [{"name": n.name, "label": n.label, "city": n.city} for n in nodes]


def daily_by_city(param: str, days: int = 30) -> dict:
    tz = _tz()
    rows = _per_node_group(param, days, f"date_trunc('day', m.measured_at AT TIME ZONE '{tz}')::date")
    by_id = {n.id: n for n in public_nodes()}
    cities = _to_cities(rows, by_id)
    per_node = _to_nodes(rows, by_id)
    nodes = dashboard_nodes()
    end = timezone.localdate()
    dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]
    return {
        "param": param, "days": [d.isoformat() for d in dates],
        "cities": {
            c["key"]: [_round(param, cities.get(c["key"], {}).get(d)) for d in dates]
            for c in config.cities()
        },
        "node_list": _node_list(nodes),
        "nodes": {n.name: [_round(param, per_node.get(n.name, {}).get(d)) for d in dates] for n in nodes},
    }


def diurnal_by_city(param: str, days: int = 14) -> dict:
    tz = _tz()
    rows = _per_node_group(param, days, f"extract(hour from m.measured_at AT TIME ZONE '{tz}')::int")
    by_id = {n.id: n for n in public_nodes()}
    cities = _to_cities(rows, by_id)
    per_node = _to_nodes(rows, by_id)
    nodes = dashboard_nodes()
    return {
        "param": param, "hours": list(range(24)),
        "cities": {c["key"]: [_round(param, cities.get(c["key"], {}).get(h)) for h in range(24)]
                   for c in config.cities()},
        "node_list": _node_list(nodes),
        "nodes": {n.name: [_round(param, per_node.get(n.name, {}).get(h)) for h in range(24)] for n in nodes},
    }


def exceedances(param: str = "pm25", days: int = 30) -> dict:
    """Hours per day whose hourly mean exceeds the WHO guideline, per city."""
    p = config.parameter(param)
    limit = p.get("guideline")
    if limit is None:
        bands = p.get("bands") or []
        limit = bands[0].get("max") if bands else None
    tz = _tz()
    col = param_columns()[param]
    sql = f"""
        WITH hourly AS (
            SELECT m.node_id, date_trunc('hour', m.measured_at) AS h, avg(m.{col}) AS v
            FROM {_table()} m
            WHERE m.measured_at >= %s AND m.{col} IS NOT NULL
            GROUP BY m.node_id, h
        )
        SELECT node_id, (h AT TIME ZONE '{tz}')::date AS d, count(*) FILTER (WHERE v > %s), count(*)
        FROM hourly GROUP BY node_id, d
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [timezone.now() - timedelta(days=days), limit])
        rows = cursor.fetchall()
    nodes = {n.id: n for n in public_nodes()}
    per_city: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for node_id, day, over, total in rows:
        node = nodes.get(node_id)
        if node and node.city:
            cell = per_city[node.city][day]
            cell[0] += over
            cell[1] += total
    end = timezone.localdate()
    dates = [end - timedelta(days=i) for i in range(days - 1, -1, -1)]
    return {
        "param": param, "limit": limit, "days": [d.isoformat() for d in dates],
        "cities": {
            c["key"]: {
                "exceeded_hours": [per_city[c["key"]][d][0] if d in per_city[c["key"]] else None for d in dates],
                "observed_hours": [per_city[c["key"]][d][1] if d in per_city[c["key"]] else 0 for d in dates],
                "share": (lambda o, t: round(o / t, 3) if t else None)(
                    sum(v[0] for v in per_city[c["key"]].values()), sum(v[1] for v in per_city[c["key"]].values())),
            }
            for c in config.cities()
        },
    }


def overview() -> dict:
    from .state import measured_state

    state = measured_state("now")
    since = timezone.now() - timedelta(hours=24)
    with connection.cursor() as cursor:
        cursor.execute(f"SELECT count(*), max(measured_at) FROM {_table()} WHERE measured_at >= %s", [since])
        readings_24h, latest = cursor.fetchone()
        cursor.execute(f"SELECT count(*) FROM {_table()}")
        total = cursor.fetchone()[0]
    statuses = defaultdict(int)
    for n in state["nodes"]:
        statuses[n["status"]] += 1
    pm = [c["values"]["pm25"] for c in state["cities"] if c["values"].get("pm25") is not None]
    network_pm25 = round(sum(pm) / len(pm), 1) if pm else None
    return {
        "generated_at": state["generated_at"],
        "nodes": len(state["nodes"]),
        "status_counts": dict(statuses),
        "cities": len(config.cities()),
        "parameters": len([p for p in config.parameters().values() if p.get("public")]),
        "readings_24h": readings_24h,
        "readings_total": total,
        "latest_reading_at": latest,
        "network": {"pm25": network_pm25, "aqi": classify.aqi_from_pm25(network_pm25)},
        "city_summaries": state["cities"],
    }
