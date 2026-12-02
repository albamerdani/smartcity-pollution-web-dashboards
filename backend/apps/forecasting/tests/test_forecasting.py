"""End-to-end ML forecast against the test database with the bundled bootstrap model."""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.core.tests.factories import seed_network
from apps.forecasting.models import ForecastPoint, ForecastRun, JobStatus
from apps.forecasting.services import forecast_service
from apps.forecasting.services.map_state import forecast_state
from apps.forecasting.services.worker import ForecastWorker


class ForecastTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # 16 days hourly: the model needs 168 h of lags and >=50 % of 336 h coverage
        seed_network(hours=24 * 16, step_minutes=60)

    def test_full_run_with_aliases(self):
        run = forecast_service.execute_run(forecast_service.request_run(ForecastRun.Trigger.MANUAL))
        self.assertEqual(run.status, JobStatus.SUCCEEDED, run.error)
        self.assertGreater(run.points, 0)
        # elb_1 / korca_1 / tir_upt are unknown to the bootstrap model: served through aliases
        self.assertEqual(set(run.aliases), {"elb_1", "korca_1", "tir_upt"})
        params = set(ForecastPoint.objects.filter(run=run).values_list("param", flat=True))
        self.assertTrue({"pm25", "pm10", "temperature"} <= params)
        horizons = set(ForecastPoint.objects.filter(run=run, node_name="korca_1", param="pm25")
                       .values_list("horizon_hour", flat=True))
        self.assertEqual(horizons, set(range(1, 73)))

        state = forecast_state("now", 6)
        korca = next(c for c in state["cities"] if c["key"] == "korca")
        self.assertIsNotNone(korca["values"]["pm25"])
        # raw-signal forecasts (UV, noise ADC) must never appear as UV index / noise index
        self.assertTrue(all(n["values"]["uv"] is None and n["values"]["sound"] is None for n in state["nodes"]))
        self.assertTrue(ForecastPoint.objects.filter(run=run, param="uv_raw").exists())
        series = forecast_service.node_series(["korca_1"], "pm25")
        self.assertEqual(len(series["points"]), 72)
        city = forecast_service.node_series(["korca_1", "elb_1"], "temperature")
        self.assertEqual(len(city["points"]), 72)

        # "what did the model predict for 3 h from origin?" — seen from 3 h later
        target = run.origin + timedelta(hours=3, minutes=10)
        values, meta = forecast_service.values_predicted_for(target)
        self.assertIn("korca_1", values)

    def test_failed_run_is_recorded(self):
        run = forecast_service.request_run(ForecastRun.Trigger.MANUAL, model_version="does-not-exist")
        run = forecast_service.execute_run(run)
        self.assertEqual(run.status, JobStatus.FAILED)
        self.assertIn("not found", run.error)


class WorkerDecisionTests(TestCase):
    def test_debounce_min_interval_and_new_hour(self):
        import time

        w = ForecastWorker()
        w.last_run = time.time()
        self.assertIsNone(w.due())                         # nothing pending
        now = timezone.now().replace(minute=50)
        w.on_trigger("elb_1", now, "database")
        self.assertIsNone(w.due())                         # debounce not elapsed
        w.last_trigger -= 60
        self.assertIsNone(w.due())                         # min interval not elapsed, same hour
        w.on_trigger("elb_1", now + timedelta(minutes=15), "database")   # crosses into a new hour
        w.last_trigger -= 60
        self.assertEqual(w.due(), ForecastRun.Trigger.DATABASE)
        # a continuous stream (never quiet) still runs after max_wait_seconds
        w.pending_new_hour = False
        w.last_run = time.time() - 400
        w.last_trigger = time.time()
        self.assertIsNone(w.due())
        w.first_pending = time.time() - 120
        self.assertEqual(w.due(), ForecastRun.Trigger.DATABASE)
        w.pending_nodes.clear()
        w.last_run -= 3601
        self.assertEqual(w.due(), ForecastRun.Trigger.SCHEDULE)
