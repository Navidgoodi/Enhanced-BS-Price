"""Unit tests for the pure pricing functions (no network access required)."""

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from us_option_pricing.pricing import classic_black_scholes, iv_brent_merton, merton_bsm_price  # noqa: E402


def test_classic_black_scholes_call_positive():
    price = classic_black_scholes(S=100, K=100, T=1, r=0.05, sigma=0.2)
    assert price > 0


def test_classic_black_scholes_zero_vol_or_time_is_intrinsic():
    assert classic_black_scholes(S=110, K=100, T=0, r=0.05, sigma=0.2) == pytest.approx(10.0)
    assert classic_black_scholes(S=90, K=100, T=1, r=0.05, sigma=0) == pytest.approx(0.0)


def test_classic_black_scholes_put_call_relationship():
    call = classic_black_scholes(S=100, K=100, T=1, r=0.05, sigma=0.2, option_type="call")
    put = classic_black_scholes(S=100, K=100, T=1, r=0.05, sigma=0.2, option_type="put")
    # Put-call parity: C - P = S - K*exp(-rT)
    assert (call - put) == pytest.approx(100 - 100 * np.exp(-0.05 * 1), abs=1e-6)


def test_merton_bsm_reduces_to_classic_when_q_is_zero_and_tc_equals_tt():
    S, K, T, r, sigma = 100, 95, 0.5, 0.03, 0.25
    classic = classic_black_scholes(S, K, T, r, sigma)
    merton = merton_bsm_price(S, K, T, T, r, 0.0, sigma)
    assert merton == pytest.approx(classic, abs=1e-8)


def test_merton_bsm_dividend_reduces_call_price():
    S, K, Tc, Tt, r, sigma = 100, 100, 1.0, 1.0, 0.05, 0.2
    no_div = merton_bsm_price(S, K, Tc, Tt, r, 0.0, sigma)
    with_div = merton_bsm_price(S, K, Tc, Tt, r, 0.02, sigma)
    assert with_div < no_div


def test_iv_brent_merton_recovers_input_sigma():
    S, K, Tc, Tt, r, q, sigma = 100, 100, 0.5, 0.5, 0.04, 0.01, 0.22
    price = merton_bsm_price(S, K, Tc, Tt, r, q, sigma)
    implied = iv_brent_merton(price, S, K, Tc, Tt, r, q)
    assert implied == pytest.approx(sigma, abs=1e-4)


def test_iv_brent_merton_returns_nan_when_unsolvable():
    # A target price far outside any feasible range should fail to solve.
    implied = iv_brent_merton(1e9, S=100, K=100, Tc=0.5, Tt=0.5, r=0.04, q=0.01)
    assert np.isnan(implied)
