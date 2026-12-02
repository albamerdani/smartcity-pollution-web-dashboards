"""Create the application's own PostgreSQL schema before any Django table.

Runs before contenttypes/auth so that, with search_path=webapp,public,
every Django-managed table lands in the webapp schema. If the schema already
exists (created by the DBA) nothing is executed, so the application role does
not need CREATE on the database.
"""
from django.conf import settings
from django.db import migrations


def create_schema(apps, schema_editor):
    name = settings.WEBAPP_SCHEMA
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", [name])
        if cursor.fetchone() is None:
            cursor.execute(f"CREATE SCHEMA {schema_editor.connection.ops.quote_name(name)}")


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    run_before = [("contenttypes", "0001_initial"), ("auth", "0001_initial")]
    operations = [migrations.RunPython(create_schema, migrations.RunPython.noop)]
