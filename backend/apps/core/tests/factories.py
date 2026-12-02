"""Helpers that write synthetic sensor data into the test smart_city_schema."""
import math
import random
from datetime import timedelta

from django.conf import settings
from django.db import connection
from django.utils import timezone

from apps.monitoring.services import nodes as node_service

NODES = {
    # name: (city, lat, lng, base pm25, base temperature)
    "elb_1": ("Elbasan", 41.1125, 20.0822, 12.0, 15.0),
    "korca_1": ("Korça", 40.6186, 20.7808, 30.0, 8.0),
    "tir_upt": ("Tirana", 41.3186, 19.8202, 55.0, 18.0),
}


def _s():
    return connection.ops.quote_name(settings.SMART_CITY_SCHEMA)


def create_node(name, city, lat, lng):
    s = _s()
    with connection.cursor() as cur:
        cur.execute(f"INSERT INTO {s}.cities (city_name) VALUES (%s) ON CONFLICT (city_name) DO NOTHING", [city])
        cur.execute(f"SELECT id FROM {s}.cities WHERE city_name=%s", [city])
        city_id = cur.fetchone()[0]
        cur.execute(f"INSERT INTO {s}.locations (city_id, location_name, latitude, longitude) VALUES (%s,%s,%s,%s) "
                    f"RETURNING id", [city_id, f"{name} site", lat, lng])
        loc = cur.fetchone()[0]
        cur.execute(f"INSERT INTO {s}.nodes (node_name, node_type, communication_type, location_id) "
                    f"VALUES (%s,'raspberry_pi','http_api',%s) RETURNING id", [name, loc])
        return cur.fetchone()[0]


def add_readings(node_id, hours, base_pm, base_t, step_minutes=60, end=None, seed=1):
    rnd = random.Random(seed)
    end = end or timezone.now() - timedelta(minutes=2)
    rows = []
    n = int(hours * 60 / step_minutes)
    for i in range(n):
        t = end - timedelta(minutes=step_minutes * i)
        day = math.sin((t.hour - 9) / 24 * 2 * math.pi)
        rows.append((t, node_id, base_t + 5 * day + rnd.gauss(0, 0.3), 60 - 10 * day, 1000.0,
                     max(0.5, base_pm + 4 * day + rnd.gauss(0, 1)), max(1, base_pm * 1.6 + rnd.gauss(0, 1)),
                     200, 120, 40, 30, 1.0))
    with connection.cursor() as cur:
        cur.executemany(f"""INSERT INTO {_s()}.environmental_measurements
            (measured_at, node_id, source_type, temperature_c, humidity_pct, pressure_hpa, pm25_ug_m3, pm10_ug_m3,
             rain_raw, sound_raw, sound_index, uv_raw, uv_index_estimate)
            VALUES (%s,%s,'raspberry_pi_api',%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", rows)
    return len(rows)


def seed_network(hours=24 * 16, step_minutes=60):
    ids = {}
    for name, (city, lat, lng, pm, t) in NODES.items():
        ids[name] = create_node(name, city, lat, lng)
        add_readings(ids[name], hours, pm, t, step_minutes, seed=len(ids))
    from django.core.cache import cache

    cache.delete(node_service.CACHE_KEY)
    return ids
