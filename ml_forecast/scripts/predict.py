#!/usr/bin/env python3
"""Generate a 72-hour forecast with the active (or a given) model version.

  python scripts/predict.py --source db --output outputs/forecast.csv
  python scripts/predict.py --source csv --input fresh_readings.csv
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from _common import DEFAULT_ARTIFACTS, DEFAULT_CONFIG, REPO_ROOT, database_connection

import yaml

from smartcity_ml.data_io import write_csv_safe
from smartcity_ml.db_source import load_measurements
from smartcity_ml.preprocessing import load_config, load_sensor_csv
from smartcity_ml.registry import ModelRegistry
from smartcity_ml.service import forecast_network


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["db", "csv"], default="db")
    parser.add_argument("--input")
    parser.add_argument("--days", type=int, default=21, help="History window for --source db")
    parser.add_argument("--version", help="Model version (default: active)")
    parser.add_argument("--aliases", default=str(REPO_ROOT / "config" / "ml" / "runtime.yaml"))
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--artifacts-dir", default=str(DEFAULT_ARTIFACTS))
    parser.add_argument("--output", default="outputs/forecast_72h.csv")
    parser.add_argument("--eligibility-output", default="outputs/eligibility.csv")
    args = parser.parse_args()

    version, bundle = ModelRegistry(args.artifacts_dir).load(args.version)
    config = bundle["config"]
    if args.source == "csv":
        if not args.input:
            parser.error("--input is required for --source csv")
        frame = load_sensor_csv(args.input, config)
    else:
        since = datetime.now(timezone.utc) - timedelta(days=args.days)
        with database_connection() as conn:
            frame = load_measurements(conn, config, since=since)
    aliases = {}
    if args.aliases and Path(args.aliases).is_file():
        aliases = (yaml.safe_load(Path(args.aliases).read_text()) or {}).get("node_aliases") or {}
    result = forecast_network(bundle, frame, aliases)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    write_csv_safe(result.forecasts, args.output, index=False)
    write_csv_safe(result.eligibility, args.eligibility_output, index=False)
    print(json.dumps({"model_version": version, "origin": str(result.origin),
                      "rows": len(result.forecasts), "aliases": result.aliases_used}, indent=2))


if __name__ == "__main__":
    main()
