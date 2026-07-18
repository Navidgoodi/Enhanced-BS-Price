"""Option pricing models: classic Black-Scholes vs the Merton dividend-adjusted extension.

Deliberately duplicated from ``us_option_pricing.pricing`` rather than shared: this part
is kept fully independent since it's driven by an entirely different data source (a TSE
Market Watch crawler, vs. yfinance for the US part).
"""

import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm


def classic_black_scholes(S, K, T, r, sigma, option_type="call"):
    """Plain Black-Scholes (1973): no dividend term, single time base."""
    if T <= 0 or sigma <= 0:
        return max(0.0, S - K) if option_type == "call" else max(0.0, K - S)
    d1 = (np.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)
    if option_type == "call":
        return S * norm.cdf(d1) - K * np.exp(-r * T) * norm.cdf(d2)
    return K * np.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)


def merton_bsm_price(S, K, Tc, Tt, r, q, sigma, option_type="call"):
    """Merton (1973) extension: continuous dividend q, calendar/trading time split."""
    if Tc <= 0 or Tt <= 0 or sigma <= 0:
        return max(0.0, S - K) if option_type == "call" else max(0.0, K - S)
    d1 = (np.log(S / K) + (r - q) * Tc + 0.5 * sigma ** 2 * Tt) / (sigma * np.sqrt(Tt))
    d2 = d1 - sigma * np.sqrt(Tt)
    if option_type == "call":
        return S * np.exp(-q * Tc) * norm.cdf(d1) - K * np.exp(-r * Tc) * norm.cdf(d2)
    return K * np.exp(-r * Tc) * norm.cdf(-d2) - S * np.exp(-q * Tc) * norm.cdf(-d1)


def iv_brent_merton(target_price, S, K, Tc, Tt, r, q, option_type="call"):
    """Solve for the implied volatility that reproduces target_price under the Merton model."""

    def objective(sigma):
        return merton_bsm_price(S, K, Tc, Tt, r, q, sigma, option_type) - target_price

    try:
        return brentq(objective, 1e-4, 5.0, xtol=1e-5)
    except ValueError:
        return np.nan
