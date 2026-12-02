from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.core.tests.factories import add_readings, create_node, seed_network
from apps.monitoring.models import Node, ReadOnlyError
from apps.monitoring.services import analytics, nodes, state, zones


class StateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ids = seed_network(hours=48, step_minutes=5)

    def test_nodes_are_assigned_to_cities(self):
        by_name = {n.name: n.city for n in nodes.list_nodes(use_cache=False)}
        self.assertEqual(by_name, {"elb_1": "elbasan", "korca_1": "korca", "tir_upt": "tirana"})

    def test_snapshot_now(self):
        s = state.measured_state("now")
        self.assertEqual(len(s["nodes"]), 3)
        for n in s["nodes"]:
            self.assertEqual(n["status"], "online")
            self.assertIsNotNone(n["values"]["pm25"])
        tirana = next(c for c in s["cities"] if c["key"] == "tirana")
        self.assertIn(tirana["levels"]["pm25"]["key"], ("orange", "red"))
        self.assertGreater(tirana["aqi"]["value"], 100)

    def test_snapshot_in_the_past_and_offline_beyond_data(self):
        past = state.measured_state("1d")
        self.assertTrue(all(n["values"]["pm25"] is not None for n in past["nodes"]))
        old = state.measured_state("1w")           # data only covers 48 h
        self.assertTrue(all(n["values"]["pm25"] is None for n in old["nodes"]))
        self.assertTrue(all(n["status"] == "nodata" for n in old["nodes"]))

    def test_window_average(self):
        w = state.measured_state("12h", "window")
        self.assertEqual(w["mode"], "window")
        n = w["nodes"][0]
        self.assertGreaterEqual(n["samples"], 140)
        self.assertGreaterEqual(n["peaks"]["pm25"], n["values"]["pm25"])

    def test_zones_are_coloured_cells(self):
        s = state.measured_state("now")
        fc = zones.zones_geojson("pm25", s)
        self.assertGreater(len(fc["features"]), 50)
        cities = {f["properties"]["city"] for f in fc["features"]}
        self.assertEqual(cities, {"tirana", "elbasan", "korca"})
        colours = {f["properties"]["color"] for f in fc["features"]}
        self.assertTrue(colours <= {"#22A65A", "#E8C031", "#E8772E", "#D0342C"})
        self.assertEqual(zones.zones_geojson("humidity", s)["features"], [])   # zones: false

    def test_series_and_analytics(self):
        node = nodes.get_node("elb_1")
        end = timezone.now()
        pts = analytics.series([node], "pm25", end - timedelta(hours=24), end)
        self.assertTrue(90 <= len(pts) <= 98)       # 15-minute buckets
        daily = analytics.daily_by_city("pm25", 7)
        self.assertEqual(len(daily["days"]), 7)
        self.assertIsNotNone(daily["cities"]["korca"][-1])
        diurnal = analytics.diurnal_by_city("temperature", 7)
        self.assertEqual(len(diurnal["cities"]["tirana"]), 24)
        exc = analytics.exceedances("pm25", 7)
        self.assertEqual(exc["limit"], 15)
        self.assertGreater(exc["cities"]["tirana"]["share"], 0.9)
        self.assertLess(exc["cities"]["elbasan"]["share"], 0.6)

    def test_models_are_read_only(self):
        with self.assertRaises(ReadOnlyError):
            Node.objects.first().save()

    def test_node_without_location_uses_nearest_city(self):
        self.assertEqual(nodes.resolve_city(["x"], 41.10, 20.09), "elbasan")
        self.assertIsNone(nodes.resolve_city(["x"], 42.5, 19.2))
        self.assertEqual(nodes.resolve_city(["Korce Center"], None, None), "korca")
