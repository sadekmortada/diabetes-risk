# Diabetes Risk Checker

A web app that estimates the probability of diabetes or prediabetes from 21 health-survey answers.
It is served by the approved MLflow model selected by the `champion` alias, and delivered with
GitHub Actions: CI on every pull request, continuous deployment to production, and continuous
training (CT) when a new dataset version arrives.

| | URL |
| --- | --- |
| Web app (production) | https://team.16-192-222-140.sslip.io |
| Loaded model | https://team.16-192-222-140.sslip.io/model-info |
| MLflow tracking + registry (login) | https://16-192-222-140.sslip.io |

Course demo, not medical advice.

## How it fits together

```
feature/* ─PR─► dev ─PR─► staging ─PR─► main ──► deploy.yml ──► EC2: diabetes-app-team container ◄── HTTPS (Caddy)
                                                                  │ loads the champion at startup
ct.yml (manual: v1/v2/v3 or rollback) ──► MLflow registry (EC2) ──┘
      │ dvc pull ◄── Azure Blob (DVC remote)
```

- **Code path:** pull requests are tested; a merge to `main` builds an image tagged with the commit
  SHA, deploys it to the EC2 host and checks a live prediction.
- **Model path:** the CT workflow validates a dataset version, scores the champion, retrains,
  promotes only through the quality gates, restarts the service and checks the live model version.
- The image contains code only. The app resolves `champion` to a concrete version when it starts
  and reports ready only after that version is loaded.

## Repository layout

| Path | Contents |
| --- | --- |
| `app/` | FastAPI service: form, `/predict`, `/model-info`, `/ready`, `/health`, `/metrics` |
| `ml/` | Data contract, dataset builder, validation, models, quality gates, registry, CT pipeline |
| `data/*.dvc` | DVC pointers to dataset versions v1 and v2 (the CSVs live on Azure Blob) |
| `tests/` | pytest suite (fixtures and a throwaway SQLite registry; no credentials needed) |
| `scripts/` | Smoke test, champion lookup, CI test model |
| `infra/mlflow/` | Self-hosted MLflow server + Caddy HTTPS (EC2) |
| `infra/app/` | Production compose file and `deploy.sh` (EC2) |
| `.github/workflows/` | `pr.yml`, `staging.yml`, `deploy.yml`, `ct.yml`, shared `checks.yml` |

## Branch flow

1. Create a short-lived `feature/<name>` branch from `dev`.
2. Open a pull request into `dev`; the checks must pass before merging.
3. Promote integrated work with a PR `dev` → `staging`, then `staging` → `main`.
4. Never push directly to `dev`, `staging` or `main`.

## Workflow triggers

| Workflow | Trigger | What it does |
| --- | --- | --- |
| `pr.yml` (PR checks) | Pull request into `dev`, `staging` or `main` | Runs `checks.yml`: pytest + ruff; Docker build; container started with a test model; smoke test |
| `staging.yml` (Staging validation) | Push to `staging` (merged PR) | Runs `checks.yml` on the release candidate |
| `deploy.yml` (Deploy production) | Push to `main` (merged PR), or manual | Checks; builds and pushes `ghcr.io/sadekmortada/diabetes-risk:sha-<commit>`; deploys it on EC2 over SSH; waits for readiness; live prediction must report the champion version |
| `ct.yml` (Continuous training) | Manual (`workflow_dispatch`): `operation` = pipeline / rollback, `dataset_version`, `rollback_version` | `dvc pull`; validate; evaluate champion; retrain if the rule triggers; promote through the gates; restart the service; verify the live version |

Required checks on `dev`, `staging` and `main`: `checks / tests-and-lint` and `checks / docker-smoke-test`.

## Run locally

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
ruff check . && pytest -q

# App against the team registry (copy .env.example to .env and fill in the MLflow login)
set -a; . ./.env; set +a
uvicorn app.main:app --reload
```

Try the API with the sample inputs:

```bash
curl -s -X POST https://team.16-192-222-140.sslip.io/predict \
  -H 'Content-Type: application/json' -d @samples/high_risk.json
curl -s -X POST https://team.16-192-222-140.sslip.io/predict \
  -H 'Content-Type: application/json' -d @samples/low_risk.json
```

The response has `probability`, `risk_band` (low < 0.2 ≤ medium < 0.5 ≤ high), `model_name` and
`model_version`. Out-of-range or missing answers return 422.

## More documentation

- [DEPLOYMENT.md](DEPLOYMENT.md): twelve-factor, environments, secrets, how to reproduce or roll back a deployment.
- [ml/README_data.md](ml/README_data.md): dataset source, versions, split design, DVC hashes.
- [ml/README_experiments.md](ml/README_experiments.md): metric, quality gates, evidence for the champion.
