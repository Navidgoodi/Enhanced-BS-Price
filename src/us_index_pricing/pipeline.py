"""Pipeline: fetch data, price with both models, and assemble the comparison table."""

import numpy as np
import pandas as pd

from .config import FLAT_RATE_US, MIN_DAYS_US, US_DIV_PROXY, US_HISTORY_SYMBOL
from .data import (
    effective_dividend_yield_us,
    fetch_price_history,
    fetch_yield_curve,
    get_us_chain_for_expiry,
    interpolate_rate,
)
from .pricing import classic_black_scholes, iv_brent_merton, merton_bsm_price
from .volatility import figarch_garch_forecast_sigma, naive_historical_vol


def run_us_asset(label, candidates):
    """Run the Plain-vs-Enhanced comparison for a single asset (e.g. SPX or NDX)."""
    print("=" * 70)
    print(f" Asset: {label}")
    print("=" * 70)
    opt = get_us_chain_for_expiry(label, candidates, min_days=MIN_DAYS_US)
    if opt is None:
        return None
    S, K, Tc, Tt = opt["S"], opt["K"], opt["Tc"], opt["Tt"]
    market_price = opt["MarketPrice"]
    print(
        f"S={S:.2f} K={K:.2f} (K/S={opt['Moneyness']:.3f}) Market={market_price:.2f} "
        f"days(trad/cal)={opt['DaysTrad']}/{opt['DaysCal']}"
    )

    px_hist = fetch_price_history(US_HISTORY_SYMBOL[label], period="3y")
    if px_hist is None or len(px_hist) < 100:
        print("  [!] insufficient history.")
        return None
    log_returns = np.diff(np.log(px_hist.values))

    # Plain: classic Black-Scholes (1973)
    sigma_plain = naive_historical_vol(log_returns, 30)
    price_plain = classic_black_scholes(S, K, Tc, FLAT_RATE_US, sigma_plain)

    # Enhanced: Merton (dividend + Tc/Tt + rate curve) + FIGARCH
    sigma_figarch, vol_model = figarch_garch_forecast_sigma(log_returns, opt["DaysTrad"], Tt)
    if sigma_figarch is None:
        sigma_figarch, vol_model = sigma_plain, "historical (fallback)"
    curve = fetch_yield_curve()
    r_enh = interpolate_rate(curve, Tc, FLAT_RATE_US)
    q_enh, q_note = effective_dividend_yield_us(US_DIV_PROXY[label], S, Tc, r_enh, opt["ExpDate"], opt["q_naive"])
    price_enh = merton_bsm_price(S, K, Tc, Tt, r_enh, q_enh, sigma_figarch)

    market_iv_atm = iv_brent_merton(market_price, S, K, Tc, Tt, r_enh, q_enh)

    err_plain = abs(price_plain - market_price) / market_price * 100
    err_enh = abs(price_enh - market_price) / market_price * 100

    print(f"  Plain (classic BS): sigma={sigma_plain * 100:.2f}% r={FLAT_RATE_US * 100:.2f}%")
    print(
        f"  Enhanced (Merton+{vol_model}): sigma={sigma_figarch * 100:.2f}% "
        f"r={r_enh * 100:.2f}% q({q_note})={q_enh * 100:.3f}%"
    )
    print(
        f"  ATM market IV (diagnostic only) = {market_iv_atm * 100:.2f}%"
        if not np.isnan(market_iv_atm)
        else "  ATM IV solve failed"
    )

    return {
        "Asset": label, "S": S, "K": K, "Moneyness": opt["Moneyness"], "Tc": Tc, "Tt": Tt,
        "r": r_enh, "q": q_enh, "DaysCal": opt["DaysCal"],
        "Market": market_price, "Plain": price_plain, "ErrPlain": err_plain,
        "Enhanced": price_enh, "ErrEnhanced": err_enh,
        "MarketIV": market_iv_atm * 100 if not np.isnan(market_iv_atm) else np.nan,
        "SigmaPlain": sigma_plain * 100, "SigmaEnhanced": sigma_figarch * 100,
        "_sigma_plain_raw": sigma_plain, "_sigma_enh_raw": sigma_figarch,
    }


def run_all(asset_candidates):
    """Run the comparison for every asset in `asset_candidates` and return a results DataFrame."""
    us_results = []
    for label, candidates in asset_candidates.items():
        r = run_us_asset(label, candidates)
        if r:
            us_results.append(r)
    return pd.DataFrame(us_results)
