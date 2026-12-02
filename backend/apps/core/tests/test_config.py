from django.test import SimpleTestCase

from apps.core.services import classify, config


class ConfigTests(SimpleTestCase):
    def test_yaml_files_load(self):
        self.assertEqual([c["key"] for c in config.cities()], ["tirana", "elbasan", "korca"])
        self.assertIn("pm25", config.parameters())
        keys = [w["key"] for w in config.time_windows()]
        self.assertEqual(keys, ["now", "1h", "3h", "6h", "12h", "1d", "2d", "3d", "1w", "2w", "1m"])
        self.assertIn("node_aliases", config.ml_runtime())

    def test_pm25_levels(self):
        self.assertEqual(classify.level_for("pm25", 5), "green")
        self.assertEqual(classify.level_for("pm25", 10), "yellow")
        self.assertEqual(classify.level_for("pm25", 30), "orange")
        self.assertEqual(classify.level_for("pm25", 80), "red")
        self.assertEqual(classify.level_for("pm25", None), "nodata")

    def test_temperature_levels_both_sides(self):
        self.assertEqual(classify.level_for("temperature", -10), "red")
        self.assertEqual(classify.level_for("temperature", -2), "orange")
        self.assertEqual(classify.level_for("temperature", 5), "yellow")
        self.assertEqual(classify.level_for("temperature", 20), "green")
        self.assertEqual(classify.level_for("temperature", 33), "orange")
        self.assertEqual(classify.level_for("temperature", 38), "red")
        self.assertEqual(classify.level_info("temperature", 20)["label"]["en"], "Comfortable")

    def test_aqi(self):
        self.assertEqual(classify.aqi_from_pm25(12)["value"], 50)
        self.assertEqual(classify.aqi_from_pm25(35.4)["value"], 100)
        self.assertIsNone(classify.aqi_from_pm25(None)["value"])

    def test_public_config_shape(self):
        cfg = config.public_config()
        self.assertTrue(cfg["parameters"]["pm25"]["forecast"])
        self.assertFalse(cfg["parameters"]["uv"]["forecast"])
        self.assertIn("openstreetmap", cfg["map"]["tile_url"])
