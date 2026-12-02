"""Liveness / readiness checks used by Docker and the CI/CD deploy step."""
from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache


@never_cache
def health_live(request):
    return JsonResponse({"status": "ok", "service": settings.SERVICE_NAME, "version": settings.SERVICE_VERSION})


@never_cache
def health_ready(request):
    checks = {}
    status = 200
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) FROM information_schema.tables WHERE table_schema = %s "
                "AND table_name IN ('nodes', 'environmental_measurements')",
                [settings.SMART_CITY_SCHEMA],
            )
            found = cursor.fetchone()[0]
        checks["database"] = "ok"
        checks["smart_city_schema"] = "ok" if found == 2 else "missing tables"
        if found != 2:
            status = 503
    except Exception as exc:  # pragma: no cover - infrastructure
        checks["database"] = f"error: {exc}"
        status = 503
    try:
        from apps.realtime.services.bus import get_redis

        get_redis().ping()
        checks["redis"] = "ok"
    except Exception as exc:  # pragma: no cover
        checks["redis"] = f"error: {exc}"
        status = 503
    return JsonResponse({"status": "ok" if status == 200 else "error", **checks}, status=status)
