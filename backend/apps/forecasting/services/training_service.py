"""Retrain the forecasting model (runs inside the forecast worker)."""
from __future__ import annotations

import logging
import traceback

from django.conf import settings
from django.utils import timezone

from apps.core.services import config

from ..models import JobStatus, TrainingJob
from . import ml_bridge

log = logging.getLogger("forecasting.training")


def request_training(user=None, source: str = TrainingJob.Source.DATABASE, history_days: int | None = None,
                     activate: bool = True) -> TrainingJob:
    days = history_days or int((config.ml_runtime().get("training") or {}).get("history_days", 180))
    return TrainingJob.objects.create(requested_by=user, source=source, history_days=days, activate=activate)


def execute_training(job: TrainingJob) -> TrainingJob:
    from smartcity_ml.db_source import hourly_csv_to_source_frame

    job.status, job.started_at = JobStatus.RUNNING, timezone.now()
    job.save(update_fields=["status", "started_at"])
    lines = []
    try:
        cfg = ml_bridge.training_config()
        if job.source == TrainingJob.Source.BOOTSTRAP:
            frame = hourly_csv_to_source_frame(settings.ML_ROOT / "data" / "sensor_hourly_clean.csv", cfg)
        else:
            frame = ml_bridge.load_history(cfg, job.history_days)
        job.rows = int(len(frame))
        job.sensors = sorted(frame["indoor_lora_dev_eui"].astype(str).unique()) if len(frame) else []
        lines.append(f"{job.rows} readings from {len(job.sensors)} nodes")
        minimum = int((config.ml_runtime().get("training") or {}).get("minimum_rows_for_activation", 2000))
        activate = job.activate and job.rows >= minimum
        if job.activate and not activate:
            lines.append(f"not activated: fewer than {minimum} readings")
        version = ml_bridge.registry().train(frame, cfg, label=job.source.replace("-", ""), activate=activate)
        manifest = ml_bridge.registry().manifest(version)
        for target, info in manifest.get("targets", {}).items():
            lines.append(f"{target}: {info.get('champion_name')} ({info.get('release_status')})")
        for target, reason in (manifest.get("skipped_targets") or {}).items():
            lines.append(f"{target}: skipped — {reason}")
        job.model_version, job.activated = version, activate
        job.status = JobStatus.SUCCEEDED
    except Exception as exc:
        log.exception("training job %s failed", job.pk)
        lines.append(f"FAILED: {type(exc).__name__}: {exc}")
        lines.append(traceback.format_exc(limit=3))
        job.status = JobStatus.FAILED
    job.log = "\n".join(lines)[:20000]
    job.finished_at = timezone.now()
    job.save()
    return job
