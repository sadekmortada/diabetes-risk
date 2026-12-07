# Self-hosted MLflow server (EC2)

DagsHub closed new registrations, so the team runs its own MLflow tracking server and
model registry on an AWS EC2 instance.

- `mlflow`: MLflow 2.22.5 with basic-auth login; SQLite + artifacts on a Docker volume.
- `caddy`: HTTPS (automatic Let's Encrypt certificate) in front of MLflow.

Clients set `MLFLOW_TRACKING_URI=https://<domain>`, `MLFLOW_TRACKING_USERNAME` and
`MLFLOW_TRACKING_PASSWORD`.
