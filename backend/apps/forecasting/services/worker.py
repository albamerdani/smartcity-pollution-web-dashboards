"""The forecast worker loop (one process: `python manage.py forecast_worker`).

Responsibilities
  * poll the database for new readings (stored by the ingestion service),
    relay them to the browsers (SSE) and treat each one as a forecast trigger;
  * run the ML forecast — debounced, at most every `min_interval_seconds`,
    immediately when a node enters a new hour, and on a fixed schedule;
  * execute staff-requested forecast runs and training jobs (training runs in
    a background thread so forecasting continues meanwhile);
  * delete old forecast runs; heartbeat for the admin status page.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta

from django.conf import settings
from django.db import close_old_connections, connection
from django.utils import timezone

from apps.core.services import config
from apps.monitoring.services.state import _table, param_columns
from apps.realtime.services import bus, payload

from ..models import ForecastRun, JobStatus, TrainingJob
from . import forecast_service, training_service

log = logging.getLogger("forecasting.worker")


class ForecastWorker:
    def __init__(self):
        self.pending_nodes: set[str] = set()
        self.pending_new_hour = False
        self.last_trigger = 0.0
        self.first_pending = 0.0
        self.last_run = 0.0
        self.last_poll = 0.0
        self.last_cleanup = 0.0
        self.last_beat = 0.0
        self.node_hours: dict[str, datetime] = {}
        self.db_watermark: tuple[datetime, int] | None = None
        self.training_thread: threading.Thread | None = None
        self.stop = threading.Event()
        self.stats = {"runs": 0, "failed_runs": 0, "triggers": 0, "db_readings": 0}

    # ---------------------------------------------------------------- config
    @staticmethod
    def fcfg() -> dict:
        return (config.ml_runtime() or {}).get("forecast") or {}

    # ---------------------------------------------------------------- startup
    def recover(self):
        stale = timezone.now() - timedelta(hours=2)
        n = ForecastRun.objects.filter(status=JobStatus.RUNNING, started_at__lt=stale).update(
            status=JobStatus.FAILED, error="worker restarted while running")
        m = TrainingJob.objects.filter(status=JobStatus.RUNNING).update(
            status=JobStatus.FAILED, log="worker restarted while training")
        if n or m:
            log.warning("marked %s forecast runs and %s training jobs as failed after restart", n, m)
        last = ForecastRun.objects.filter(status=JobStatus.SUCCEEDED).order_by("-finished_at").first()
        if last and last.finished_at:
            self.last_run = last.finished_at.timestamp()

    # ---------------------------------------------------------------- triggers
    def on_trigger(self, node: str, measured_at, source: str):
        self.stats["triggers"] += 1
        if not self.pending_nodes:
            self.first_pending = time.time()
        self.pending_nodes.add(node)
        self.last_trigger = time.time()
        if isinstance(measured_at, str):
            from django.utils.dateparse import parse_datetime

            measured_at = parse_datetime(measured_at)
        if measured_at and payload.is_new_hour(self.node_hours.get(node), measured_at):
            if node in self.node_hours:
                self.pending_new_hour = True
            self.node_hours[node] = measured_at

    def poll_database(self):
        """Relay new readings stored by the ingestion service and schedule a forecast."""
        cols = param_columns()
        select = ", ".join(f"m.{c} AS {k}" for k, c in cols.items())
        schema = connection.ops.quote_name(settings.SMART_CITY_SCHEMA)
        if self.db_watermark is None:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT coalesce(max(measured_at), now()), coalesce(max(id), 0) FROM {_table()} "
                               f"WHERE measured_at > now() - interval '1 hour'")
                self.db_watermark = cursor.fetchone()
            return
        since, last_id = self.db_watermark
        sql = f"""
            SELECT m.id, n.node_name, m.measured_at, {select}
            FROM {_table()} m JOIN {schema}.nodes n ON n.id = m.node_id
            WHERE m.measured_at > %s - interval '30 minutes' AND m.id > %s
            ORDER BY m.id LIMIT 1000
        """
        with connection.cursor() as cursor:
            cursor.execute(sql, [since, last_id])
            names = [d[0] for d in cursor.description]
            rows = [dict(zip(names, r)) for r in cursor.fetchall()]
        for row in rows:
            values = {k: (float(row[k]) if row[k] is not None else None) for k in cols}
            reading = {"node": row["node_name"], "event_id": None, "measured_at": row["measured_at"],
                       "values": values, "levels": {}}
            from apps.core.services import classify

            reading["levels"] = {k: classify.level_for(k, v) for k, v in values.items()}
            event = payload.as_live_event(reading, "database")
            try:
                bus.store_latest(row["node_name"], event)
                bus.publish_live("measurement", event)
            except Exception:
                log.warning("redis unavailable while relaying DB readings")
            self.on_trigger(row["node_name"], row["measured_at"], "database")
            self.stats["db_readings"] += 1
        if rows:
            self.db_watermark = (max(since, max(r["measured_at"] for r in rows)), rows[-1]["id"])

    # ---------------------------------------------------------------- runs
    def due(self) -> str | None:
        now = time.time()
        cfg = self.fcfg()
        if now - self.last_run >= float(cfg.get("schedule_minutes", 60)) * 60:
            return ForecastRun.Trigger.SCHEDULE
        if not self.pending_nodes:
            return None
        # Wait for a quiet period, but never longer than max_wait_seconds after the
        # first pending reading (a busy network is never quiet).
        quiet = now - self.last_trigger >= float(cfg.get("debounce_seconds", 20))
        waited_enough = now - self.first_pending >= float(cfg.get("max_wait_seconds", 90))
        if not (quiet or waited_enough):
            return None
        if self.pending_new_hour and cfg.get("run_on_new_hour", True):
            return ForecastRun.Trigger.DATABASE
        if now - self.last_run >= float(cfg.get("min_interval_seconds", 300)):
            return ForecastRun.Trigger.DATABASE
        return None

    def run_forecast(self, run: ForecastRun):
        run = forecast_service.execute_run(run)
        self.last_run = time.time()
        self.pending_nodes.clear()
        self.pending_new_hour = False
        if run.status == JobStatus.SUCCEEDED:
            self.stats["runs"] += 1
            try:
                bus.publish_live("forecast", {"run": run.pk, "origin": run.origin, "points": run.points,
                                              "model_version": run.model_version, "trigger": run.trigger})
            except Exception:
                log.warning("redis unavailable: forecast event not published")
        else:
            self.stats["failed_runs"] += 1

    def process_queue(self):
        queued = ForecastRun.objects.filter(status=JobStatus.QUEUED).order_by("created_at").first()
        if queued:
            self.run_forecast(queued)
            return True
        return False

    def maybe_train(self):
        if self.training_thread and self.training_thread.is_alive():
            return
        job = TrainingJob.objects.filter(status=JobStatus.QUEUED).order_by("created_at").first()
        if not job:
            self.maybe_schedule_training()
            return

        def target(job_id=job.pk):
            try:
                done = training_service.execute_training(TrainingJob.objects.get(pk=job_id))
                if done.status == JobStatus.SUCCEEDED and done.activated:
                    forecast_service.request_run(ForecastRun.Trigger.MANUAL, done.requested_by)
                bus.publish_live("model", {"job": done.pk, "status": done.status, "version": done.model_version})
            except Exception:
                log.exception("training thread crashed")
            finally:
                connection.close()

        self.training_thread = threading.Thread(target=target, name="training", daemon=True)
        self.training_thread.start()

    def maybe_schedule_training(self):
        auto = ((config.ml_runtime() or {}).get("training") or {}).get("auto_retrain") or {}
        if not auto.get("enabled"):
            return
        local = timezone.localtime()
        if local.weekday() != int(auto.get("weekday", 0)) or local.hour != int(auto.get("hour", 3)):
            return
        if TrainingJob.objects.filter(created_at__gte=timezone.now() - timedelta(hours=20)).exists():
            return
        log.info("scheduling weekly automatic retrain")
        training_service.request_training()

    # ---------------------------------------------------------------- loop
    def run_forever(self):
        self.recover()
        log.info("forecast worker started (artifacts: %s)", settings.ML_ARTIFACTS_DIR)
        poll_every = settings.REALTIME["DB_POLL_SECONDS"]
        while not self.stop.is_set():
            try:
                self.stop.wait(1.0)
                close_old_connections()
                now = time.time()
                if now - self.last_poll >= poll_every:
                    self.last_poll = now
                    self.poll_database()
                if not self.process_queue():
                    trigger = self.due()
                    if trigger:
                        self.run_forecast(forecast_service.request_run(trigger))
                self.maybe_train()
                if now - self.last_cleanup >= 3600:
                    self.last_cleanup = now
                    deleted = forecast_service.cleanup()
                    if deleted:
                        log.info("deleted %s old forecast rows/runs", deleted)
                if now - self.last_beat >= 30:
                    self.last_beat = now
                    bus.heartbeat("forecast-worker", {
                        **self.stats, "pending_nodes": sorted(self.pending_nodes),
                        "training": bool(self.training_thread and self.training_thread.is_alive()),
                        "last_run_at": self.last_run,
                    })
            except Exception:
                log.exception("worker loop error; continuing in 5 s")
                connection.close()
                time.sleep(5)
