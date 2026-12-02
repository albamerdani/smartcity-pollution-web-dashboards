"""Node registry: database nodes merged with display metadata from config/nodes.yaml.

Each node is assigned to one configured city (Tirana, Elbasan, Korça):
1. `city` in nodes.yaml, else
2. the database city / location name matched against `cities[].match`, else
3. the nearest city centre within `assign_radius_km` of its coordinates.
"""
from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, field

from django.conf import settings
from django.core.cache import cache
from django.db import connection

from apps.core.services import config

CACHE_KEY = "monitoring:nodes:v1"
CACHE_SECONDS = 30


@dataclass
class NodeInfo:
    id: int
    name: str
    label: dict
    city: str | None
    lat: float | None
    lng: float | None
    address: str | None
    technology: str
    interval_seconds: int
    active: bool
    public: bool
    node_type: str
    communication_type: str
    location_name: str | None = None
    script_version: str | None = None
    firmware_version: str | None = None
    microcontroller_model: str | None = None
    meta: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


def haversine_km(lat1, lng1, lat2, lng2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _norm(text: str | None) -> str:
    text = (text or "").lower()
    for a, b in (("ë", "e"), ("ç", "c")):
        text = text.replace(a, b)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def resolve_city(names: list[str | None], lat: float | None, lng: float | None) -> str | None:
    cities = config.cities()
    for name in names:
        n = _norm(name)
        if not n:
            continue
        for c in cities:
            for m in c.get("match", []) + [c["key"]]:
                token = _norm(m)
                if token and (n == token or re.search(rf"\b{re.escape(token)}\b", n)):
                    return c["key"]
    if lat is not None and lng is not None:
        best = min(cities, key=lambda c: haversine_km(lat, lng, *c["center"]))
        if haversine_km(lat, lng, *best["center"]) <= float(best.get("assign_radius_km", 25)):
            return best["key"]
    return None


def _load_from_db() -> list[NodeInfo]:
    schema = connection.ops.quote_name(settings.SMART_CITY_SCHEMA)
    sql = f"""
        SELECT n.id, n.node_name, n.node_type, n.communication_type, n.active,
               n.script_version, n.firmware_version, n.microcontroller_model, n.meta,
               l.location_name, l.latitude, l.longitude, l.description, c.city_name
        FROM {schema}.nodes n
        LEFT JOIN {schema}.locations l ON l.id = n.location_id
        LEFT JOIN {schema}.cities c ON c.id = l.city_id
        ORDER BY n.node_name
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        rows = cursor.fetchall()
    meta = config.nodes_meta()
    status_cfg = config.app_config().get("node_status", {})
    default_interval = int(status_cfg.get("default_interval_seconds", 300))
    out = []
    for (node_id, name, node_type, comm, active, script, fw, model, node_meta,
         loc_name, lat, lng, description, city_name) in rows:
        m = meta.get(name, {})
        lat = m.get("lat", lat)
        lng = m.get("lng", lng)
        city = m.get("city") or resolve_city([city_name, loc_name, name], lat, lng)
        if (lat is None or lng is None) and city:
            # no coordinates at all: place the node at its city centre
            lat, lng = config.city(city)["center"]
        label = m.get("label") or {"sq": loc_name or name, "en": loc_name or name}
        tech = m.get("technology") or ("lorawan" if comm == "lorawan" else "rpi_api")
        out.append(NodeInfo(
            id=node_id, name=name, label=label, city=city, lat=lat, lng=lng,
            address=m.get("address") or description, technology=tech,
            interval_seconds=int(m.get("interval_seconds", default_interval)),
            active=bool(active) and m.get("active", True), public=m.get("public", True),
            node_type=node_type, communication_type=comm, location_name=loc_name,
            script_version=script, firmware_version=fw, microcontroller_model=model,
            meta=node_meta or {},
        ))
    return out


def list_nodes(use_cache: bool = True) -> list[NodeInfo]:
    if use_cache:
        cached = cache.get(CACHE_KEY)
        if cached is not None:
            return cached
    nodes = _load_from_db()
    cache.set(CACHE_KEY, nodes, CACHE_SECONDS)
    return nodes


def public_nodes() -> list[NodeInfo]:
    return [n for n in list_nodes() if n.public]


def get_node(name: str) -> NodeInfo | None:
    return next((n for n in list_nodes() if n.name == name), None)


def nodes_in_city(city_key: str) -> list[NodeInfo]:
    return [n for n in public_nodes() if n.city == city_key]


def status_for(node: NodeInfo, age_seconds: float | None) -> str:
    if not node.active:
        return "inactive"
    if age_seconds is None:
        return "nodata"
    cfg = config.app_config().get("node_status", {})
    interval = max(1, node.interval_seconds)
    if age_seconds <= interval * float(cfg.get("online_factor", 2)):
        return "online"
    if age_seconds <= interval * float(cfg.get("delayed_factor", 6)):
        return "delayed"
    return "offline"
