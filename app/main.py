"""Diabetes Risk Checker: the web form and JSON API, served by the approved champion model."""

import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.templating import Jinja2Templates
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

from app.logging_setup import configure_logging
from app.model_loader import ModelState, load_until_ready
from app.schemas import PatientAnswers, Prediction, risk_band
from ml.schema import FEATURES

log = configure_logging()
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "path", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request duration", ["path"])
PREDICTIONS = Counter("predictions_total", "Predictions served", ["risk_band", "model_version"])
MODEL_INFO = Gauge("model_info", "Model version currently served (always 1)", ["model_version"])


def create_app(state=None, load_model=True):
    state = state or ModelState()

    @asynccontextmanager
    async def lifespan(app):
        if load_model:
            retry = float(os.getenv("MODEL_LOAD_RETRY_SECONDS", "10"))
            threading.Thread(target=load_until_ready, args=(state, log, retry), daemon=True).start()
        yield

    app = FastAPI(title="Diabetes Risk Checker", lifespan=lifespan)
    app.state.model_state = state

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001 - answer in JSON, never leak a stack trace
            log.error("request_failed", error=type(exc).__name__)
            response = JSONResponse({"error": "Internal server error"}, status_code=500)
        duration = time.perf_counter() - started
        path = request.url.path
        REQUESTS.labels(request.method, path, str(response.status_code)).inc()
        LATENCY.labels(path).observe(duration)
        level = log.error if response.status_code >= 500 else log.info
        level("request", method=request.method, path=path, status=response.status_code,
              duration_ms=round(duration * 1000, 1), model_version=state.info.get("model_version"))
        response.headers["X-Request-ID"] = request_id
        structlog.contextvars.clear_contextvars()
        return response

    @app.get("/", response_class=HTMLResponse)
    def index(request: Request):
        return templates.TemplateResponse(request, "index.html")

    @app.get("/health")
    def health():
        return {"status": "ok", "app_git_sha": os.getenv("APP_GIT_SHA", "unknown")}

    @app.get("/ready")
    def ready():
        if not state.ready:
            return JSONResponse({"status": "loading", "error": state.error}, status_code=503)
        return {"status": "ready", "model_version": state.info["model_version"]}

    @app.get("/model-info")
    def model_info():
        if not state.ready:
            return JSONResponse({"status": "loading", "error": state.error}, status_code=503)
        return {**state.info, "app_git_sha": os.getenv("APP_GIT_SHA", "unknown")}

    @app.post("/predict", response_model=Prediction)
    def predict(answers: PatientAnswers):
        if not state.ready:
            return JSONResponse({"error": "Model is loading, retry shortly"}, status_code=503)
        started = time.perf_counter()
        frame = pd.DataFrame([answers.model_dump()]).loc[:, list(FEATURES)]
        probability = float(state.model.predict_proba(frame)[0, 1])
        band = risk_band(probability)
        version = state.info["model_version"]
        PREDICTIONS.labels(band, version).inc()
        # Log a summary only: never the raw answers.
        log.info("prediction_made", model_version=version, probability=round(probability, 4),
                 risk_band=band, n_features=len(FEATURES),
                 latency_ms=round((time.perf_counter() - started) * 1000, 2))
        return Prediction(probability=probability, risk_band=band,
                          model_name=state.info["model_name"], model_version=version)

    @app.get("/metrics")
    def metrics():
        if state.ready:
            MODEL_INFO.clear()
            MODEL_INFO.labels(state.info["model_version"]).set(1)
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


app = create_app()
