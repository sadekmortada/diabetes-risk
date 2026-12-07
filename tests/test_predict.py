"""A valid request returns a well-formed prediction from the loaded model."""

import pytest

from app.schemas import risk_band
from tests.conftest import SAMPLE


def test_prediction_has_expected_format(ready_client):
    response = ready_client.post("/predict", json=SAMPLE)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"probability", "risk_band", "model_name", "model_version"}
    assert 0.0 <= body["probability"] <= 1.0
    assert body["risk_band"] == risk_band(body["probability"])
    assert body["model_version"] == "7"
    assert response.headers["X-Request-ID"]


def test_higher_risk_profile_scores_higher(ready_client):
    low = {**SAMPLE, "HighBP": 0, "BMI": 20, "Age": 1}
    low_p = ready_client.post("/predict", json=low).json()["probability"]
    high_p = ready_client.post("/predict", json=SAMPLE).json()["probability"]
    assert high_p > low_p


@pytest.mark.parametrize("probability, band", [(0.0, "low"), (0.19, "low"), (0.2, "medium"),
                                                (0.49, "medium"), (0.5, "high"), (1.0, "high")])
def test_risk_band_edges(probability, band):
    assert risk_band(probability) == band


def test_request_id_is_echoed(ready_client):
    response = ready_client.post("/predict", json=SAMPLE, headers={"X-Request-ID": "abc123"})
    assert response.headers["X-Request-ID"] == "abc123"


def test_model_info_and_readiness(ready_client, loading_client):
    assert ready_client.get("/ready").status_code == 200
    assert ready_client.get("/model-info").json()["model_version"] == "7"
    assert loading_client.get("/ready").status_code == 503
    assert loading_client.post("/predict", json=SAMPLE).status_code == 503
    assert loading_client.get("/health").status_code == 200
