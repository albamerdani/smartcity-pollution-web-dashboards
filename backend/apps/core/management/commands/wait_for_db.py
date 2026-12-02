import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.db.utils import OperationalError


class Command(BaseCommand):
    help = "Wait until PostgreSQL accepts connections (container start-up)."

    def add_arguments(self, parser):
        parser.add_argument("--timeout", type=int, default=90)

    def handle(self, *args, **opts):
        deadline = time.monotonic() + opts["timeout"]
        while True:
            try:
                connection.ensure_connection()
                self.stdout.write(self.style.SUCCESS("database available"))
                self._ensure_schema()
                return
            except OperationalError as exc:
                if time.monotonic() > deadline:
                    raise CommandError(f"database not reachable: {exc}") from exc
                self.stdout.write(f"waiting for database: {str(exc).strip()[:120]}")
                connection.close()
                time.sleep(2)

    def _ensure_schema(self):
        """Create the webapp schema before `migrate` creates django_migrations."""
        name = settings.WEBAPP_SCHEMA
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", [name])
            if cursor.fetchone() is None:
                cursor.execute(f"CREATE SCHEMA {connection.ops.quote_name(name)}")
                self.stdout.write(f"created schema {name}")
