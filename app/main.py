"""slo-api: compute SRE error budgets and the yearly cost of risks."""

import os

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

MINUTES_PER_DAY = 1440
DAYS_PER_YEAR = 365
MINUTES_PER_YEAR = MINUTES_PER_DAY * DAYS_PER_YEAR

app = FastAPI(title="slo-api", version="1.0.0")


class ErrorBudgetRequest(BaseModel):
    slo_percent: float = Field(gt=0, le=100, examples=[99.9])
    period_days: float = Field(gt=0, le=3650, examples=[30])


class Risk(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["bad deploy"])
    ttd_minutes: float = Field(ge=0, le=MINUTES_PER_YEAR, examples=[5])
    ttr_minutes: float = Field(ge=0, le=MINUTES_PER_YEAR, examples=[30])
    frequency_per_year: float = Field(ge=0, le=100_000, examples=[12])
    users_affected_percent: float = Field(ge=0, le=100, examples=[50])


class RiskAssessmentRequest(BaseModel):
    slo_percent: float = Field(gt=0, le=100, examples=[99.9])
    risks: list[Risk] = Field(min_length=1, max_length=50)


def error_budget_minutes(slo_percent: float, period_days: float) -> float:
    """Allowed downtime in minutes: days x 1440 x (1 - SLO/100)."""
    return period_days * MINUTES_PER_DAY * (1 - slo_percent / 100)


def bad_minutes_per_year(risk: Risk) -> float:
    """Course formula: (TTD + TTR) x frequency x % users affected."""
    minutes_per_incident = risk.ttd_minutes + risk.ttr_minutes
    share = risk.users_affected_percent / 100
    return minutes_per_incident * risk.frequency_per_year * share


@app.post("/error-budget")
def error_budget(body: ErrorBudgetRequest) -> dict:
    minutes = error_budget_minutes(body.slo_percent, body.period_days)
    return {
        "slo_percent": body.slo_percent,
        "period_days": body.period_days,
        "error_budget_minutes": round(minutes, 2),
    }


@app.post("/risks/assess")
def assess_risks(body: RiskAssessmentRequest) -> dict:
    budget = error_budget_minutes(body.slo_percent, DAYS_PER_YEAR)
    risks = [{"name": r.name, "bad_minutes_per_year": round(bad_minutes_per_year(r), 2)} for r in body.risks]
    total = sum(bad_minutes_per_year(r) for r in body.risks)
    return {
        "risks": risks,
        "total_bad_minutes_per_year": round(total, 2),
        "yearly_budget_minutes": round(budget, 2),
        "within_budget": total <= budget,
    }


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict:
    return {"status": "ready"}


@app.get("/debug/fail", include_in_schema=False)
def debug_fail() -> dict:
    if os.getenv("ENABLE_DEBUG_FAIL", "false").lower() != "true":
        raise HTTPException(status_code=404, detail="Not Found")
    raise RuntimeError("deliberate failure for the observability demo")
