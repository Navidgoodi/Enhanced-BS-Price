"""Unit tests for the escrowed-dividend yield estimator (pure function, no network access)."""

import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from iran_option_pricing.data import iran_escrowed_dividend_yield  # noqa: E402


def _jalali_dates_covering(years_back=3):
    """Build synthetic yearly Jalali ex-dates far enough in the past that at least
    one future payment is projected before a ~1-year-out expiry."""
    base_year = 1401
    return [(f"{base_year + i}/08/01", 100 + i * 10) for i in range(years_back)]


def test_returns_fallback_with_insufficient_history():
    q, note = iran_escrowed_dividend_yield(
        [("1403/08/01", 100)], S=1000, Tc_years=0.5, r=0.3, expiry_gregorian=datetime.date.today(), fallback_q=0.05
    )
    assert q == 0.05
    assert "fallback" in note


def test_escrowed_yield_is_nonnegative_and_bounded():
    divs = _jalali_dates_covering()
    expiry = datetime.date.today() + datetime.timedelta(days=365)
    q, note = iran_escrowed_dividend_yield(divs, S=10000, Tc_years=1.0, r=0.38, expiry_gregorian=expiry)
    assert 0.0 <= q <= 0.5


def test_escrowed_yield_uses_fallback_when_s_adj_invalid():
    # A dividend amount much larger than S should trigger the S_adj <= 0 fallback path.
    divs = [("1401/08/01", 100000), ("1402/08/01", 100000), ("1403/08/01", 100000)]
    expiry = datetime.date.today() + datetime.timedelta(days=200)
    q, note = iran_escrowed_dividend_yield(
        divs, S=1000, Tc_years=200 / 365, r=0.38, expiry_gregorian=expiry, fallback_q=0.02
    )
    assert q == 0.02
    assert "fallback" in note
