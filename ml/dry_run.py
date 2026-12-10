"""Pick the quality gates before any real evaluation, using training data only
(evaluation.csv is never read here).

It replays the v1 -> v2 decision on a validation slice drawn from the rows v2 adds:
the v1 baseline never saw them and the v2 candidate is trained without them.

    python -m ml.dry_run          # prints and writes results/dry_run.json
"""

import json
from pathlib import Path

from ml.data import read_split
from ml.model import MODEL_BY_RELEASE, evaluate, train_model
from ml.schema import ROW_ID

SEED = 42
VALIDATION_FRACTION = 0.2


def main():
    v1 = read_split(Path("data/v1/train.csv"))
    v2 = read_split(Path("data/v2/train.csv"))
    new_rows = v2[v2[ROW_ID] > v1[ROW_ID].max()]
    validation = new_rows.sample(frac=VALIDATION_FRACTION, random_state=SEED)
    candidate_train = v2.drop(validation.index)

    baseline_kind, candidate_kind = MODEL_BY_RELEASE["v1"], MODEL_BY_RELEASE["v2"]
    baseline = evaluate(train_model(v1, baseline_kind), validation)["roc_auc"]
    candidate = evaluate(train_model(candidate_train, candidate_kind), validation)["roc_auc"]
    same_kind_more_data = evaluate(train_model(candidate_train, baseline_kind), validation)["roc_auc"]
    report = {
        "validation_rows": len(validation),
        "validation_positive_rate": round(float(validation["Diabetes_binary"].mean()), 4),
        f"v1_{baseline_kind}_roc_auc": round(baseline, 4),
        f"v2_{candidate_kind}_roc_auc": round(candidate, 4),
        f"v2_{baseline_kind}_roc_auc": round(same_kind_more_data, 4),
        "expected_improvement": round(candidate - baseline, 4),
    }
    Path("results").mkdir(exist_ok=True)
    Path("results/dry_run.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
