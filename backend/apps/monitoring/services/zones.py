"""Coloured map zones (GeoJSON) for temperature, PM2.5 and PM10.

Each city's zone radius is divided into square cells (`map.zone_cell_m`).
A cell's value is interpolated from the city's reporting nodes with inverse
distance weighting and classified into green / yellow / orange / red with the
bands in config/thresholds.yaml. Cells farther than `zone_max_distance_m`
from every node are left out so unmonitored ground is never painted.
"""
from __future__ import annotations

import math

from apps.core.services import classify, config

M_PER_DEG_LAT = 111_320.0


def _cells_for_city(center: tuple[float, float], radius_m: float, cell_m: float):
    lat0, lng0 = center
    m_per_deg_lng = M_PER_DEG_LAT * math.cos(math.radians(lat0))
    dlat, dlng = cell_m / M_PER_DEG_LAT, cell_m / m_per_deg_lng
    n = int(math.ceil(radius_m / cell_m))
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            if math.hypot(i * cell_m, j * cell_m) > radius_m:
                continue
            clat, clng = lat0 + i * dlat, lng0 + j * dlng
            yield clat, clng, dlat / 2, dlng / 2


def _distance_m(lat1, lng1, lat2, lng2) -> float:
    x = (lng2 - lng1) * M_PER_DEG_LAT * math.cos(math.radians((lat1 + lat2) / 2))
    y = (lat2 - lat1) * M_PER_DEG_LAT
    return math.hypot(x, y)


def zones_geojson(param: str, state: dict) -> dict:
    """Build a FeatureCollection for one parameter from a state dict."""
    p = config.parameters().get(param)
    if not p or not p.get("zones"):
        return {"type": "FeatureCollection", "features": [], "param": param}
    map_cfg = config.app_config().get("map", {})
    cell_m = float(map_cfg.get("zone_cell_m", 450))
    power = float(map_cfg.get("idw_power", 2))
    max_dist = float(map_cfg.get("zone_max_distance_m", 3500))
    features = []
    for city in config.cities():
        points = [
            (n["lat"], n["lng"], n["values"][param])
            for n in state["nodes"]
            if n["city"] == city["key"] and n.get("usable", True)
            and n["lat"] is not None and n["values"].get(param) is not None
        ]
        if not points:
            continue
        for clat, clng, hlat, hlng in _cells_for_city(tuple(city["center"]), float(city.get("zone_radius_m", 3500)), cell_m):
            num = den = 0.0
            nearest = math.inf
            for plat, plng, value in points:
                d = _distance_m(clat, clng, plat, plng)
                nearest = min(nearest, d)
                w = 1.0 / max(d, 25.0) ** power
                num += w * value
                den += w
            if nearest > max_dist:
                continue
            value = num / den
            level = classify.level_info(param, value)
            features.append({
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [[
                    [round(clng - hlng, 6), round(clat - hlat, 6)],
                    [round(clng + hlng, 6), round(clat - hlat, 6)],
                    [round(clng + hlng, 6), round(clat + hlat, 6)],
                    [round(clng - hlng, 6), round(clat + hlat, 6)],
                    [round(clng - hlng, 6), round(clat - hlat, 6)],
                ]]},
                "properties": {
                    "city": city["key"],
                    "value": round(value, 2),
                    "level": level["key"],
                    "color": level["color"],
                    # fade with distance from the nearest node (0.25–0.6 opacity)
                    "opacity": round(max(0.25, 0.6 - 0.35 * nearest / max_dist), 3),
                },
            })
    return {"type": "FeatureCollection", "param": param, "features": features}
