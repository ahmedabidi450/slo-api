"""slo-api: compute SRE error budgets and the yearly cost of risks."""

import os

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.observability import TELEMETRY, setup, tracer

MINUTES_PER_DAY, DAYS_PER_YEAR = 1440, 365

app = FastAPI(title="slo-api", version="1.0.0", telemetry=TELEMETRY)
setup(app)


class ErrorBudgetRequest(BaseModel):
    slo_percent: float = Field(gt=0, le=100, examples=[99.9])
    period_days: float = Field(gt=0, le=3650, examples=[30])


class Risk(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["bad deploy"])
    ttd_minutes: float = Field(ge=0, le=MINUTES_PER_DAY * DAYS_PER_YEAR, examples=[5])
    ttr_minutes: float = Field(ge=0, le=MINUTES_PER_DAY * DAYS_PER_YEAR, examples=[30])
    frequency_per_year: float = Field(ge=0, le=100_000, examples=[12])
    users_affected_percent: float = Field(ge=0, le=100, examples=[50])


class RiskAssessmentRequest(BaseModel):
    slo_percent: float = Field(gt=0, le=100, examples=[99.9])
    risks: list[Risk] = Field(min_length=1, max_length=50)


def error_budget_minutes(slo_percent: float, period_days: float) -> float:  # days x 1440 x (1 - SLO/100)
    return period_days * MINUTES_PER_DAY * (1 - slo_percent / 100)


def bad_minutes_per_year(risk: Risk) -> float:  # course formula: (TTD + TTR) x frequency x % users affected
    return (risk.ttd_minutes + risk.ttr_minutes) * risk.frequency_per_year * risk.users_affected_percent / 100


@app.post("/error-budget")
def error_budget(body: ErrorBudgetRequest) -> dict:
    with tracer.start_as_current_span("compute_error_budget"):
        minutes = error_budget_minutes(body.slo_percent, body.period_days)
    return {"slo_percent": body.slo_percent, "period_days": body.period_days, "error_budget_minutes": round(minutes, 2)}


@app.post("/risks/assess")
def assess_risks(body: RiskAssessmentRequest) -> dict:
    with tracer.start_as_current_span("compute_risk_assessment"):
        budget = error_budget_minutes(body.slo_percent, DAYS_PER_YEAR)
        total = sum(bad_minutes_per_year(r) for r in body.risks)
    return {
        "bad_minutes_per_year": round(total, 2),
        "yearly_budget_minutes": round(budget, 2),
        "within_budget": total <= budget,
    }


@app.get("/healthz")  # liveness: the process answers
@app.get("/readyz")  # readiness: no database or cache to wait for, so alive means ready
def probe() -> dict:
    return {"status": "ok"}


@app.get("/debug/fail", include_in_schema=False)
def debug_fail() -> dict:
    if os.getenv("ENABLE_DEBUG_FAIL", "false").lower() != "true":
        raise HTTPException(status_code=404, detail="Not Found")
    raise RuntimeError("deliberate failure for the observability demo")


@app.middleware("http")  # registered last, so it wraps every response, 404 and 500 included
async def security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)  # the two headers below answer ZAP alerts 10021 and 90004
    response.headers.update({"X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-origin"})
    return response
