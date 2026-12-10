"""The service loads the approved champion, never simply the newest registered version."""

import mlflow
import mlflow.sklearn
import pytest
from mlflow import MlflowClient

from app.logging_setup import configure_logging
from app.model_loader import ModelState, load_once, load_until_ready
from ml.registry import APPROVAL_TAG, APPROVED, CHAMPION


def register(model, name, approved):
    with mlflow.start_run():
        uri = mlflow.sklearn.log_model(model, artifact_path="model").model_uri
    version = mlflow.register_model(uri, name)
    client = MlflowClient()
    client.set_model_version_tag(name, version.version, "dataset_version", "v1")
    if approved:
        client.set_model_version_tag(name, version.version, APPROVAL_TAG, APPROVED)
    return str(version.version)


def test_loads_champion_when_a_newer_candidate_exists(local_registry, tiny_model):
    first = register(tiny_model, "diabetes-risk-test", approved=True)
    newer = register(tiny_model, "diabetes-risk-test", approved=False)
    MlflowClient().set_registered_model_alias("diabetes-risk-test", CHAMPION, first)
    model, info = load_once()
    assert (first, newer) == ("1", "2")
    assert info["model_version"] == "1"
    assert info["dataset_version"] == "v1"
    assert hasattr(model, "predict_proba")


def test_no_champion_means_not_ready(local_registry, tiny_model):
    register(tiny_model, "diabetes-risk-test", approved=True)
    with pytest.raises(LookupError):
        load_once()
    state = ModelState()
    assert load_until_ready(state, configure_logging(), retry_seconds=0, max_attempts=2) is False
    assert not state.ready and "LookupError" in state.error


def test_unapproved_champion_is_refused(local_registry, tiny_model):
    version = register(tiny_model, "diabetes-risk-test", approved=False)
    MlflowClient().set_registered_model_alias("diabetes-risk-test", CHAMPION, version)
    with pytest.raises(ValueError, match="approved"):
        load_once()


def test_local_model_path_for_smoke_tests(tmp_path, monkeypatch, tiny_model):
    path = tmp_path / "model"
    mlflow.sklearn.save_model(tiny_model, str(path))
    monkeypatch.setenv("MODEL_PATH", str(path))
    monkeypatch.setenv("MODEL_VERSION_LABEL", "smoke")
    state = ModelState()
    assert load_until_ready(state, configure_logging(), retry_seconds=0, max_attempts=1)
    assert state.ready and state.info["model_version"] == "smoke"
