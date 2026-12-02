"""Write simulated node readings into the LOCAL DEMO database (testing only).

In production the Raspberry Pis POST to the ingestion service, which writes
smart_city_schema; the web app only reads it. For the local demo stack there is
no ingestion service, so this command inserts readings directly. The forecast
worker picks them up by polling the database, exactly as real readings.

Refuses to run unless DEMO_MODE=true or --force is given. Values continue each
node's most recent stored reading with a small random walk and a diurnal cycle.
"""
import math
import random
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections, connection

from apps.monitoring.services.nodes import list_nodes
from apps.monitoring.services.state import latest_readings
from apps.core.services import config

DEFAULTS = {"temperature": 14.0, "humidity": 60.0, "pressure": 1005.0, "pm25": 12.0, "pm10": 22.0,
            "uv": 1.0, "sound": 30.0, "rain": 250.0}


class Command(BaseCommand):
    help = "Insert simulated node readings into the local demo database every --interval seconds."

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=float, default=60.0)
        parser.add_argument("--nodes", nargs="*", help="Node names (default: all known nodes)")
        parser.add_argument("--count", type=int, default=0, help="Stop after N rounds (0 = forever)")
        parser.add_argument("--force", action="store_true", help="Run although DEMO_MODE is false")

    def handle(self, *args, **opts):
        if not (settings.DEMO_MODE or opts["force"]):
            raise CommandError("refusing to write simulated readings: set DEMO_MODE=true or pass --force")
        schema = connection.ops.quote_name(settings.SMART_CITY_SCHEMA)
        tz = ZoneInfo(config.app_config()["site"]["timezone"])
        state: dict[str, dict] = {}
        rounds = 0
        while True:
            close_old_connections()
            nodes = [n for n in list_nodes(use_cache=False) if not opts["nodes"] or n.name in opts["nodes"]]
            latest = latest_readings(datetime.now(tz), [n.id for n in nodes])
            rows = []
            for node in nodes:
                st = state.setdefault(node.name, {k: (latest.get(node.id, {}).get(k) or v) for k, v in DEFAULTS.items()})
                now = datetime.now(tz)
                day = math.sin((now.hour + now.minute / 60 - 9) / 24 * 2 * math.pi)
                st["temperature"] += random.gauss(0, 0.15) + 0.04 * day
                st["humidity"] = min(98, max(15, st["humidity"] + random.gauss(0, 0.6) - 0.1 * day))
                st["pm25"] = max(1, st["pm25"] + random.gauss(0, 0.8) + (0.15 if now.hour in (7, 8, 18, 19, 20) else -0.05))
                st["pm10"] = max(st["pm25"] * 1.2, st["pm10"] + random.gauss(0, 1.0))
                st["pressure"] += random.gauss(0, 0.05)
                st["uv"] = max(0.0, 6 * max(0.0, day) + random.gauss(0, 0.2))
                st["sound"] = min(100, max(5, st["sound"] + random.gauss(0, 3)))
                rows.append((now, node.id, "raspberry_pi_api", round(st["temperature"], 1), round(st["humidity"]),
                             round(st["pressure"], 2), round(st["pm25"], 1), round(st["pm10"], 1), 250,
                             int(st["sound"] * 2.55), int(st["sound"]),
                             int(min(255, (st["uv"] / 5 + 0.4) / 3.3 * 255)), round(st["uv"], 2), node.lat, node.lng))
            with connection.cursor() as cur:
                cur.executemany(f"""INSERT INTO {schema}.environmental_measurements
                    (measured_at, node_id, source_type, temperature_c, humidity_pct, pressure_hpa,
                     pm25_ug_m3, pm10_ug_m3, rain_raw, sound_raw, sound_index, uv_raw, uv_index_estimate,
                     latitude, longitude)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT DO NOTHING""", rows)
            rounds += 1
            self.stdout.write(f"stored round {rounds} for {len(nodes)} nodes")
            if opts["count"] and rounds >= opts["count"]:
                break
            time.sleep(opts["interval"])
