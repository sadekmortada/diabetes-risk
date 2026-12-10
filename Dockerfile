# Production image: web app + inference code only. The model is fetched from the
# MLflow registry (champion alias) when the container starts; no data or secrets inside.
FROM python:3.12-slim

# The commit this image was built from, reported by /model-info.
ARG GIT_SHA=unknown
ENV APP_GIT_SHA=${GIT_SHA} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY ml/__init__.py ml/schema.py ml/model.py ml/registry.py ./ml/

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --no-access-log"]
