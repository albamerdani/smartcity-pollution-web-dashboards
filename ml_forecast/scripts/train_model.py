#!/usr/bin/env python3
"""Train a new model version and (optionally) activate it.

  # bootstrap model from the bundled hourly dataset
  python scripts/train_model.py --source hourly-csv --label bootstrap
  # retrain from the last 120 days in PostgreSQL
  python scripts/train_model.py --source db --days 120
  # retrain from a raw 16-column CSV / XLSX export
  python scripts/train_model.py --source csv --input readings.csv
"""
from __future__ import annotations

import argparse
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from _common import DEFAULT_ARTIFACTS, DEFAULT_CONFIG, ML_ROOT, database_connection

from smartcity_ml.data_io import xlsx_to_csv
from smartcity_ml.db_source import hourly_csv_to_source_frame, load_measurements
from smartcity_ml.preprocessing import load_config, load_sensor_csv
from smartcity_ml.registry import ModelRegistry


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["db", "csv", "hourly-csv"], default="db")
    parser.add_argument("--input", help="CSV/XLSX for --source csv, hourly CSV for --source hourly-csv")
    parser.add_argument("--days", type=int, default=180, help="History window for --source db")
    parser.add_argument("--schema", default="smart_city_schema")
    parser.add_argument("--label", default=None)
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--artifacts-dir", default=str(DEFAULT_ARTIFACTS))
    parser.add_argument("--no-activate", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config)
    if args.source == "hourly-csv":
        frame = hourly_csv_to_source_frame(args.input or ML_ROOT / "data" / "sensor_hourly_clean.csv", config)
    elif args.source == "csv":
        if not args.input:
            parser.error("--input is required for --source csv")
        path = Path(args.input)
        if path.suffix.lower() == ".xlsx":
            with tempfile.TemporaryDirectory() as tmp:
                csv_path = Path(tmp) / "readings.csv"
                xlsx_to_csv(path, csv_path, expected_columns=int(config["data"]["expected_columns"]),
                            expected_header=config["data"]["source_columns"])
                frame = load_sensor_csv(csv_path, config)
        else:
            frame = load_sensor_csv(path, config)
    else:
        since = datetime.now(timezone.utc) - timedelta(days=args.days)
        with database_connection() as conn:
            frame = load_measurements(conn, config, since=since, schema=args.schema)
    print(f"Training on {len(frame):,} readings from {frame['indoor_lora_dev_eui'].nunique()} sensors")
    registry = ModelRegistry(args.artifacts_dir)
    version = registry.train(frame, config, label=args.label or args.source, activate=not args.no_activate)
    print(f"Model version {version} written{'' if args.no_activate else ' and activated'}")


if __name__ == "__main__":
    main()
