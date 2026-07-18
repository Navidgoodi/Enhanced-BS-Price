"""Volatility estimation: naive historical vol vs FIGARCH/GARCH forecasts.

Deliberately duplicated from ``us_option_pricing.volatility`` -- see pricing.py for why.
"""

import numpy as np

try:
    from arch import arch_model

    HAS_ARCH = True
except ImportError:
    HAS_ARCH = False


def naive_historical_vol(log_returns, window=30):
    """Annualized realized volatility over the last `window` daily log returns."""
    recent = log_returns[-window:]
    return float(np.std(recent, ddof=1) * np.sqrt(252))


def figarch_garch_forecast_sigma(log_returns, horizon_days, Tt):
    """Forecast annualized volatility over `horizon_days` using FIGARCH, falling back to GARCH.

    Returns (sigma_annual, model_name) or (None, "N/A"/"FAILED") if unavailable.
    """
    if not HAS_ARCH or horizon_days <= 0:
        return None, "N/A"
    r_pct = log_returns * 100.0
    for vol_name in ["FIGARCH", "GARCH"]:
        try:
            am = arch_model(r_pct, mean="Zero", vol=vol_name, p=1, q=1, dist="normal")
            res = am.fit(disp="off", show_warning=False)
            fc = res.forecast(horizon=horizon_days, reindex=False)
            daily_var_pct2 = fc.variance.values[-1]
            total_var_decimal = daily_var_pct2.sum() / (100.0 ** 2)
            sigma_annual = np.sqrt(total_var_decimal / Tt)
            return float(sigma_annual), vol_name
        except Exception as e:
            print(f"  [!] {vol_name} failed: {e}")
            continue
    return None, "FAILED"
