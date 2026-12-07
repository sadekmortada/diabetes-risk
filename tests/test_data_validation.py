"""The data contract stops bad deliveries before any training."""

import pytest

from ml.data import DataError, read_split, validate_splits
from ml.schema import LABEL, ROW_ID
from tests.synthetic import synthetic_frame


def write(frame, path):
    frame.to_csv(path, index=False)
    return path


def test_valid_splits_pass(tmp_path):
    train = write(synthetic_frame(200, seed=1), tmp_path / "train.csv")
    evaluation = write(synthetic_frame(100, seed=2, start_row=1000), tmp_path / "evaluation.csv")
    loaded_train, loaded_eval = validate_splits({"train": train, "evaluation": evaluation})
    assert len(loaded_train) == 200 and len(loaded_eval) == 100


@pytest.mark.parametrize("corrupt, message", [
    (lambda f: f.drop(columns=["BMI"]), "schema"),
    (lambda f: f.assign(BMI=f["BMI"].where(f.index != 3, -1)), "out of range"),
    (lambda f: f.assign(Age=f["Age"].where(f.index != 5, 14)), "out of range"),
    (lambda f: f.assign(HighBP=f["HighBP"].astype(float).where(f.index != 0, None)), "missing"),
    (lambda f: f.assign(**{LABEL: 0}), "both classes"),
    (lambda f: f.assign(**{ROW_ID: f[ROW_ID][::-1].to_numpy()}), "increasing"),
    (lambda f: f.head(0), "empty"),
])
def test_bad_delivery_is_rejected(tmp_path, corrupt, message):
    path = write(corrupt(synthetic_frame(50)), tmp_path / "train.csv")
    with pytest.raises(DataError, match=message):
        read_split(path)


def test_overlapping_train_and_evaluation_is_rejected(tmp_path):
    train = write(synthetic_frame(200, seed=1), tmp_path / "train.csv")
    evaluation = write(synthetic_frame(100, seed=2, start_row=150), tmp_path / "evaluation.csv")
    with pytest.raises(DataError, match="overlap"):
        validate_splits({"train": train, "evaluation": evaluation})
