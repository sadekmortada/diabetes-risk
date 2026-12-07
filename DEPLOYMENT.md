# Deployment

## Environments

| Environment | Where | Deployed by |
| --- | --- | --- |
| CI | GitHub-hosted runner, container started from the PR's image with a test model | `pr.yml` on every PR |
| Staging | GitHub-hosted runner, release candidate container + smoke test | `staging.yml` on push to `staging` |
| Production | EC2 host `16.192.222.140` (eu-north-1): `diabetes-app` container behind Caddy, https://app.16-192-222-140.sslip.io | `deploy.yml` on push to `main`; `ct.yml` restarts it after a model change |
| Model registry | Same EC2 host: MLflow 2.22.5 + basic auth, https://16-192-222-140.sslip.io | `infra/mlflow` (`docker compose up -d --build`) |

DagsHub closed new registrations, so the MLflow tracking server and model registry are self-hosted
on EC2. GitHub Actions and the deployed app both reach it over HTTPS with the same login.

## Which branch triggers which job

| Event | Jobs |
| --- | --- |
| PR into `dev`, `staging`, `main` | `checks / tests-and-lint`, `checks / docker-smoke-test` (required) |
| Push to `staging` | Same checks on the merged release candidate |
| Push to `main` | Checks → `deploy`: build + push `ghcr.io/mhmdk0/diabetes-risk:sha-<commit>` → SSH deploy → wait for readiness → live prediction with the champion version |
| Manual `ct.yml` | Dataset pipeline or rollback → restart service if the champion moved → live version check |

Every production image is identified by the commit it was built from: the tag `sha-<commit>`, the
`APP_GIT_SHA` variable, and the `app_git_sha` field of `/health` and `/model-info`.

## Configuration and secrets

Configuration lives in environment variables, never in the code or the image.

| Name | Kind | Used by |
| --- | --- | --- |
| `MLFLOW_TRACKING_URI` | GitHub variable; `.env` on EC2 (`http://mlflow:5000`, private Docker network) | CT pipeline, deploy check, app |
| `MLFLOW_TRACKING_USERNAME` | GitHub variable; `.env` on EC2 | same |
| `MLFLOW_TRACKING_PASSWORD` | GitHub secret; `.env` on EC2 (mode 600) | same |
| `AZURE_SAS_TOKEN` | GitHub secret; locally `.dvc/config.local` | `dvc pull` / `dvc push` |
| `EC2_SSH_KEY`, `EC2_KNOWN_HOSTS` | GitHub secrets (dedicated deploy key) | `deploy.yml`, `ct.yml` |
| `EC2_HOST`, `PRODUCTION_URL` | GitHub variables | `deploy.yml`, `ct.yml` |
| `MODEL_NAME`, `LOG_LEVEL`, `PORT` | Defaults in code, overridable | app |
| `MODEL_PATH` | CI only: a local test model instead of the registry | smoke test |

The app fails to become ready (HTTP 503 on `/ready`) if the registry or an approved champion is
missing. Git contains only `.env.example` files.

## Twelve-factor app

| Factor | How this project applies it |
| --- | --- |
| I. Codebase | One Git repository; the same code runs in CI, staging and production |
| II. Dependencies | Pinned `requirements*.txt`; the image installs only `requirements.txt` |
| III. Config | Environment variables (table above); secrets in GitHub secrets and a server-side `.env` |
| IV. Backing services | MLflow registry and Azure Blob are attached resources reached by URL + credentials; swapping them changes config only |
| V. Build, release, run | Build: image per commit SHA. Release: image + environment on EC2. Run: `docker compose up -d app` |
| VI. Processes | Stateless app; the model is re-fetched from the registry at every start |
| VII. Port binding | Uvicorn binds `$PORT` (default 8000); Caddy publishes it over HTTPS |
| VIII. Concurrency | Scale out by running more containers; limited relevance with one small service |
| IX. Disposability | Fast start; `/ready` only after the model loaded; clean stop on SIGTERM (`exec uvicorn`) |
| X. Dev/prod parity | The same image runs in CI, staging and production; only the environment differs |
| XI. Logs | JSON lines to stdout (request ID, model version); Docker keeps and rotates them |
| XII. Admin processes | Training, promotion and rollback run as one-off workflow jobs (`ct.yml`), not inside the app |

## Reproduce a deployment

Redeploy any commit on `main` by re-running **Actions → Deploy production → Run workflow**, or by hand:

```bash
ssh ubuntu@16.192.222.140
~/diabetes-app/deploy.sh ghcr.io/mhmdk0/diabetes-risk:sha-<commit>   # needs `docker login ghcr.io` first
curl -s https://app.16-192-222-140.sslip.io/model-info
```

## Change or roll back the model

- **New data:** Actions → **Continuous training** → `operation=pipeline`, `dataset_version=v2`.
- **Rollback:** Actions → **Continuous training** → `operation=rollback`, `rollback_version=<N>`.
  The pipeline refuses versions that do not exist or were never approved, without moving the alias.
- By hand: `python -m ml.pipeline --rollback <N>` with the MLflow variables set, then
  `ssh ubuntu@16.192.222.140 ~/diabetes-app/deploy.sh --reload`.

**If the app does not become ready after a model change:** the container keeps restarting the
model load every 10 s and `/ready` stays 503, so the CT run's live check fails and the run is red.
Roll back to the previous approved version with the rollback operation (the alias moves back, the
service restarts and loads it). The logs show why: `ssh ubuntu@16.192.222.140 'docker logs diabetes-app --tail 50'`.

## Server setup (once)

```bash
# MLflow + Caddy
docker network create web
cd ~/mlflow && cp .env.example .env   # MLFLOW_DOMAIN, APP_DOMAIN, admin user + password
docker compose up -d --build

# App
mkdir ~/diabetes-app && cp infra/app/* ~/diabetes-app/ && cp infra/app/.env.example ~/diabetes-app/.env
```

Security group: 22 (SSH), 443 (HTTPS). Port 80 belongs to another app on the host; Caddy obtains
certificates with the TLS-ALPN challenge on port 443.
