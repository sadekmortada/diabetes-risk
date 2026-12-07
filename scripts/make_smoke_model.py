"""Save a tiny model trained on synthetic answers, for the CI container smoke test."""

import sys

import mlflow.sklearn

from ml.model import build_model
from ml.schema import FEATURES, LABEL
from tests.synthetic import synthetic_frame

frame = synthetic_frame()
model = build_model("logistic_regression").fit(frame.loc[:, list(FEATURES)], frame[LABEL])
mlflow.sklearn.save_model(model, sys.argv[1])
print(f"Saved smoke-test model to {sys.argv[1]}")
