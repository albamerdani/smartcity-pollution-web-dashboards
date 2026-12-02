"""Operational health of the nodes, for the staff node dashboard."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone

from .nodes import NodeInfo, get_node, list_nodes, status_for
from .state import _table, param_columns


def _schema() -> str:
    return connection.ops.quote_name(settings.SMART_CITY_SCHEMA)


def node_health(hours: int = 24) -> list[dict]:
    since = timezone.now() - timedelta(hours=hours)
    cols = param_columns()
    nulls = ", ".join(f"count(*) FILTER (WHERE m.{c} IS NULL) AS {k}__null" for k, c in cols.items())
    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT m.node_id, count(*), max(m.measured_at), {nulls}
            FROM {_table()} m WHERE m.measured_at >= %s GROUP BY m.node_id
        """, [since])
        names = [d[0] for d in cursor.description]
        stats = {r[0]: dict(zip(names, r)) for r in cursor.fetchall()}
        cursor.execute(f"""
            SELECT node_id, count(*) FILTER (WHERE parse_status = 'failed'),
                   count(*) FILTER (WHERE parse_status = 'parsed_with_warnings'), max(ingested_at)
            FROM {_schema()}.ingest_events WHERE ingested_at >= %s GROUP BY node_id
        """, [since])
        events = {r[0]: r[1:] for r in cursor.fetchall()}
        cursor.execute(f"""
            SELECT n.id, m.measured_at FROM {_schema()}.nodes n
            CROSS JOIN LATERAL (SELECT measured_at FROM {_table()} x WHERE x.node_id = n.id
                                ORDER BY measured_at DESC LIMIT 1) m
        """)
        last_seen = dict(cursor.fetchall())
    now = timezone.now()
    out = []
    for node in list_nodes():
        s = stats.get(node.id, {})
        count = s.get("count", 0) or 0
        expected = int(hours * 3600 / max(1, node.interval_seconds))
        failed, warned, last_ingest = events.get(node.id, (0, 0, None))
        seen = last_seen.get(node.id)
        age = (now - seen).total_seconds() if seen else None
        out.append({
            "name": node.name, "label": node.label, "city": node.city, "technology": node.technology,
            "active": node.active, "public": node.public, "status": status_for(node, age),
            "last_seen": seen, "age_seconds": round(age) if age is not None else None,
            "readings": count, "expected": expected,
            "completeness": round(min(1.0, count / expected), 3) if expected else None,
            "failed_payloads": failed, "warning_payloads": warned, "last_ingest": last_ingest,
            "null_rate": {k: (round(s.get(f"{k}__null", 0) / count, 3) if count else None) for k in cols},
            "script_version": node.script_version, "firmware_version": node.firmware_version,
            "microcontroller_model": node.microcontroller_model, "interval_seconds": node.interval_seconds,
            "lat": node.lat, "lng": node.lng,
        })
    return out


def node_detail(name: str) -> dict | None:
    node: NodeInfo | None = get_node(name)
    if node is None:
        return None
    health = next((h for h in node_health() if h["name"] == name), {})
    since7 = timezone.now() - timedelta(days=7)
    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT date_trunc('hour', measured_at) AS h, count(*) FROM {_table()}
            WHERE node_id = %s AND measured_at >= %s GROUP BY h ORDER BY h
        """, [node.id, since7])
        hourly = [{"t": h, "n": n} for h, n in cursor.fetchall()]
        cursor.execute(f"""
            SELECT id, ingested_at, event_time, source_type, parse_status, parse_error, http_status_code
            FROM {_schema()}.ingest_events WHERE node_id = %s ORDER BY ingested_at DESC LIMIT 25
        """, [node.id])
        names = [d[0] for d in cursor.description]
        events = [dict(zip(names, r)) for r in cursor.fetchall()]
        cursor.execute(f"""
            SELECT * FROM {_table()} WHERE node_id = %s ORDER BY measured_at DESC LIMIT 1
        """, [node.id])
        row = cursor.fetchone()
        latest_raw = dict(zip([d[0] for d in cursor.description], row)) if row else None
    if latest_raw:
        latest_raw.pop("decoded_payload_json", None)
    return {"node": node.as_dict(), "health": health, "hourly_counts_7d": hourly,
            "recent_events": events, "latest_raw": latest_raw}
