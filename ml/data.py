"""Read a dataset version pulled by DVC, record its DVC identity and validate its splits."""

import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import yaml

from ml.schema import COLUMNS, FEATURES, LABEL, ROW_ID, limits

VERSIONS = ("v1", "v2", "v3")
SPLITS = ("train", "evaluation")


class DataError(ValueError):
    """An input failed acquisition or validation."""


def fetch_and_track(version, data_root, manifest_root):
    """Copy both files of one version from DATA_DIR (what `dvc pull` produced) and hash them with DVC."""
    source = Path(os.getenv("DATA_DIR", "data")) / version
    data_root.mkdir(parents=True, exist_ok=True)
    manifest_root.mkdir(parents=True, exist_ok=True)
    paths = {split: data_root / f"{split}.csv" for split in SPLITS}
    # Use a small isolated DVC workspace so the Git tree stays clean.
    with TemporaryDirectory(prefix="diabetes-dvc-") as tmp:
        workspace = Path(tmp)
        for path in paths.values():
            try:
                shutil.copyfile(source / path.name, workspace / path.name)
            except OSError:
                raise DataError(f"Could not read {version}/{path.name}; run `dvc pull` first") from None

        dvc = [sys.executable, "-m", "dvc"]
        env = {**os.environ, "DVC_NO_ANALYTICS": "true", "DVC_SITE_CACHE_DIR": str(workspace / "site-cache")}
        try:
            subprocess.run([*dvc, "init", "--no-scm", "-q"], cwd=workspace, env=env, check=True)
            subprocess.run([*dvc, "add", "-q", *(path.name for path in paths.values())],
                           cwd=workspace, env=env, check=True)
        except subprocess.CalledProcessError:
            raise DataError("DVC could not track the dataset CSVs") from None
        fingerprints = {}
        for split, path in paths.items():
            manifest = workspace / f"{path.name}.dvc"
            fingerprints[split] = yaml.safe_load(manifest.read_text())["outs"][0]["md5"]
            shutil.copyfile(manifest, manifest_root / manifest.name)
            shutil.copyfile(workspace / path.name, path)
    return paths, fingerprints


def _validate_values(frame, name):
    if frame.empty or frame.isna().any().any():
        raise DataError(f"{name}: empty dataset or missing value")
    for col in (ROW_ID, *FEATURES, LABEL):
        values = pd.to_numeric(frame[col], errors="coerce")
        if not np.isfinite(values).all() or (values % 1 != 0).any():
            raise DataError(f"{name}: non-integer value in {col}")
        frame[col] = values.astype("int64")
    for col in FEATURES:
        low, high = limits(col)
        if ((frame[col] < low) | (frame[col] > high)).any():
            raise DataError(f"{name}: value out of range in {col}")
    if (frame[ROW_ID] < 1).any():
        raise DataError(f"{name}: invalid {ROW_ID}")


def read_split(path):
    """Require the published header and normalize types before scikit-learn sees the data."""
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            rows = csv.reader(handle, strict=True)
            if tuple(next(rows, [])) != COLUMNS:
                raise DataError(f"{path.name}: wrong CSV schema")
            if any(len(row) != len(COLUMNS) for row in rows):
                raise DataError(f"{path.name}: inconsistent number of CSV fields")
        frame = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    except (OSError, UnicodeError, csv.Error, pd.errors.ParserError):
        raise DataError(f"{path.name}: unreadable CSV") from None

    _validate_values(frame, path.name)
    if set(frame[LABEL]) != {0, 1}:
        raise DataError(f"{path.name}: {LABEL} must contain both classes, 0 and 1")
    if not frame[ROW_ID].is_monotonic_increasing or not frame[ROW_ID].is_unique:
        raise DataError(f"{path.name}: {ROW_ID} must be unique and increasing")
    return frame


def validate_splits(paths):
    train = read_split(paths["train"])
    evaluation = read_split(paths["evaluation"])
    if train[ROW_ID].max() >= evaluation[ROW_ID].min():
        raise DataError("Training rows must come before the evaluation rows (no overlap)")
    return train, evaluation
