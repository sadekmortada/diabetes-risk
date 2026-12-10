"""Malformed and out-of-range answers are rejected with 422, never crash the service."""

import pytest

from tests.conftest import SAMPLE


@pytest.mark.parametrize("field, value", [
    ("BMI", -1), ("BMI", 500), ("BMI", 9),
    ("Age", 0), ("Age", 14),
    ("HighBP", 2), ("Sex", -1),
    ("GenHlth", 6), ("MentHlth", 31), ("Income", 9),
    ("BMI", "abc"), ("Age", 3.5), ("Smoker", None),
])
def test_out_of_range_or_wrong_type_is_rejected(ready_client, field, value):
    response = ready_client.post("/predict", json={**SAMPLE, field: value})
    assert response.status_code == 422


def test_missing_field_is_rejected(ready_client):
    incomplete = {key: value for key, value in SAMPLE.items() if key != "BMI"}
    assert ready_client.post("/predict", json=incomplete).status_code == 422


def test_unknown_field_is_rejected(ready_client):
    assert ready_client.post("/predict", json={**SAMPLE, "Weight": 80}).status_code == 422


@pytest.mark.parametrize("body", ["", "not json", "[]"])
def test_malformed_body_is_rejected(ready_client, body):
    response = ready_client.post("/predict", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_boundary_values_are_accepted(ready_client):
    lowest = {**SAMPLE, "BMI": 10, "Age": 1, "MentHlth": 0, "GenHlth": 1, "Income": 1, "Education": 1}
    highest = {**SAMPLE, "BMI": 100, "Age": 13, "MentHlth": 30, "GenHlth": 5, "Income": 8, "Education": 6}
    assert ready_client.post("/predict", json=lowest).status_code == 200
    assert ready_client.post("/predict", json=highest).status_code == 200
