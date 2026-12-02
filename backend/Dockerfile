# syntax=docker/dockerfile:1
# Build context: repository root (needs backend/, ml_forecast/ and config/).
FROM python:3.12-slim

# OMP/OPENBLAS/MKL_NUM_THREADS=1: one math thread per process. The recursive
# forecast calls the gradient-boosting model thousands of times on single rows;
# multi-threaded OpenMP spin-waiting turned a 5 s run into ~10 min (measured).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    CONFIG_DIR=/app/config \
    ML_ROOT=/app/ml_forecast \
    ML_ARTIFACTS_DIR=/app/ml_forecast/artifacts \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

WORKDIR /app/backend
RUN groupadd --system app && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install -r requirements.txt

COPY ml_forecast /app/ml_forecast
COPY config /app/config
COPY backend /app/backend

RUN export DJANGO_SECRET_KEY=build-only POSTGRES_DB=x POSTGRES_USER=x POSTGRES_PASSWORD=x USE_LOCMEM_CACHE=true \
 && python manage.py collectstatic --noinput \
 && chmod +x docker/entrypoint.sh \
 && chown -R app:app /app

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/', timeout=4).status == 200 else 1)" || exit 1

ENTRYPOINT ["/app/backend/docker/entrypoint.sh"]
# Default role: the web/API server. docker-compose overrides the command for
# the `forecast-worker` (forecast_worker).
CMD ["web"]
