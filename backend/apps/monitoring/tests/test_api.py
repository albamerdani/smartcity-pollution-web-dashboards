from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.core.tests.factories import seed_network


class PublicApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_network(hours=72, step_minutes=15)

    def setUp(self):
        self.c = APIClient()

    def get(self, url, **params):
        r = self.c.get(url, params)
        self.assertEqual(r.status_code, 200, r.content[:300])
        return r.json()

    def test_config_and_overview(self):
        cfg = self.get("/api/v1/config/")
        self.assertEqual(len(cfg["time_windows"]), 11)
        ov = self.get("/api/v1/overview/")
        self.assertEqual(ov["nodes"], 3)
        self.assertEqual(ov["status_counts"].get("online"), 3)
        self.assertEqual(len(ov["city_summaries"]), 3)

    def test_map_state_every_time_window(self):
        for w in ["now", "1h", "3h", "6h", "12h", "1d", "2d", "3d", "1w", "2w", "1m"]:
            for mode in ("snapshot", "window"):
                data = self.get("/api/v1/map/state/", when=w, mode=mode)
                self.assertEqual(set(data["zones"]), {"temperature", "pm25", "pm10"})
        live = self.get("/api/v1/map/state/", when="now")
        self.assertGreater(len(live["zones"]["pm25"]["features"]), 0)

    def test_map_state_forecast_without_runs_is_empty_not_error(self):
        data = self.get("/api/v1/map/state/", source="forecast", horizon=6)
        self.assertTrue(all(n["values"]["pm25"] is None for n in data["nodes"]))

    def test_bad_parameters(self):
        self.assertEqual(self.c.get("/api/v1/map/state/", {"when": "5y"}).status_code, 400)
        self.assertEqual(self.c.get("/api/v1/timeseries/", {"param": "co2"}).status_code, 400)
        self.assertEqual(self.c.get("/api/v1/analytics/exceedances/", {"param": "temperature"}).status_code, 400)

    def test_series_endpoints(self):
        ts = self.get("/api/v1/timeseries/", param="pm25", city="tirana", period="24h")
        self.assertGreater(len(ts["points"]), 80)
        self.assertIsNotNone(ts["summary"]["avg"])
        self.get("/api/v1/timeseries/", param="temperature", node="elb_1", period="7d")
        self.assertEqual(len(self.get("/api/v1/analytics/daily/", param="pm10", days=10)["days"]), 10)
        self.get("/api/v1/analytics/diurnal/", param="humidity")
        self.get("/api/v1/analytics/exceedances/", param="pm25", days=5)

    def test_per_node_dashboard_series(self):
        ts = self.get("/api/v1/timeseries/nodes/", param="pm25", period="24h")
        names = [n["name"] for n in ts["node_list"]]
        self.assertEqual(len(names), 3)
        self.assertEqual(set(ts["nodes"]), set(names))
        self.assertTrue(all(len(ts["nodes"][n]) > 80 for n in names))
        # node_list follows the city order of config/app.yaml
        cities = [c["key"] for c in self.get("/api/v1/config/")["cities"]]
        order = [cities.index(n["city"]) for n in ts["node_list"]]
        self.assertEqual(order, sorted(order))
        daily = self.get("/api/v1/analytics/daily/", param="pm25", days=5)
        self.assertEqual(set(daily["nodes"]), set(names))
        self.assertTrue(all(len(v) == 5 for v in daily["nodes"].values()))
        self.assertIn("tirana", daily["cities"])          # per-city values are still there
        diurnal = self.get("/api/v1/analytics/diurnal/", param="pm25")
        self.assertTrue(all(len(v) == 24 for v in diurnal["nodes"].values()))
        self.assertTrue(any(x is not None for v in diurnal["nodes"].values() for x in v))
        self.assertEqual(self.c.get("/api/v1/timeseries/nodes/", {"period": "9y"}).status_code, 400)

    def test_nodes(self):
        self.assertEqual(len(self.get("/api/v1/nodes/")["nodes"]), 3)
        d = self.get("/api/v1/nodes/korca_1/")
        self.assertEqual(d["node"]["city"], "korca")
        self.assertIsNotNone(d["stats_24h"]["pm25"]["avg"])
        self.assertEqual(self.c.get("/api/v1/nodes/nope/").status_code, 404)

    def test_openapi_schema(self):
        r = self.c.get("/api/schema/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"/api/v1/map/state/", r.content)


class StaffApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_network(hours=24, step_minutes=30)
        User = get_user_model()
        User.objects.create_user("admin", password="S3cret-pass!", is_staff=True)
        User.objects.create_user("citizen", password="S3cret-pass!")

    def login(self, username):
        return APIClient().post("/api/v1/auth/login/", {"username": username, "password": "S3cret-pass!"}, format="json")

    def test_staff_login_and_endpoints(self):
        r = self.login("admin")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["user"]["is_staff"])
        c = APIClient()
        for url in ("/api/v1/staff/nodes/", "/api/v1/staff/forecast-runs/", "/api/v1/staff/models/"):
            self.assertEqual(c.get(url).status_code, 401)
        c.credentials(HTTP_AUTHORIZATION="Bearer " + r.json()["access"])
        health = c.get("/api/v1/staff/nodes/").json()["nodes"]
        self.assertEqual(len(health), 3)
        self.assertGreater(health[0]["completeness"], 0)
        detail = c.get("/api/v1/staff/nodes/elb_1/").json()
        self.assertGreater(len(detail["hourly_counts_7d"]), 20)
        self.assertEqual(c.get("/api/v1/auth/me/").json()["username"], "admin")
        models = c.get("/api/v1/staff/models/").json()
        self.assertTrue(models["active"])
        queued = c.post("/api/v1/staff/forecast-runs/", {}, format="json")
        self.assertEqual(queued.status_code, 202)
        self.assertEqual(queued.json()["status"], "queued")
        self.assertEqual(c.post("/api/v1/staff/forecast-runs/", {"model_version": "../etc"}, format="json").status_code, 400)

    def test_non_staff_cannot_log_in(self):
        self.assertEqual(self.login("citizen").status_code, 401)
