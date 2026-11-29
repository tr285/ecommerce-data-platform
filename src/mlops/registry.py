"""MLflow experiment tracking and local-synced model registry with promotion guards."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib

DEFAULT_MODELS_DIR = Path("models")
REGISTRY_FILE = DEFAULT_MODELS_DIR / "registry.json"


def compute_dataset_version(paths: list[Path]) -> str:
    """Compute a deterministic short SHA-256 hash of input dataset files."""
    hasher = hashlib.sha256()
    for p in sorted(paths):
        if p.exists():
            hasher.update(p.name.encode("utf-8"))
            hasher.update(str(p.stat().st_size).encode("utf-8"))
    return hasher.hexdigest()[:12]


def _load_registry(registry_path: Path = REGISTRY_FILE) -> dict[str, Any]:
    if registry_path.exists():
        return json.loads(registry_path.read_text())
    return {"models": {}}


def _save_registry(data: dict[str, Any], registry_path: Path = REGISTRY_FILE) -> None:
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps(data, indent=2))


def log_and_register_model(
    model_name: str,
    model_obj: Any,
    params: dict[str, Any],
    metrics: dict[str, float],
    primary_metric: str,
    higher_is_better: bool = True,
    feature_names: list[str] | None = None,
    dataset_version: str = "unknown",
    models_dir: Path | str = DEFAULT_MODELS_DIR,
    experiment_name: str = "ecommerce-ml-platform",
) -> dict[str, Any]:
    """Log run to MLflow (if available) and register version with promotion guard."""
    m_dir = Path(models_dir)
    m_dir.mkdir(parents=True, exist_ok=True)
    reg_path = m_dir / "registry.json"

    # Try MLflow tracking
    mlflow_run_id = None
    try:
        import mlflow

        tracking_uri = os.getenv("MLFLOW_TRACKING_URI", f"file://{Path('mlruns').resolve()}")
        mlflow.set_tracking_uri(tracking_uri)
        mlflow.set_experiment(experiment_name)
        with mlflow.start_run(run_name=model_name) as run:
            mlflow.log_params({**params, "dataset_version": dataset_version})
            mlflow.log_metrics(metrics)
            if feature_names:
                mlflow.log_dict({"features": feature_names}, "features.json")
            mlflow_run_id = run.info.run_id
    except Exception:
        mlflow_run_id = None

    registry = _load_registry(reg_path)
    versions = registry["models"].setdefault(model_name, [])
    next_version = len(versions) + 1

    artifact_path = m_dir / f"{model_name}_v{next_version}.joblib"
    latest_path = m_dir / f"{model_name}.joblib"
    joblib.dump(model_obj, artifact_path)

    # Check current Production model
    current_prod = next((v for v in versions if v["stage"] == "Production"), None)
    new_score = float(metrics[primary_metric])

    should_promote = False
    if current_prod is None:
        should_promote = True
    else:
        prod_score = float(current_prod["metrics"][primary_metric])
        if higher_is_better:
            should_promote = new_score >= prod_score
        else:
            should_promote = new_score <= prod_score

    stage = "Staging"
    if should_promote:
        if current_prod is not None:
            current_prod["stage"] = "Archived"
        stage = "Production"
        joblib.dump(model_obj, latest_path)

    entry = {
        "model_name": model_name,
        "version": next_version,
        "stage": stage,
        "primary_metric": primary_metric,
        "higher_is_better": higher_is_better,
        "metrics": metrics,
        "params": params,
        "features": feature_names or [],
        "dataset_version": dataset_version,
        "artifact_path": str(artifact_path),
        "mlflow_run_id": mlflow_run_id,
        "trained_at": datetime.utcnow().isoformat(),
    }
    versions.append(entry)
    _save_registry(registry, reg_path)
    return entry


def rollback_model(
    model_name: str,
    target_version: int,
    models_dir: Path | str = DEFAULT_MODELS_DIR,
) -> dict[str, Any]:
    """Roll back a model in the registry to a specific prior version."""
    m_dir = Path(models_dir)
    reg_path = m_dir / "registry.json"
    registry = _load_registry(reg_path)
    versions = registry["models"].get(model_name, [])

    target_entry = next((v for v in versions if v["version"] == target_version), None)
    if target_entry is None:
        raise ValueError(f"Version {target_version} not found for model {model_name}")

    for v in versions:
        if v["stage"] == "Production":
            v["stage"] = "Archived"
    target_entry["stage"] = "Production"

    artifact = Path(target_entry["artifact_path"])
    if artifact.exists():
        joblib.dump(joblib.load(artifact), m_dir / f"{model_name}.joblib")

    _save_registry(registry, reg_path)
    return target_entry


def list_registered_models(models_dir: Path | str = DEFAULT_MODELS_DIR) -> dict[str, Any]:
    """Return all registered models and their versions."""
    return _load_registry(Path(models_dir) / "registry.json")
