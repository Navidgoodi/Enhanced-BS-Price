"""Pipeline: fetch TSE data, price with all three models, and assemble the comparison table."""

import datetime

import finpy_tse as fpt
import jdatetime as jdt
import numpy as np
import pandas as pd

from .config import FLAT_RATE_IRAN, IRAN_DIVIDENDS, IRAN_LABELS_EN, MIN_DAYS
from .data import (
    calibrate_vrp_multistrike,
    fetch_tse_option_chain,
    get_iran_chain_for_expiry,
    iran_escrowed_dividend_yield,
)
from .pricing import classic_black_scholes, iv_brent_merton, merton_bsm_price
from .volatility import figarch_garch_forecast_sigma, naive_historical_vol


def run_iran_asset(underlying, opt_df, lookback_days=730):
    """Run the Plain / Enhanced / VRP-adjusted comparison for a single TSE underlying."""
    print("=" * 70)
    print(f" Asset: {underlying}")
    print("=" * 70)
    today_g = datetime.date.today()
    today_j = jdt.date.fromgregorian(date=today_g)
    start_j = today_j - jdt.timedelta(days=lookback_days)
    prices = fpt.Get_Price_History(
        stock=underlying, start_date=str(start_j), end_date=str(today_j),
        ignore_date=False, adjust_price=True, show_weekday=False, double_date=False,
    )
    if not isinstance(prices, pd.DataFrame) or prices.empty:
        print("  [!] no price history.")
        return None
    adjp = prices["Adj Close"].values.astype(float)
    S = float(adjp[-1])
    log_returns = np.diff(np.log(adjp))

    opt = get_iran_chain_for_expiry(underlying, opt_df, S, min_days=MIN_DAYS)
    if opt is None:
        return None
    K, market_price, Tc, Tt = opt["K"], opt["MarketPrice"], opt["Tc"], opt["Tt"]
    print(
        f"S={S:,.0f} K={K:,.0f} (K/S={opt['Moneyness']:.3f}) Market={market_price:,.0f} "
        f"days(trad/cal)={opt['DaysTrad']}/{opt['DaysCal']}"
    )
    atm_spread_pct = (
        (opt["SellPrice"] - opt["BuyPrice"]) / market_price * 100
        if (opt["BuyPrice"] > 0 and opt["SellPrice"] > 0) else float("nan")
    )
    if not np.isnan(atm_spread_pct):
        print(
            f"  [liquidity] ATM strike: trades={opt['No']:.0f} | bid={opt['BuyPrice']:,.0f} "
            f"ask={opt['SellPrice']:,.0f} | spread={atm_spread_pct:.1f}% of mid"
        )
    else:
        print(f"  [liquidity] ATM strike: trades={opt['No']:.0f} | one-sided or no live quote (using Close fallback)")

    # Model 1: Plain -- classic Black-Scholes (1973), no dividend, single time base
    sigma_plain = naive_historical_vol(log_returns, 30)
    price_plain = classic_black_scholes(S, K, Tc, FLAT_RATE_IRAN, sigma_plain)

    # Model 2: Enhanced -- Merton (dividend + Tc/Tt) + FIGARCH physical vol
    sigma_figarch, vol_model = figarch_garch_forecast_sigma(log_returns, opt["DaysTrad"], Tt)
    if sigma_figarch is None:
        sigma_figarch, vol_model = sigma_plain, "historical (fallback)"
    q_enh, q_note = iran_escrowed_dividend_yield(
        IRAN_DIVIDENDS[underlying], S, Tc, FLAT_RATE_IRAN, opt["ExpDateGregorian"]
    )
    price_enh = merton_bsm_price(S, K, Tc, Tt, FLAT_RATE_IRAN, q_enh, sigma_figarch)

    # Diagnostic only: ATM market IV (Merton-based, not a model input)
    market_iv_atm = iv_brent_merton(market_price, S, K, Tc, Tt, FLAT_RATE_IRAN, q_enh)

    # Model 3: VRP-adjusted -- calibrated off a DIFFERENT strike (non-circular)
    vrp_mult, vrp_std, vrp_n, vrp_detail = calibrate_vrp_multistrike(
        opt["chain"], K, S, Tc, Tt, FLAT_RATE_IRAN, q_enh, sigma_figarch
    )
    price_vrp, err_vrp, vrp_note = np.nan, np.nan, "N/A"
    # Need at least 2 independent qualifying strikes to call this "supported", not just point-estimated.
    reliable_vrp = vrp_n >= 2
    if vrp_mult is not None:
        sigma_vrp = sigma_figarch * vrp_mult
        price_vrp = merton_bsm_price(S, K, Tc, Tt, FLAT_RATE_IRAN, q_enh, sigma_vrp)
        err_vrp = abs(price_vrp - market_price) / market_price * 100
        vrp_note = vrp_detail
    print(f"  VRP calibration: n_strikes={vrp_n} | {vrp_detail}")
    if not reliable_vrp:
        print(
            f"  [!] VRP evidence is EXPLORATORY ONLY (n={vrp_n} qualifying strike(s) -- "
            f"need >=2 independent strikes in agreement to call this supported, not just a point estimate)."
        )
    if np.isnan(price_vrp):
        print(f"  [!] VRP model unavailable: {vrp_note}")

    err_plain = abs(price_plain - market_price) / market_price * 100
    err_enh = abs(price_enh - market_price) / market_price * 100

    print(f"  Plain (classic BS): sigma={sigma_plain * 100:.2f}% r=38%")
    print(f"  Enhanced (Merton+{vol_model}): sigma={sigma_figarch * 100:.2f}% q({q_note})={q_enh * 100:.2f}%")
    if vrp_mult is not None:
        std_str = f"{vrp_std:.3f}" if (vrp_std is not None and not np.isnan(vrp_std)) else "N/A (n=1)"
        print(
            f"  VRP: multiplier(median)={vrp_mult:.3f} std={std_str} n={vrp_n} "
            f"-> sigma={sigma_figarch * vrp_mult * 100:.2f}%"
        )
    print(
        f"  ATM market IV (diagnostic only) = {market_iv_atm * 100:.2f}%"
        if not np.isnan(market_iv_atm) else "  ATM IV solve failed"
    )

    sigma_vrp_raw = sigma_figarch * vrp_mult if vrp_mult is not None else np.nan

    return {
        "Asset": IRAN_LABELS_EN[underlying], "S": round(S, 0), "K": round(K, 0),
        "Moneyness": round(opt["Moneyness"], 3),
        "Trades": opt["No"], "Spread%": round(atm_spread_pct, 1) if not np.isnan(atm_spread_pct) else np.nan,
        "Market": round(market_price, 0),
        "Plain": round(price_plain, 0), "ErrPlain": round(err_plain, 2),
        "Enhanced": round(price_enh, 0), "ErrEnhanced": round(err_enh, 2),
        "VRP_Price": round(price_vrp, 0) if not np.isnan(price_vrp) else np.nan,
        "ErrVRP": round(err_vrp, 2) if not np.isnan(err_vrp) else np.nan,
        "VRP_Multiplier": round(vrp_mult, 3) if vrp_mult is not None else np.nan,
        "VRP_Std": round(vrp_std, 3) if (vrp_std is not None and not np.isnan(vrp_std)) else np.nan,
        "VRP_NStrikes": vrp_n,
        "VRP_Reliable": reliable_vrp,
        "MarketIV": round(market_iv_atm * 100, 2) if not np.isnan(market_iv_atm) else np.nan,
        "SigmaPlain": round(sigma_plain * 100, 2), "SigmaEnhanced": round(sigma_figarch * 100, 2),
        # --- raw (unrounded) values kept only so the richer visualization functions
        #     can re-price each model at other tau/S points without re-fetching data ---
        "_S_raw": S, "_K_raw": K, "_Tc_raw": Tc, "_r_raw": FLAT_RATE_IRAN, "_q_raw": q_enh,
        "_SigmaPlain_raw": sigma_plain, "_SigmaEnhanced_raw": sigma_figarch, "_SigmaVRP_raw": sigma_vrp_raw,
        "_Market_raw": market_price,
    }


def run_all(underlyings=None):
    """Run the comparison for every underlying in IRAN_DIVIDENDS (or a custom list) and
    return a results DataFrame. Returns an empty DataFrame if the option chain fetch fails
    entirely (e.g. market closed)."""
    underlyings = list(IRAN_DIVIDENDS.keys()) if underlyings is None else underlyings
    iran_results = []
    try:
        tse_opt_df = fetch_tse_option_chain()
        for underlying in underlyings:
            r = run_iran_asset(underlying, tse_opt_df)
            if r:
                iran_results.append(r)
    except RuntimeError as e:
        print(f"[!] {e}")
    return pd.DataFrame(iran_results)
