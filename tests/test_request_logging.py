import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.app import app
from src.common.loggers.middleware_logger import log_requests_middleware


def test_app_logs_every_request_with_its_duration(caplog):
    with caplog.at_level(logging.INFO):
        response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert float(response.headers["X-Process-Time-Ms"]) >= 0
    assert "Inizio richiesta: GET /health" in caplog.text
    assert "Fine richiesta: GET /health" in caplog.text and "Status: 200" in caplog.text


def test_unhandled_error_is_logged_and_becomes_a_500(caplog):
    broken = FastAPI()
    broken.middleware("http")(log_requests_middleware)

    @broken.get("/boom")
    async def boom():
        raise RuntimeError("rotto")

    with caplog.at_level(logging.ERROR):
        response = TestClient(broken, raise_server_exceptions=False).get("/boom")

    assert response.status_code == 500
    assert "Errore richiesta: GET /boom" in caplog.text and "rotto" in caplog.text
