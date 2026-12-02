"""Helpers for live readings relayed to the browsers.

Readings arrive in PostgreSQL through the separate ingestion service (HTTP
POST from the Raspberry Pis). The forecast worker polls the database for new
rows and turns each into a compact live event for the SSE stream.
"""
from __future__ import annotations

from datetime import datetime

from django.utils import timezone


def is_new_hour(previous: datetime | None, current: datetime) -> bool:
    return previous is None or previous.replace(minute=0, second=0, microsecond=0) != \
        current.replace(minute=0, second=0, microsecond=0)


def as_live_event(reading: dict, source: str) -> dict:
    return {**reading, "source": source, "received_at": timezone.now()}


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None
