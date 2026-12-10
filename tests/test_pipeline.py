"""End to end on a throwaway registry: bootstrap, rejected candidate, guarded rollback."""

import argparse
import json

from mlflow import MlflowClient

from ml import pipeline, policy
from tests.synthetic import synthetic_frame


def write_release(root, version, train_rows, seed):
    target = root / version
    target.mkdir(parents=True)
    synthetic_frame(train_rows, seed=seed).to_csv(target / "train.csv", index=False)
    synthetic_frame(300, seed=99, start_row=5000).to_csv(target / "evaluation.csv", index=False)


def run(**kwargs):
    args = argparse.Namespace(dataset_version=kwargs.get("dataset_version"), rollback=kwargs.get("rollback"))
    code = pipeline.execute(args)
    return code, json.loads(open("results/decision.json").read())


def test_bootstrap_reject_and_rollback(local_registry, tmp_path, monkeypatch):
    write_release(tmp_path / "data", "v1", 400, seed=1)
    write_release(tmp_path / "data", "v2", 1200, seed=2)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(policy, "MIN_ROC_AUC", 0.6)

    code, decision = run(dataset_version="v1")
    assert code == 0 and decision["decision"] == "bootstrapped" and decision["champion_after"] == "1"

    # A candidate that cannot meet the margin is rejected and the champion is retained.
    monkeypatch.setattr(policy, "MIN_ROC_AUC_IMPROVEMENT", 1.0)
    code, decision = run(dataset_version="v2")
    assert code == 0 and decision["decision"] == "retain_rejected"
    assert decision["champion_after"] == "1" and "reason" in decision

    # Rollback to a version that does not exist fails without moving the alias.
    code, decision = run(rollback="5")
    assert code == 1 and decision["decision"] == "failed"
    assert str(MlflowClient().get_registered_model("diabetes-risk-test").aliases["champion"]) == "1"

    code, decision = run(rollback="1")
    assert code == 0 and decision["decision"] == "rollback_unchanged"
