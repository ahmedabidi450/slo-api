"""Route tests: real HTTP requests sent to the app in memory."""

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

RISK = {
    "name": "bad deploy",
    "ttd_minutes": 5,
    "ttr_minutes": 30,
    "frequency_per_year": 12,
    "users_affected_percent": 50,
}


def test_error_budget_ok():
    response = client.post("/error-budget", json={"slo_percent": 99.9, "period_days": 365})
    assert response.status_code == 200
    assert response.json()["error_budget_minutes"] == pytest.approx(525.6)


@pytest.mark.parametrize(
    "body",
    [
        {"slo_percent": 101, "period_days": 30},  # SLO above 100 %
        {"slo_percent": 99.9, "period_days": -1},  # negative period
        {"slo_percent": "ninety-nine", "period_days": 30},  # text instead of a number
        {"slo_percent": 99.9},  # missing field
    ],
)
def test_error_budget_invalid_input_is_422(body):
    assert client.post("/error-budget", json=body).status_code == 422


def test_risks_within_budget():
    response = client.post("/risks/assess", json={"slo_percent": 99.9, "risks": [RISK]})
    data = response.json()
    assert response.status_code == 200
    assert data["bad_minutes_per_year"] == pytest.approx(210)
    assert data["yearly_budget_minutes"] == pytest.approx(525.6)
    assert data["within_budget"] is True


def test_risks_over_budget():
    response = client.post("/risks/assess", json={"slo_percent": 99.99, "risks": [RISK]})
    assert response.json()["within_budget"] is False  # 210 > 52.56


def test_risks_empty_list_is_422():
    assert client.post("/risks/assess", json={"slo_percent": 99.9, "risks": []}).status_code == 422


def test_healthz_and_readyz():
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ok"}


def test_debug_fail_disabled_by_default(monkeypatch):
    monkeypatch.delenv("ENABLE_DEBUG_FAIL", raising=False)
    assert client.get("/debug/fail").status_code == 404


def test_debug_fail_enabled_returns_500(monkeypatch):
    monkeypatch.setenv("ENABLE_DEBUG_FAIL", "true")
    safe_client = TestClient(app, raise_server_exceptions=False)
    assert safe_client.get("/debug/fail").status_code == 500


@pytest.mark.parametrize("path", ["/healthz", "/openapi.json", "/no-such-page", "/debug/fail"])
def test_security_headers_on_every_response(path, monkeypatch):
    monkeypatch.setenv("ENABLE_DEBUG_FAIL", "true")
    response = TestClient(app, raise_server_exceptions=False).get(path)
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"
