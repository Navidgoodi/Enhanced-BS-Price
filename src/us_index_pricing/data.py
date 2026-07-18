"""Live market data access via yfinance: price history, option chains, rates, dividends."""

import datetime
import time

import numpy as np
import pandas as pd
import yfinance as yf

from .config import MAX_SPREAD_PCT, MIN_DAYS_US, MIN_TRADES, US_DEFAULT_Q, YIELD_CURVE_TICKERS


def _retry(fn, attempts=3, delay=1.5, label=""):
    last_err = None
    for _ in range(attempts):
        try:
            return fn()
        except Exception as e:
            last_err = e
            time.sleep(delay)
    if last_err:
        print(f"  [!] error in {label}: {last_err}")
    return None


def fetch_price_history(symbol, period="3y"):
    t = _retry(lambda: yf.Ticker(symbol), label=f"Ticker({symbol})")
    if t is None:
        return None
    h = _retry(lambda: t.history(period=period), label=f"history({symbol})")
    return None if (h is None or h.empty) else h["Close"]


def fetch_yield_curve():
    maturities, rates = [], []
    for mat, sym in YIELD_CURVE_TICKERS.items():
        px = fetch_price_history(sym, period="5d")
        if px is None or px.empty:
            continue
        last = px.iloc[-1]
        if pd.isna(last):
            continue
        maturities.append(mat)
        rates.append(last / 100.0)
    if len(maturities) < 2:
        return None
    order = np.argsort(maturities)
    return np.array(maturities)[order], np.array(rates)[order]


def interpolate_rate(curve, Tc_years, fallback_rate):
    if curve is None:
        return fallback_rate
    mats, rates = curve
    return float(np.interp(np.clip(Tc_years, mats.min(), mats.max()), mats, rates))


def _spread_pct(row):
    b, a = row["Buy-Price"], row["Sell-Price"]
    if b > 0 and a > 0:
        mid = (b + a) / 2
        return (a - b) / mid * 100
    return float("nan")


def select_by_spread_gate(chain, S, max_spread_pct=MAX_SPREAD_PCT, min_trades=MIN_TRADES):
    """Picks the contract closest to ATM among those with a real two-sided
    quote, spread <= max_spread_pct, and enough volume -- same quality gate
    used throughout this project, not just 'nearest strike'."""
    c = chain.copy()
    c = c[c["MarketPrice"] > 0]
    if c.empty:
        return None, "no candidate contracts"
    c["SpreadPct"] = c.apply(_spread_pct, axis=1)
    c["Moneyness"] = c["Strike"] / S
    c["_dist"] = (c["Moneyness"] - 1).abs()
    c["_trades"] = c["No"].fillna(0)
    qualified = c[(c["SpreadPct"] <= max_spread_pct) & (c["_trades"] >= min_trades)]
    if not qualified.empty:
        ranked = qualified.sort_values(by=["_dist", "SpreadPct", "_trades"], ascending=[True, True, False])
        return ranked.iloc[0], f"spread<={max_spread_pct}% & trades>={min_trades} satisfied"
    ranked = c.sort_values(by=["SpreadPct", "_trades"], ascending=[True, False], na_position="last")
    return ranked.iloc[0], "NO strike met quality gates -- using least-bad available (UNRELIABLE)"


