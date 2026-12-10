"""Load the approved champion once per process and report readiness only after it loaded.

MODEL_PATH (a local MLflow model folder) replaces the registry for CI smoke tests.
"""

import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

import mlflow.sklearn

from ml.registry import configure_tracking, get_champion, load_version


@dataclass
class ModelState:
    model: object = None
    info: dict = field(default_factory=dict)
    error: str | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)

    @property
    def ready(self):
        return self.model is not None


def load_once():
    """Return (model, info). Raises if no approved champion can be loaded."""
    local_path = os.getenv("MODEL_PATH")
    if local_path:
        return mlflow.sklearn.load_model(local_path), {
            "model_name": "local-test-model", "model_version": os.getenv("MODEL_VERSION_LABEL", "test"),
            "source": "MODEL_PATH",
        }
    client, name = configure_tracking()
    champion = get_champion(client, name)
    if champion is None:
        raise LookupError(f"No approved champion for model '{name}'")
    model = load_version(champion)
    return model, {
        "model_name": name,
        "model_version": str(champion.version),
        "dataset_version": champion.tags.get("dataset_version"),
        "model_kind": champion.tags.get("model_kind"),
        "approval_roc_auc": champion.tags.get("approval_roc_auc"),
        "source": "registry champion alias",
    }


def load_until_ready(state, log, retry_seconds=10.0, max_attempts=None):
    """Retry while the registry is asleep or unreachable; never serve a half-loaded model."""
    attempt = 0
    while max_attempts is None or attempt < max_attempts:
        attempt += 1
        try:
            model, info = load_once()
        except Exception as exc:  # noqa: BLE001 - any failure keeps the service not-ready
            state.error = f"{type(exc).__name__}: {exc}"[:300]
            log.error("model_load_failed", attempt=attempt, error=state.error)
            time.sleep(retry_seconds)
            continue
        info["loaded_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with state.lock:
            state.model, state.info, state.error = model, info, None
        log.info("model_loaded", **info)
        return True
    return False
