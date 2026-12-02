#!/bin/sh
# One image, two roles:
#   web              -> migrations (optional) + uvicorn ASGI server
#   forecast_worker  -> ML forecast worker
#   anything else    -> executed as is (e.g. "python manage.py test")
set -e

python manage.py wait_for_db --timeout "${DB_WAIT_TIMEOUT:-90}"

role="$1"
case "$role" in
  web)
    if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
      python manage.py migrate --noinput
      python manage.py ensure_superuser
    fi
    if [ "${DEMO_MODE:-false}" = "true" ]; then
      python manage.py seed_demo_data --if-empty
    fi
    exec uvicorn smartcity_web.asgi:application \
      --host 0.0.0.0 --port 8000 \
      --workers "${WEB_WORKERS:-2}" \
      --proxy-headers --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-*}" \
      --timeout-keep-alive 30 --log-level "${UVICORN_LOG_LEVEL:-info}"
    ;;
  forecast_worker)
    # The web container applies migrations; wait until the forecast tables exist.
    until python manage.py migrate --check >/dev/null 2>&1; do echo "waiting for migrations"; sleep 3; done
    python manage.py ensure_model
    exec python manage.py forecast_worker
    ;;
  *)
    exec "$@"
    ;;
esac
