"""Shared fixtures: a tiny model trained on synthetic answers and a throwaway local MLflow registry."""

import mlflow
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.model_loader import ModelState
from ml.model import build_model
from ml.schema import COLUMNS, FEATURES, LABEL, ROW_ID, limits


def synthetic_frame(rows=400, seed=0, start_row=1):
    """Valid survey-shaped rows whose label depends on BMI, age and blood pressure."""
    rng = np.random.default_rng(seed)
    data = {feature: rng.integers(limits(feature)[0], limits(feature)[1] + 1, rows) for feature in FEATURES}
    data["BMI"] = rng.integers(18, 45, rows)
    risk = (data["BMI"] - 18) / 27 + data["Age"] / 13 + data["HighBP"]
    data[LABEL] = (risk + rng.normal(0, 0.4, rows) > 1.6).astype(int)
    frame = pd.DataFrame(data)
    frame.insert(0, ROW_ID, range(start_row, start_row + rows))
    return frame.loc[:, list(COLUMNS)]


@pytest.fixture(scope="session")
def tiny_model():
    frame = synthetic_frame()
    return build_model("logistic_regression").fit(frame.loc[:, list(FEATURES)], frame[LABEL])


@pytest.fixture
def ready_client(tiny_model):
    state = ModelState(model=tiny_model, info={"model_name": "diabetes-risk", "model_version": "7"})
    with TestClient(create_app(state=state, load_model=False)) as client:
        yield client


@pytest.fixture
def loading_client():
    with TestClient(create_app(state=ModelState(), load_model=False)) as client:
        yield client


@pytest.fixture
def local_registry(tmp_path, monkeypatch):
    """An isolated SQLite-backed MLflow server-less registry, so CI never needs real credentials."""
    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    monkeypatch.setenv("MLFLOW_REGISTRY_URI", uri)
    monkeypatch.setenv("MODEL_NAME", "diabetes-risk-test")
    monkeypatch.delenv("MODEL_PATH", raising=False)
    monkeypatch.chdir(tmp_path)
    # MLflow keeps the URI in a global: point it at this test's fresh database explicitly.
    mlflow.set_tracking_uri(uri)
    mlflow.set_registry_uri(uri)
    return uri


SAMPLE = {
    "HighBP": 1, "HighChol": 1, "CholCheck": 1, "BMI": 34, "Smoker": 1, "Stroke": 0,
    "HeartDiseaseorAttack": 0, "PhysActivity": 0, "Fruits": 0, "Veggies": 1, "HvyAlcoholConsump": 0,
    "AnyHealthcare": 1, "NoDocbcCost": 0, "GenHlth": 4, "MentHlth": 5, "PhysHlth": 10, "DiffWalk": 1,
    "Sex": 1, "Age": 10, "Education": 4, "Income": 3,
}
