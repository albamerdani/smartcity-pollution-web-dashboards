"""Redis pub/sub bus shared by the forecast worker and the SSE stream.

Channel (settings.REALTIME):
  smartcity:live              -> browsers (SSE): measurement / forecast / model events
Keys:
  smartcity:latest            hash node -> newest live reading (JSON)
  smartcity:heartbeat:<name>  component heartbeats (expire after 90 s)
"""
from __future__ import annotations

import json
import time
from datetime import date, datetime
from functools import lru_cache

import redis
from django.conf import settings


def _default(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    raise TypeError(type(value).__name__)


def dumps(payload) -> str:
    return json.dumps(payload, default=_default, separators=(",", ":"))


@lru_cache(maxsize=1)
def get_redis() -> redis.Redis:
    return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True,
                                socket_connect_timeout=5, health_check_interval=30)


def publish_live(event_type: str, data: dict) -> None:
    get_redis().publish(settings.REALTIME["LIVE_CHANNEL"], dumps({"type": event_type, "data": data}))


def store_latest(node: str, reading: dict) -> None:
    get_redis().hset(settings.REALTIME["LATEST_KEY"], node, dumps(reading))


def latest_all() -> dict[str, dict]:
    raw = get_redis().hgetall(settings.REALTIME["LATEST_KEY"]) or {}
    return {k: json.loads(v) for k, v in raw.items()}


def heartbeat(component: str, info: dict | None = None) -> None:
    get_redis().set(settings.REALTIME["HEARTBEAT_PREFIX"] + component,
                    dumps({"at": time.time(), **(info or {})}), ex=90)


def heartbeats() -> dict[str, dict]:
    r = get_redis()
    out = {}
    for key in r.scan_iter(settings.REALTIME["HEARTBEAT_PREFIX"] + "*"):
        value = r.get(key)
        if value:
            out[key.removeprefix(settings.REALTIME["HEARTBEAT_PREFIX"])] = json.loads(value)
    return out
