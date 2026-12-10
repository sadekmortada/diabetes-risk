#!/bin/sh
# Writes the auth config from environment variables, then starts MLflow.
# Run history, registry and users live in /data (a Docker volume on the EC2 disk).
set -eu
: "${MLFLOW_ADMIN_USERNAME:?set MLFLOW_ADMIN_USERNAME in .env}"
: "${MLFLOW_ADMIN_PASSWORD:?set MLFLOW_ADMIN_PASSWORD in .env}"
mkdir -p /data/artifacts
# Secret for the login pages' CSRF protection: generated once, kept on the data volume.
if [ ! -s /data/flask_secret ]; then
  python -c "import secrets; print(secrets.token_hex(32))" > /data/flask_secret
  chmod 600 /data/flask_secret
fi
MLFLOW_FLASK_SERVER_SECRET_KEY="$(cat /data/flask_secret)"
export MLFLOW_FLASK_SERVER_SECRET_KEY
cat > /data/basic_auth.ini <<INI
[mlflow]
default_permission = READ
database_uri = sqlite:////data/basic_auth.db
admin_username = ${MLFLOW_ADMIN_USERNAME}
admin_password = ${MLFLOW_ADMIN_PASSWORD}
authorization_function = mlflow.server.auth:authenticate_request_basic_auth
INI
export MLFLOW_AUTH_CONFIG_PATH=/data/basic_auth.ini
exec mlflow server \
  --host 0.0.0.0 --port 5000 \
  --backend-store-uri sqlite:////data/mlflow.db \
  --artifacts-destination /data/artifacts \
  --serve-artifacts \
  --app-name basic-auth \
  --workers 2 \
  --gunicorn-opts "--timeout 180"
