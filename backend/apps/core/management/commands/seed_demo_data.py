"""Seed a LOCAL/DEMO database with real readings from the bundled dataset.

The hourly medians in ml_forecast/data/sensor_hourly_clean.csv (legacy
network, Feb–Jun 2026) are written to the demo nodes of config/nodes.yaml,
each node's series shifted in time so it ends one hour ago. This lets the
dashboards, map and ML forecasts be tried before real history exists.

Refuses to run unless DEMO_MODE=true or --force is given: it writes into
smart_city_schema, which in production belongs to the ingestion service.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from apps.core.services import config

# demo node -> (legacy sensor id in the dataset, node_type, communication_type, ADC scale)
DEMO_NODES = {
    "tir_21dhjetori": ("A8404172C75D105A", "arduino", "lorawan", 1023),
    "tir_upt": ("A84041DA335D105B", "arduino", "lorawan", 1023),
    "elb_1": ("raspberrypi_elb_nyja1", "raspberry_pi", "http_api", 255),
    "elb_2": ("raspberrypi_elb_nyja2", "raspberry_pi", "http_api", 255),
    "korca_1": ("raspberrypi_korce_1", "raspberry_pi", "http_api", 255),
    "korca_2": ("raspberrypi_Korca_Universiteti", "raspberry_pi", "http_api", 255),
}
CITY_NAMES = {"tirana": "Tirana", "elbasan": "Elbasan", "korca": "Korça"}
# Demo positions (real Pis report their own coordinates).
DEMO_SITES = {
    "tir_21dhjetori": ("tirana", "Tiranë — 21 Dhjetori", 41.3268, 19.8072),
    "tir_upt": ("tirana", "Tiranë — Universiteti Politeknik", 41.3186, 19.8202),
    "elb_1": ("elbasan", "Elbasan — Universiteti", 41.1125, 20.0822),
    "elb_2": ("elbasan", "Elbasan — Unaza", 41.0984, 20.1012),
    "korca_1": ("korca", "Korçë — Qendër", 40.6186, 20.7808),
    "korca_2": ("korca", "Korçë — Universiteti", 40.6142, 20.7846),
}


class Command(BaseCommand):
    help = "Seed demo history from the bundled dataset (local/demo databases only)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true")
        parser.add_argument("--if-empty", action="store_true", help="Do nothing when measurements exist")

    def handle(self, *args, **opts):
        if not (settings.DEMO_MODE or opts["force"]):
            raise CommandError("refusing to write demo data: set DEMO_MODE=true or pass --force")
        s = connection.ops.quote_name(settings.SMART_CITY_SCHEMA)
        with connection.cursor() as cur:
            cur.execute(f"SELECT count(*) FROM {s}.environmental_measurements")
            if opts["if_empty"] and cur.fetchone()[0] > 0:
                self.stdout.write("measurements already present; skipping demo seed")
                return
        hourly = pd.read_csv(settings.ML_ROOT / "data" / "sensor_hourly_clean.csv", parse_dates=["timestamp"])
        tz = ZoneInfo(config.app_config()["site"]["timezone"])
        end_local = timezone.now().astimezone(tz).replace(minute=0, second=0, microsecond=0, tzinfo=None) - timedelta(hours=1)
        total = 0
        with transaction.atomic(), connection.cursor() as cur:
            for node_name, (sensor, node_type, comm, scale) in DEMO_NODES.items():
                city_key, label, lat, lng = DEMO_SITES[node_name]
                city = CITY_NAMES[city_key]
                cur.execute(f"INSERT INTO {s}.cities (city_name, country_name) VALUES (%s, 'Albania') "
                            f"ON CONFLICT (city_name) DO NOTHING", [city])
                cur.execute(f"SELECT id FROM {s}.cities WHERE city_name = %s", [city])
                city_id = cur.fetchone()[0]
                cur.execute(f"SELECT id FROM {s}.locations WHERE city_id = %s AND location_name = %s", [city_id, label])
                row = cur.fetchone()
                if row:
                    loc_id = row[0]
                else:
                    cur.execute(f"INSERT INTO {s}.locations (city_id, location_name, latitude, longitude, description) "
                                f"VALUES (%s, %s, %s, %s, %s) RETURNING id",
                                [city_id, label, lat, lng, "demo site"])
                    loc_id = cur.fetchone()[0]
                cur.execute(f"""INSERT INTO {s}.nodes (node_name, node_external_id, node_type, communication_type,
                                location_id, microcontroller_model, script_version, notes)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, 'demo data (seed_demo_data)')
                                ON CONFLICT (node_name) DO NOTHING""",
                            [node_name, sensor, node_type, comm, loc_id,
                             "Raspberry Pi 4" if node_type == "raspberry_pi" else "Dragino LoRa", "2.2.0"])
                cur.execute(f"SELECT id FROM {s}.nodes WHERE node_name = %s", [node_name])
                node_id = cur.fetchone()[0]

                df = hourly[hourly["sensor_id"] == sensor].sort_values("timestamp")
                if df.empty:
                    continue
                shift = end_local - df["timestamp"].max()
                rows = []
                for r in df.itertuples(index=False):
                    def ob(col):
                        v = getattr(r, col)
                        return None if pd.isna(v) or getattr(r, f"{col}__observed") != 1 else float(v)
                    sound, uv = ob("sound_raw"), ob("uv_raw")
                    uv_v = uv / scale * 3.3 if uv is not None else None
                    local = (r.timestamp + shift + timedelta(minutes=30)).to_pydatetime().replace(tzinfo=tz)
                    rows.append((local, node_id, "arduino_lorawan" if comm == "lorawan" else "raspberry_pi_api",
                                 ob("temperature_c"), ob("humidity_pct"), ob("pressure_hpa"),
                                 ob("pm25_ugm3"), ob("pm10_ugm3"), ob("rain_raw"), sound,
                                 int(round(sound / scale * 100)) if sound is not None else None,
                                 uv, round(max(0.0, (uv_v - 0.4) * 5.0), 2) if uv_v is not None else None,
                                 lat, lng))
                cur.executemany(f"""INSERT INTO {s}.environmental_measurements
                    (measured_at, node_id, source_type, temperature_c, humidity_pct, pressure_hpa,
                     pm25_ug_m3, pm10_ug_m3, rain_raw, sound_raw, sound_index, uv_raw, uv_index_estimate,
                     latitude, longitude)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING""", rows)
                total += len(rows)
                self.stdout.write(f"{node_name:16s} <- {sensor:32s} {len(rows):5d} hourly readings")
        self.stdout.write(self.style.SUCCESS(f"seeded {total} demo readings"))
