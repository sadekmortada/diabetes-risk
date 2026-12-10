"""Quality gates, fixed before evaluation (evidence: `python -m ml.dry_run`, ml/README_experiments.md).

The primary metric is ROC-AUC on the held-out evaluation rows; higher is better.
The dry run on training data only put the v1 baseline at 0.826 and the v2 candidate
at 0.832 (+0.006), so the floor rejects broken models and the margin is half the
expected gain.
"""

MIN_ROC_AUC = 0.80
MAX_ROC_AUC_DROP = 0.02
MIN_ROC_AUC_IMPROVEMENT = 0.003
DRIFT_THRESHOLD = 0.20


def needs_retraining(champion_auc, baseline_auc, champion_release, release):
    """Retrain on a newer validated dataset version, low current quality or degradation."""
    return (
        release > champion_release
        or champion_auc < MIN_ROC_AUC
        or baseline_auc - champion_auc >= MAX_ROC_AUC_DROP
    )


def passes_promotion(candidate_auc, champion_auc=None):
    """Require an absolute floor and, after bootstrap, an improvement on the same data."""
    return candidate_auc >= MIN_ROC_AUC and (
        champion_auc is None or candidate_auc - champion_auc >= MIN_ROC_AUC_IMPROVEMENT
    )
