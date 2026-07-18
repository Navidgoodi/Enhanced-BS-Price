"""Unit tests for volatility estimation helpers."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from iran_option_pricing.volatility import naive_historical_vol  # noqa: E402


def test_naive_historical_vol_is_nonnegative():
    rng = np.random.default_rng(42)
    log_returns = rng.normal(0, 0.01, size=252)
    vol = naive_historical_vol(log_returns, window=30)
    assert vol > 0


def test_naive_historical_vol_scales_with_std():
    rng = np.random.default_rng(0)
    low_vol_returns = rng.normal(0, 0.001, size=100)
    high_vol_returns = rng.normal(0, 0.05, size=100)
    assert naive_historical_vol(low_vol_returns) < naive_historical_vol(high_vol_returns)
