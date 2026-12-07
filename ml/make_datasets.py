"""Build the reproducible dataset versions from the UCI CDC Diabetes Health Indicators CSV.

The survey has no time order, so new data arriving in batches is simulated with a seeded
shuffle: rows are numbered in shuffled order, the last 30,000 form a fixed evaluation set,
and each version's training set is a growing prefix of the remaining rows.

    python -m ml.make_datasets            # writes data/v1 and data/v2
"""

import argparse
import hashlib
import urllib.request
from pathlib import Path

import pandas as pd

from ml.schema import COLUMNS, FEATURES, LABEL, ROW_ID

SOURCE_URL = "https://archive.ics.uci.edu/static/public/891/data.csv"
SEED = 42
EVALUATION_ROWS = 30_000
TRAIN_ROWS = {"v1": 20_000, "v2": 100_000}


def download(raw_path):
    if not raw_path.exists():
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(SOURCE_URL, raw_path)
    return pd.read_csv(raw_path)


def build(raw, out_dir):
    frame = raw.loc[:, [*FEATURES, LABEL]].sample(frac=1, random_state=SEED).reset_index(drop=True)
    frame.insert(0, ROW_ID, range(1, len(frame) + 1))
    evaluation = frame.tail(EVALUATION_ROWS)
    for version, rows in TRAIN_ROWS.items():
        target = out_dir / version
        target.mkdir(parents=True, exist_ok=True)
        frame.head(rows).loc[:, list(COLUMNS)].to_csv(target / "train.csv", index=False)
        evaluation.loc[:, list(COLUMNS)].to_csv(target / "evaluation.csv", index=False)


def summary(out_dir):
    for version in TRAIN_ROWS:
        for split in ("train", "evaluation"):
            path = out_dir / version / f"{split}.csv"
            data = pd.read_csv(path)
            digest = hashlib.md5(path.read_bytes()).hexdigest()
            print(f"{version}/{split}.csv  rows={len(data):>6}  positive={data[LABEL].mean():.3f}"
                  f"  source_row={data[ROW_ID].min()}-{data[ROW_ID].max()}  md5={digest}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", default="data/raw/diabetes.csv")
    parser.add_argument("--out", default="data")
    args = parser.parse_args()
    out_dir = Path(args.out)
    build(download(Path(args.raw)), out_dir)
    summary(out_dir)


if __name__ == "__main__":
    main()
