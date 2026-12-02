"""High-level forecasting entry point used by the web application.

Adds what the training core does not know about:

* **node aliases** — a model trained on the legacy network knows sensors such
  as ``raspberrypi_korce_1``; the live Raspberry Pi reports as ``korca_1``.
  An alias lets the trained per-sensor model serve the renamed node until a
  model retrained on database history knows the new name directly.
* **canonical parameter keys** shared with the web app
  (``pm25``, ``temperature`` …) instead of the model's column names.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import pandas as pd

from .modeling import forecast_from_loaded_bundle
from .preprocessing import prepare_frame

log = logging.getLogger("smartcity_ml.service")

# model target column -> canonical web-app parameter key
TARGET_KEYS = {
    "pm25_ugm3": "pm25",
    "pm10_ugm3": "pm10",
    "temperature_c": "temperature",
    "humidity_pct": "humidity",
    "pressure_hpa": "pressure",
    "rain_raw": "rain",          # the web app's "rain" parameter is the raw signal too
    "sound_raw": "sound_raw",    # raw ADC signal, NOT the 0-100 sound index
    "uv_raw": "uv_raw",          # raw ADC signal, NOT the UV-index estimate
}
KEY_TARGETS = {v: k for k, v in TARGET_KEYS.items()}


@dataclass
class NetworkForecast:
    origin: pd.Timestamp | None
    forecasts: pd.DataFrame
    eligibility: pd.DataFrame
    aliases_used: dict[str, str] = field(default_factory=dict)


def known_sensors(bundle: dict) -> set[str]:
    return {str(s) for info in bundle["targets"].values() for s in info["sensor_categories"]}


def resolve_aliases(node_names: list[str], bundle: dict, aliases: dict[str, str]) -> dict[str, str]:
    """Map node name -> model sensor id for nodes the model does not know directly."""

    known = known_sensors(bundle)
    taken = {name for name in node_names if name in known}
    resolved: dict[str, str] = {}
    for name in node_names:
        if name in known:
            continue
        target = aliases.get(name)
        if not target or target not in known:
            continue
        if target in taken:
            log.warning("alias %s -> %s ignored: sensor id already used", name, target)
            continue
        resolved[name] = target
        taken.add(target)
    return resolved


def forecast_network(bundle: dict, source_frame: pd.DataFrame,
                     aliases: dict[str, str] | None = None) -> NetworkForecast:
    """Forecast every eligible node/target pair from a validated source frame."""

    empty = NetworkForecast(None, pd.DataFrame(), pd.DataFrame())
    if source_frame.empty:
        return empty
    config = bundle["config"]
    names = sorted(source_frame["indoor_lora_dev_eui"].astype(str).unique())
    mapping = resolve_aliases(names, bundle, aliases or {})
    reverse = {v: k for k, v in mapping.items()}

    frame = source_frame.copy()
    for column in ("indoor_lora_dev_eui", "indoor_lora_dev_adr"):
        frame[column] = frame[column].astype(str).replace(mapping)
    known = known_sensors(bundle)
    if not frame["indoor_lora_dev_eui"].isin(known).any():
        log.info("no node is known to the model (nodes=%s)", names)
        eligibility = pd.DataFrame({
            "sensor_id": names, "target": None, "eligibility_reason": "UNKNOWN_SENSOR", "active": False,
        })
        return NetworkForecast(None, pd.DataFrame(), eligibility)

    prepared = prepare_frame(frame, config)
    forecasts, eligibility = forecast_from_loaded_bundle(bundle, prepared)

    for result in (forecasts, eligibility):
        if not result.empty:
            result["model_sensor_id"] = result["sensor_id"]
            result["sensor_id"] = result["sensor_id"].astype(str).replace(reverse)
            result["param"] = result["target"].map(TARGET_KEYS)
    origin = pd.Timestamp(forecasts["origin"].iloc[0]) if not forecasts.empty else None
    return NetworkForecast(origin, forecasts, eligibility, mapping)
