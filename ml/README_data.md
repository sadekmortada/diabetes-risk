# Data

## Source and terms

| Item | Value |
| --- | --- |
| Dataset | [CDC Diabetes Health Indicators](https://archive.ics.uci.edu/dataset/891/cdc+diabetes+health+indicators), UCI Machine Learning Repository, id 891 (DOI 10.24432/C53919) |
| Origin | CDC Behavioral Risk Factor Surveillance System (BRFSS) health survey |
| File | https://archive.ics.uci.edu/static/public/891/data.csv |
| Snapshot | Downloaded 2026-12-09: 253,680 rows, 21 features + `ID` + label, no missing values |
| License | Creative Commons Attribution 4.0 (CC BY 4.0), UCI's standard license; credit to the UCI repository and the CDC |
| Label | `Diabetes_binary`: 0 = no diabetes, 1 = prediabetes or diabetes (13.9% positive) |

The 21 features: 14 yes/no answers (HighBP, HighChol, CholCheck, Smoker, Stroke,
HeartDiseaseorAttack, PhysActivity, Fruits, Veggies, HvyAlcoholConsump, AnyHealthcare,
NoDocbcCost, DiffWalk, Sex) and 7 scales: BMI, GenHlth 1–5, MentHlth 0–30, PhysHlth 0–30,
Age 1–13, Education 1–6, Income 1–8. `ml/schema.py` is the data contract with these ranges.

## Versions

The survey has no time order, so data arriving in batches is simulated reproducibly by
`python -m ml.make_datasets`:

1. Shuffle the snapshot with seed 42 and number the rows `source_row` 1…253,680 in that order
   (the UCI `ID` column is dropped).
2. **Evaluation set** = the last 30,000 rows (`source_row` 223,681–253,680). The identical file is
   in v1 and v2, so champion and candidate are always scored on the same observations.
3. **v1** `train.csv` = rows 1–20,000: the first usable batch, for the baseline.
4. **v2** `train.csv` = rows 1–100,000: v1 plus 80,000 newly labelled observations. This is the
   documented change that triggers retraining.

| Version | train.csv | evaluation.csv | Positive rate (train / eval) |
| --- | --- | --- | --- |
| v1 | 20,000 rows, md5 `21929cc9e8cbbf1b4921b6850070c743` | 30,000 rows, md5 `00ebfd4dcf4d5fd9a945aa439f1bffb2` | 0.138 / 0.139 |
| v2 | 100,000 rows, md5 `658c87fadd104eff9f3ed956a443df83` | same file, md5 `00ebfd4dcf4d5fd9a945aa439f1bffb2` | 0.138 / 0.139 |

## Split design

- Evaluation rows always have higher `source_row` numbers than any training row; the pipeline
  rejects a delivery where they overlap, and refuses to score a champion whose training rows
  reach into the evaluation block.
- Neither model sees evaluation rows during fitting or tuning. The gate values were chosen by
  `python -m ml.dry_run`, which only uses training rows.
- Preprocessing (scaling) is part of the model pipeline and is fitted on training rows only.
- The CT pipeline validates every delivery before training: exact header, integer values, ranges
  from the contract, both label classes, unique increasing `source_row`.

## DVC identity

Remote: `azure://dvc/diabetes-risk` (storage account `wut2026`, container `dvc`). The SAS token
is stored only in `.dvc/config.local` (git-ignored) and the `AZURE_SAS_TOKEN` GitHub secret.

| Version | Pointer | DVC hash | Git commit | Git tag |
| --- | --- | --- | --- | --- |
| v1 | `data/v1.dvc` | `ecb9c98de4625a67c50dd3bd4ab8acdf.dir` | `3704cbd` | `data-v1` |
| v2 | `data/v2.dvc` | `f0be5824f0b2d703dff36366f87db1b3.dir` | `3704cbd` | `data-v2` |

Both versions were published in the same commit; each tag marks the commit whose pointer
identifies that version. Every CT run also logs the per-file DVC md5 of the files it used
(`dvc_train_md5`, `dvc_evaluation_md5`) to MLflow and uploads the `.dvc` manifests as artifacts.

Reproduce:

```bash
dvc remote modify --local azure sas_token "<token>"
dvc pull data/v2.dvc          # or check out tag data-v1 and pull data/v1.dvc
python -m ml.make_datasets    # rebuilds byte-identical files from the UCI snapshot
```
