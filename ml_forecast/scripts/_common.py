"""Shared CLI helpers: locate the package, config and model registry."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ML_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ML_ROOT.parent
sys.path.insert(0, str(ML_ROOT))

DEFAULT_CONFIG = Path(os.getenv("ML_CONFIG_PATH", REPO_ROOT / "config" / "ml" / "model_config.yaml"))
DEFAULT_ARTIFACTS = Path(os.getenv("ML_ARTIFACTS_DIR", ML_ROOT / "artifacts"))


def database_connection():
    """psycopg 3 connection from DATABASE_URL or the POSTGRES_* variables."""
    import psycopg

    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url)
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
