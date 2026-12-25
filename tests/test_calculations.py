"""Unit tests: the two formulas, without HTTP."""

import pytest

from app.main import Risk, bad_minutes_per_year, error_budget_minutes


def test_budget_999_over_one_year():
    assert error_budget_minutes(99.9, 365) == pytest.approx(525.6)


def test_budget_9995_over_30_days():
    assert error_budget_minutes(99.95, 30) == pytest.approx(21.6)


def test_budget_100_percent_is_zero():
    assert error_budget_minutes(100, 30) == pytest.approx(0)


def test_bad_minutes_course_example():
    risk = Risk(name="bad deploy", ttd_minutes=5, ttr_minutes=30, frequency_per_year=12, users_affected_percent=50)
    assert bad_minutes_per_year(risk) == pytest.approx(210)
