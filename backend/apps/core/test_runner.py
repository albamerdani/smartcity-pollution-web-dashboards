"""Creates smart_city_schema (owned by the separate ingestion service) in the test database.

The monitoring models are unmanaged mirrors of tables owned by the ingestion
service, so the test runner applies the corrected schema
(apps/core/tests/smart_city_schema.sql = ingestion repo sql/fresh-install.sql).
TimescaleDB statements are skipped when the extension is not installed.
"""
import os
import re
from pathlib import Path

from django.conf import settings
from django.db import connections
from django.test.runner import DiscoverRunner

SCHEMA_SQL_CANDIDATES = [
    Path(os.getenv("SMART_CITY_SCHEMA_SQL", "")),
    settings.REPO_DIR / "db" / "init" / "01_smart_city_schema.sql",
    settings.BASE_DIR / "apps" / "core" / "tests" / "smart_city_schema.sql",
]


def apply_schema(connection):
    path = next(p for p in SCHEMA_SQL_CANDIDATES if str(p) not in ("", ".") and p.is_file())
    sql = "\n".join(line for line in path.read_text().splitlines() if not line.strip().startswith("--"))
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_available_extensions WHERE name = 'timescaledb'")
        has_ts = cursor.fetchone() is not None
        cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {settings.WEBAPP_SCHEMA}")
        for statement in (s.strip() for s in sql.split(";")):
            if not statement or (not has_ts and re.search(r"timescaledb|create_hypertable", statement, re.I)):
                continue
            cursor.execute(statement)


class SmartCityTestRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        # core.0001 creates the webapp schema before any Django table.
        old = super().setup_databases(**kwargs)
        apply_schema(connections["default"])
        return old
