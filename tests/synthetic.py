"""Synthetic survey-shaped rows for tests and the CI smoke-test model (no test-only imports)."""

import numpy as np
import pandas as pd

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
