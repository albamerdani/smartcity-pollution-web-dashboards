"""Versioned model registry on the filesystem.

    <root>/
      active.json                      {"version": "20261125T101500Z-db"}
      models/<version>/
        environmental_forecasting_model.joblib
        model_manifest.json
        training_source.csv.gz         (exact training input, hashed in manifest)
        outputs/                       metrics, selection, backtests, importance …

Every version is immutable once written. Activation only rewrites the small
``active.json`` pointer (atomically), so a failed training run can never break
the model that is serving forecasts.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .data_io import write_json
from .modeling import load_verified_bundle, train_and_evaluate
from .preprocessing import prepare_frame

BUNDLE_FILE = "environmental_forecasting_model.joblib"
MANIFEST_FILE = "model_manifest.json"
_VERSION_RE = re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]{0,80}$")


class ModelNotFound(Exception):
    pass


class ModelRegistry:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.models_dir = self.root / "models"
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self._cache: dict[tuple[str, float], dict] = {}
        self._lock = threading.Lock()

    # ------------------------------------------------------------ queries
    def _version_dir(self, version: str) -> Path:
        if not _VERSION_RE.match(version or ""):
            raise ModelNotFound(f"Invalid model version {version!r}")
        path = self.models_dir / version
        if not (path / BUNDLE_FILE).is_file() or not (path / MANIFEST_FILE).is_file():
            raise ModelNotFound(f"Model version {version!r} not found")
        return path

    def manifest(self, version: str) -> dict:
        return json.loads((self._version_dir(version) / MANIFEST_FILE).read_text(encoding="utf-8"))

    def list_versions(self) -> list[dict]:
        active = self.active_version()
        out = []
        for path in sorted(self.models_dir.iterdir(), reverse=True):
            if not (path / MANIFEST_FILE).is_file():
                continue
            try:
                manifest = json.loads((path / MANIFEST_FILE).read_text(encoding="utf-8"))
            except ValueError:
                continue
            out.append({
                "version": path.name,
                "active": path.name == active,
                "created_at_utc": manifest.get("created_at_utc"),
                "source_data_cutoff": manifest.get("source_data_cutoff"),
                "bundle_version": manifest.get("bundle_version"),
                "training_label": manifest.get("training_label"),
                "training_rows": manifest.get("training_rows"),
                "targets": {
                    target: {
                        "champion": info.get("champion_name"),
                        "release_status": info.get("release_status"),
                        "sensors": info.get("sensor_categories", []),
                    }
                    for target, info in (manifest.get("targets") or {}).items()
                },
                "skipped_targets": manifest.get("skipped_targets", {}),
            })
        return out

    def active_version(self) -> str | None:
        pointer = self.root / "active.json"
        if pointer.is_file():
            try:
                version = json.loads(pointer.read_text(encoding="utf-8")).get("version")
                self._version_dir(version)
                return version
            except (ValueError, ModelNotFound):
                pass
        versions = [p.name for p in sorted(self.models_dir.iterdir(), reverse=True)
                    if (p / BUNDLE_FILE).is_file()]
        return versions[0] if versions else None

    def activate(self, version: str) -> None:
        self._version_dir(version)
        payload = json.dumps({"version": version, "activated_at_utc": _utc_now()}, indent=2)
        fd, tmp = tempfile.mkstemp(dir=self.root, prefix=".active-")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp, self.root / "active.json")

    def load(self, version: str | None = None) -> tuple[str, dict]:
        """Load and integrity-verify a bundle (cached per file modification time)."""

        version = version or self.active_version()
        if not version:
            raise ModelNotFound("No trained model is available yet")
        path = self._version_dir(version) / BUNDLE_FILE
        key = (version, path.stat().st_mtime)
        with self._lock:
            if key not in self._cache:
                self._cache.clear()
                self._cache[key] = load_verified_bundle(path)
            return version, self._cache[key]

    # ------------------------------------------------------------ training
    def train(self, source_frame: pd.DataFrame, config: dict, label: str = "db",
              activate: bool = True) -> str:
        if source_frame.empty:
            raise ValueError("Training data is empty")
        label = re.sub(r"[^0-9A-Za-z_-]", "", label)[:30] or "model"
        version = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{label}"
        final_dir = self.models_dir / version
        work_dir = Path(tempfile.mkdtemp(dir=self.models_dir, prefix=f".{version}-"))
        try:
            source_path = work_dir / "training_source.csv.gz"
            source_frame.to_csv(source_path, index=False, compression="gzip")
            prepared = prepare_frame(source_frame, config)
            train_and_evaluate(
                prepared=prepared,
                config=config,
                processed_csv_path=source_path,
                artifacts_dir=work_dir,
                outputs_dir=work_dir / "outputs",
            )
            manifest_path = work_dir / MANIFEST_FILE
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["training_label"] = label
            manifest["training_rows"] = int(len(source_frame))
            manifest["training_sensors"] = sorted(source_frame["indoor_lora_dev_eui"].astype(str).unique())
            write_json(manifest_path, manifest)
            os.replace(work_dir, final_dir)
        except Exception:
            _rmtree(work_dir)
            raise
        if activate:
            self.activate(version)
        return version


def _rmtree(path: Path) -> None:
    for child in sorted(path.rglob("*"), reverse=True):
        child.unlink() if child.is_file() or child.is_symlink() else child.rmdir()
    if path.exists():
        path.rmdir()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()
