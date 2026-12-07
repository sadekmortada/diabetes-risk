"""Quality gates: promotion needs the floor and a minimum improvement; retraining rule."""

import pytest

from ml import policy


@pytest.mark.parametrize("candidate, champion, expected", [
    (0.80, None, True),                                              # bootstrap above the floor
    (policy.MIN_ROC_AUC, None, True),                                # exactly at the floor
    (policy.MIN_ROC_AUC - 0.001, None, False),                       # bootstrap below the floor
    (0.83, 0.82, True),                                              # beats champion by 0.01
    (0.82 + policy.MIN_ROC_AUC_IMPROVEMENT, 0.82, True),             # exactly the margin
    (0.822, 0.82, False),                                            # better, but not enough
    (0.81, 0.82, False),                                             # worse than the champion
    (0.74, 0.60, False),                                             # big gain, still below floor
])
def test_passes_promotion(candidate, champion, expected):
    assert policy.passes_promotion(candidate, champion) is expected


@pytest.mark.parametrize("champion_auc, baseline, champion_release, release, expected", [
    (0.82, 0.82, "v1", "v2", True),                # new dataset version
    (0.82, 0.82, "v2", "v2", False),               # same version, no degradation
    (0.79, 0.82, "v2", "v2", True),                # dropped by 0.03
    (0.81, 0.82, "v2", "v2", False),               # dropped by 0.01 only
    (0.70, 0.71, "v2", "v2", True),                # below the floor
    (0.82, 0.82, "v2", "v1", False),               # older version never triggers
])
def test_needs_retraining(champion_auc, baseline, champion_release, release, expected):
    assert policy.needs_retraining(champion_auc, baseline, champion_release, release) is expected
