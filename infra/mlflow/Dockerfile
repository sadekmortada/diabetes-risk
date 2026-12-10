# MLflow tracking server + model registry with basic-auth login.
FROM python:3.12-slim
RUN pip install --no-cache-dir "mlflow==2.22.5" "SQLAlchemy==2.0.41" "Flask-WTF<2"
COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
EXPOSE 5000
ENTRYPOINT ["/entrypoint.sh"]