def get_us_chain_for_expiry(label, candidates, min_days=MIN_DAYS_US):
    """Fetches ONE expiry (the nearest one with >= min_days remaining)."""
    ticker_obj, hist, used_symbol = None, None, None
    for sym in candidates:
        t = _retry(lambda: yf.Ticker(sym), label=f"Ticker({sym})")
        if t is None:
            continue
        h = _retry(lambda: t.history(period="1d"), label=f"history({sym})")
        if h is None or h.empty:
            h = _retry(lambda: t.history(period="5d"), label=f"history5d({sym})")
        if h is not None and not h.empty and t.options:
            ticker_obj, hist, used_symbol = t, h, sym
            break
    if ticker_obj is None:
        print(f"  [!] no usable option chain for {label}.")
        return None
    S = float(hist["Close"].iloc[-1])

    info = {}
    try:
        info = ticker_obj.info
    except Exception:
        pass
    q_raw = info.get("dividendYield", None)
    q_naive = US_DEFAULT_Q.get(used_symbol, 0.0) if q_raw is None else (q_raw / 100.0 if q_raw > 1.0 else q_raw)

    today = datetime.date.today()
    target_exp, Tc, Tt, days_cal, days_trad = None, 0, 0, 0, 0
    for exp in ticker_obj.options:
        exp_date = datetime.datetime.strptime(exp, "%Y-%m-%d").date()
        days_c = (exp_date - today).days
        if days_c >= min_days:
            target_exp, days_cal = exp, days_c
            days_trad = np.busday_count(today, exp_date)
            Tc, Tt = days_cal / 365.0, days_trad / 252.0
            break
    if not target_exp:
        print(f"  [!] no expiry >= {min_days}d for {label}.")
        return None

    chain_raw = _retry(lambda: ticker_obj.option_chain(target_exp), label=f"chain({used_symbol})")
    if chain_raw is None:
        return None
    calls = chain_raw.calls.copy()
    calls = calls.rename(columns={"strike": "Strike", "bid": "Buy-Price", "ask": "Sell-Price", "volume": "No"})
    calls["MarketPrice"] = (calls["Buy-Price"] + calls["Sell-Price"]) / 2
    calls.loc[calls["MarketPrice"] <= 0, "MarketPrice"] = calls.loc[calls["MarketPrice"] <= 0, "lastPrice"]
    calls = calls[calls["MarketPrice"] > 0.05]
    calls["No"] = calls["No"].fillna(0)
    if calls.empty:
        return None

    target, select_note = select_by_spread_gate(calls, S)
    if target is None:
        print(f"  [!] no valid target contract for {label}.")
        return None

    print(
        f"  [strike-select] {select_note}; picked K={target['Strike']:,.0f} "
        f"(K/S={target['Moneyness']:.3f}, volume={target['_trades']:.0f}, "
        f"spread={target['SpreadPct']:.1f}%)"
    )

    return {
        "Label": label, "Ticker": used_symbol, "S": S, "K": float(target["Strike"]),
        "Moneyness": float(target["Strike"] / S), "MarketPrice": float(target["MarketPrice"]),
        "Tc": Tc, "Tt": Tt, "ExpDate": target_exp, "DaysCal": days_cal, "DaysTrad": days_trad,
        "q_naive": q_naive,
    }


def effective_dividend_yield_us(proxy_symbol, S, Tc_years, r_short, expiry_date, fallback_q):
    """Estimate a continuous dividend yield by escrowing expected cash dividends
    (scaled from a liquid ETF proxy) before the option's expiry."""
    t = _retry(lambda: yf.Ticker(proxy_symbol), label=f"Ticker({proxy_symbol})")
    if t is None:
        return fallback_q, "fallback (proxy fetch failed)"
    divs = _retry(lambda: t.dividends, label=f"dividends({proxy_symbol})")
    if divs is None or len(divs) < 4:
        return fallback_q, "fallback (insufficient dividend history)"
    proxy_hist = fetch_price_history(proxy_symbol, period="5d")
    if proxy_hist is None or proxy_hist.empty:
        return fallback_q, "fallback (proxy price fetch failed)"
    proxy_price = float(proxy_hist.iloc[-1])
    if proxy_price <= 0:
        return fallback_q, "fallback (invalid proxy price)"
    scale_factor = S / proxy_price
    divs = divs.tz_localize(None) if divs.index.tz is not None else divs
    last4 = divs.iloc[-4:]
    avg_interval = np.mean(np.diff(last4.index.values).astype("timedelta64[D]").astype(int))
    amount = float(np.median(last4.values)) * scale_factor
    last_date = last4.index[-1].date()
    today = datetime.date.today()
    exp_date = datetime.datetime.strptime(expiry_date, "%Y-%m-%d").date()
    projected = []
    d = last_date
    while d < exp_date:
        d = d + datetime.timedelta(days=max(1, int(round(avg_interval))))
        if today < d <= exp_date:
            projected.append(d)
    if not projected:
        return fallback_q, "fallback (no dividend expected before expiry)"
    pv = sum(amount * np.exp(-r_short * ((d - today).days / 365.0)) for d in projected)
    S_adj = S - pv
    if S_adj <= 0:
        return fallback_q, "fallback (S_adj <= 0)"
    q_eff = float(np.clip(-np.log(S_adj / S) / Tc_years, 0.0, 0.06))
    return q_eff, f"escrowed ({len(projected)} event(s))"
