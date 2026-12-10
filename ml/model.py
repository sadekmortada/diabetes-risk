"""Classifiers, performance metrics and basic feature monitoring."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.schema import CATEGORICAL, FEATURES, LABEL

# The first release trains the baseline; later releases train the stronger candidate.
MODEL_BY_RELEASE = {"v1": "logistic_regression", "v2": "hist_gradient_boosting", "v3": "hist_gradient_boosting"}
HYPERPARAMETERS = {
    "logistic_regression": {"C": 1.0, "max_iter": 1000},
    "hist_gradient_boosting": {"max_iter": 300, "learning_rate": 0.05, "max_leaf_nodes": 31,
                               "random_state": 42},
}


def features(frame):
    return frame.loc[:, list(FEATURES)]


def labels(frame):
    return frame[LABEL].astype("int64")


def build_model(kind):
    params = HYPERPARAMETERS[kind]
    if kind == "logistic_regression":
        return make_pipeline(StandardScaler(), LogisticRegression(**params))
    return HistGradientBoostingClassifier(**params)


def train_model(train, kind):
    return build_model(kind).fit(features(train), labels(train))


def evaluate(model, frame):
    expected = labels(frame)
    scores = model.predict_proba(features(frame))[:, 1]
    return {
        "roc_auc": float(roc_auc_score(expected, scores)),
        "average_precision": float(average_precision_score(expected, scores)),
        "positive_rate": float(expected.mean()),
    }


def _distribution(values, cuts):
    if cuts is not None:
        values = pd.Series(np.searchsorted(cuts, values.to_numpy(), side="right"))
    return {str(key): float(value) for key, value in values.value_counts(normalize=True).items()}


def reference_profile(train):
    profile = {}
    for column in FEATURES:
        # Fixed reference deciles become the bins for later monitoring windows.
        cuts = (
            None if column in CATEGORICAL
            else np.unique(train[column].quantile(np.arange(1, 10) / 10)).tolist()
        )
        profile[column] = {"cuts": cuts, "proportions": _distribution(train[column], cuts)}
    return profile


def compare_distributions(profile, evaluation, threshold):
    drift = {}
    for column, reference in profile.items():
        expected = reference["proportions"]
        observed = _distribution(evaluation[column], reference["cuts"])
        distance = sum(abs(expected.get(key, 0) - observed.get(key, 0))
                       for key in expected.keys() | observed.keys()) / 2
        drift[column] = {"total_variation": distance, "flagged": distance >= threshold}
    return drift
