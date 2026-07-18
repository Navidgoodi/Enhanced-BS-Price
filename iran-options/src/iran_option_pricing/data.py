"""Live market data access via a TSE Market Watch crawler: option chains, contract
selection, out-of-sample VRP calibration, and dividend-yield estimation.

Credit: the TSE Market Watch crawling logic in ``fetch_tse_option_chain`` (parsing the
raw ``@``/``;``/``,``-delimited response from TSETMC's MarketWatchPlus endpoint into an
option chain) is based on code by Dr. Shapour Mohammadi.
"""

import datetime

import numpy as np
import pandas as pd
import requests

from .config import CALIB_MONEYNESS_BAND, MAX_SPREAD_PCT, MIN_DAYS, MIN_TRADES, TSETMC_URL
from .jalali_utils import jalali_to_gregorian, parse_strike_and_expiry
from .pricing import iv_brent_merton

try:
    from fake_useragent import UserAgent

    _UA = UserAgent()
except Exception:
    _UA = None


def _headers():
    ua = str(_UA.chrome) if _UA is not None else "Mozilla/5.0"
    return {"User-Agent": ua}


def fetch_tse_option_chain():
    """Scrape the current option chain (calls + puts, all underlyings) from TSE Market Watch.

    Crawler logic credit: Dr. Shapour Mohammadi.
    """
    resp = requests.get(TSETMC_URL, headers=_headers(), verify=False, timeout=15)
    main_text = resp.text
    raw_mkt = main_text.split("@")[2]
    if len(raw_mkt) < 2:
        raise RuntimeError("TSETMC returned empty data -- market may be closed.")
    mkt_df = pd.DataFrame(raw_mkt.split(";"))[0].str.split(",", expand=True).iloc[:, :23]
    mkt_df.columns = [
        "WEB-ID", "Ticker-Code", "Ticker", "Name", "Time", "Open", "Final", "Close", "No",
        "Volume", "Value", "Low", "High", "Y-Final", "EPS", "Base-Vol", "Unknown1", "Unknown2",
        "Sector", "Day_UL", "Day_LL", "Share-No", "Mkt-ID",
    ]
    mkt_df = mkt_df[["WEB-ID", "Ticker", "Name", "Close", "Final", "Y-Final", "Day_UL", "Day_LL", "Mkt-ID", "No"]]
    opt_df = mkt_df[mkt_df["Mkt-ID"].isin(["311", "312"])].copy()
    opt_df["Market"] = opt_df["Mkt-ID"].map({"311": "Call", "312": "Put"})
    num_cols = ["Close", "Final", "Y-Final", "Day_UL", "Day_LL", "No"]
    opt_df[num_cols] = opt_df[num_cols].apply(pd.to_numeric, errors="coerce")
    for col in ["Ticker", "Name"]:
        opt_df[col] = opt_df[col].str.replace("ي", "ی").str.replace("ك", "ک")
    opt_df["WEB-ID"] = opt_df["WEB-ID"].str.strip()
    opt_df = opt_df.set_index("WEB-ID")

    ob_df = pd.DataFrame(main_text.split("@")[3].split(";"))[0].str.split(",", expand=True)
    ob_df.columns = ["WEB-ID", "OB-Depth", "Sell-No", "Buy-No", "Buy-Price", "Sell-Price", "Buy-Vol", "Sell-Vol"]
    ob1 = ob_df[ob_df["OB-Depth"] == "1"].copy()
    ob1["WEB-ID"] = ob1["WEB-ID"].str.strip()
    ob1 = ob1.set_index("WEB-ID")
    ob_num = ["Sell-No", "Sell-Vol", "Sell-Price", "Buy-Price", "Buy-Vol", "Buy-No"]
    ob1[ob_num] = ob1[ob_num].apply(pd.to_numeric, errors="coerce")
    opt_df = opt_df.join(ob1[ob_num])

    def extract_underlying(name):
        idx = name.find("-")
        return name[8:idx].strip() if idx > 8 else ""

    opt_df["Underlying"] = opt_df["Name"].apply(extract_underlying)
    return opt_df


def _spread_pct(row):
    b, a = row["Buy-Price"], row["Sell-Price"]
    if b > 0 and a > 0:
        mid = (b + a) / 2
        return (a - b) / mid * 100
    return float("nan")  # one-sided or no live quote -- worse than any finite spread


def select_by_spread_gate(chain, S, exclude_strike=None, max_spread_pct=MAX_SPREAD_PCT, min_trades=MIN_TRADES):
    """
    Spread AND trade-count FIRST, moneyness SECOND: filters to contracts with
    a real two-sided quote, spread <= max_spread_pct, AND at least min_trades
    trades (across the whole chain, not just near ATM) -- a tight spread with
    almost no trades behind it is not trustworthy price discovery, it can just
    be a single resting quote nobody has hit. Among the survivors, picks the
    one closest to ATM; moneyness is deliberately allowed to drift away from
    1.0 if that's what it takes to get a trustworthy price. If NOTHING clears
    both gates, falls back to the least-bad available contract with an
    explicit warning (never silently substitutes an unreliable price as if
    it were trustworthy).
    """
    c = chain.copy()
    if exclude_strike is not None:
        c = c[c["Strike"] != exclude_strike]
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

    # Nothing clears both gates -- report the least-bad option, flagged as unreliable.
    ranked = c.sort_values(by=["SpreadPct", "_trades"], ascending=[True, False], na_position="last")
    return ranked.iloc[0], (
        f"NO strike met spread<={max_spread_pct}% & trades>={min_trades} -- using least-bad available (UNRELIABLE)"
    )


def select_calibration_contract(chain_df, target_strike, S, moneyness_band=CALIB_MONEYNESS_BAND):
    """
    Out-of-sample VRP calibration contract: spread-and-trades-gated (same
    quality bar as the target contract), excludes target_strike, AND
    restricted to a moneyness band around ATM -- unlike the target contract
    (which only needs a trustworthy PRICE), the calibration contract's whole
    job is to yield a trustworthy IMPLIED VOLATILITY via Brent, which
    requires enough Vega to be numerically well-conditioned. Falls back to
    the full chain (flagged) only if nothing in-band survives the gates.
    """
    others = chain_df[chain_df["Strike"] != target_strike].copy()
    others["_moneyness"] = others["Strike"] / S
    in_band = others[(others["_moneyness"] >= 1 - moneyness_band) & (others["_moneyness"] <= 1 + moneyness_band)]

    if not in_band.empty:
        row, note = select_by_spread_gate(in_band.drop(columns=["_moneyness"]), S)
        if row is not None:
            row = row.copy()
            row["_note"] = note + f" [moneyness-band +/-{moneyness_band:.0%}]"
            return row

    # Nothing usable in-band -- widen to the full (excl-target) chain, flagged.
    row, note = select_by_spread_gate(others.drop(columns=["_moneyness"]), S)
    if row is None:
        return None
    row = row.copy()
    row["_note"] = note + f" [NO strike within +/-{moneyness_band:.0%} of ATM -- widened, less reliable IV]"
    return row


def calibrate_vrp_multistrike(
    chain_df, target_strike, S, Tc, Tt, r, q, sigma_figarch, moneyness_band=CALIB_MONEYNESS_BAND
):
    """
    Calibrates the VRP multiplier from EVERY qualifying strike (not just the
    single "best" one), not only the target. Agreement across independent
    strikes (low dispersion) is much stronger evidence of a real market-wide
    volatility risk premium than a single point estimate; high dispersion
    means the estimate should not be trusted. Falls back to the single
    least-bad contract (old behaviour, flagged UNRELIABLE) only if zero
    strikes clear both quality gates.

    Returns: (median_multiplier, std_multiplier, n_strikes, detail_note)
    """
    others = chain_df[chain_df["Strike"] != target_strike].copy()
    others["_moneyness"] = others["Strike"] / S
    others["SpreadPct"] = others.apply(_spread_pct, axis=1)
    others["_trades"] = others["No"].fillna(0)

    in_band = others[(others["_moneyness"] >= 1 - moneyness_band) & (others["_moneyness"] <= 1 + moneyness_band)]
    qualified = in_band[(in_band["SpreadPct"] <= MAX_SPREAD_PCT) & (in_band["_trades"] >= MIN_TRADES)]

    if qualified.empty:
        # No strike clears both gates -- fall back to the single least-bad option, clearly flagged.
        row = select_calibration_contract(chain_df, target_strike, S, moneyness_band)
        if row is None or sigma_figarch <= 0:
            return None, None, 0, "no usable calibration strike at all"
        iv = iv_brent_merton(float(row["MarketPrice"]), S, float(row["Strike"]), Tc, Tt, r, q)
        if np.isnan(iv):
            return None, None, 0, "IV solve failed on the only available (unreliable) strike"
        mult = float(np.clip(iv / sigma_figarch, 0.5, 5.0))
        return mult, np.nan, 1, f"SINGLE UNRELIABLE strike K={row['Strike']:,.0f} ({row['_note']})"

    multipliers, detail_strikes = [], []
    for _, row in qualified.iterrows():
        iv = iv_brent_merton(float(row["MarketPrice"]), S, float(row["Strike"]), Tc, Tt, r, q)
        if not np.isnan(iv):
            multipliers.append(float(np.clip(iv / sigma_figarch, 0.5, 5.0)))
            detail_strikes.append(f"K={row['Strike']:,.0f}(IV={iv * 100:.1f}%)")

    if not multipliers:
        return None, None, 0, "all qualifying strikes failed IV solve"

    median_mult = float(np.median(multipliers))
    std_mult = float(np.std(multipliers)) if len(multipliers) > 1 else 0.0
    note = f"{len(multipliers)} qualifying strikes {detail_strikes}, std={std_mult:.3f}"
    return median_mult, std_mult, len(multipliers), note


def get_iran_chain_for_expiry(underlying, opt_df, S, min_days=MIN_DAYS, min_price=100):
    """
    Selects the nearest expiry >= min_days, then picks the TARGET contract by
    LIQUIDITY (not pure distance to S) among strikes within moneyness_band of
    S -- ATM is thin in the TSE options market often enough that "nearest
    strike" silently returns an unreliable one-sided quote. Falls back to the
    single most-liquid strike in the whole chain if none qualify within the
    band, and reports the resulting moneyness so this is never hidden.
    """
    sub = opt_df[opt_df["Underlying"] == underlying].copy()
    if sub.empty:
        print(f"  [!] no contracts for {underlying}.")
        return None
    sub[["Strike", "Expiry"]] = sub["Name"].apply(lambda n: pd.Series(parse_strike_and_expiry(n)))
    sub = sub.dropna(subset=["Strike", "Expiry"])
    today = datetime.date.today()
    candidates = []
    for exp_str in sorted(sub["Expiry"].unique()):
        try:
            exp_g = jalali_to_gregorian(exp_str)
        except Exception:
            continue
        days_c = (exp_g - today).days
        if days_c >= min_days:
            candidates.append((days_c, exp_str, exp_g))
    if not candidates:
        print(f"  [!] no expiry >= {min_days}d for {underlying}.")
        return None
    candidates.sort()
    days_cal, exp_str, exp_g = candidates[0]

    chain = sub[(sub["Expiry"] == exp_str) & (sub["Market"] == "Call")].copy()
    if chain.empty:
        return None

    def mid(row):
        b, a = row["Buy-Price"], row["Sell-Price"]
        if b > 0 and a > 0:
            return (b + a) / 2
        if b > 0:
            return float(b)
        if a > 0:
            return float(a)
        return float(row["Close"]) if row["Close"] > 0 else float("nan")

    chain["MarketPrice"] = chain.apply(mid, axis=1)
    chain = chain[chain["MarketPrice"] > min_price]
    if chain.empty:
        return None

    target, select_note = select_by_spread_gate(chain, S, max_spread_pct=MAX_SPREAD_PCT)
    if target is None:
        print(f"  [!] no valid target contract for {underlying}.")
        return None
    days_trad = np.busday_count(today, exp_g)

    if pd.notna(target["SpreadPct"]):
        print(
            f"  [strike-select] {select_note}; picked K={target['Strike']:,.0f} "
            f"(K/S={target['Moneyness']:.3f}, trades={target['_trades']:.0f}, "
            f"spread={target['SpreadPct']:.1f}%)"
        )
    else:
        print(
            f"  [strike-select] {select_note}; picked K={target['Strike']:,.0f} "
            f"(K/S={target['Moneyness']:.3f}, trades={target['_trades']:.0f}, no live two-sided quote)"
        )

    return {
        "chain": chain[["Strike", "MarketPrice", "No", "Buy-Price", "Sell-Price"]],
        "K": float(target["Strike"]), "MarketPrice": float(target["MarketPrice"]),
        "Moneyness": float(target["Strike"] / S),
        "No": float(target["No"]) if pd.notna(target["No"]) else 0.0,
        "BuyPrice": float(target["Buy-Price"]), "SellPrice": float(target["Sell-Price"]),
        "ExpiryJalali": exp_str, "ExpDateGregorian": exp_g, "DaysCal": days_cal, "DaysTrad": days_trad,
        "Tc": days_cal / 365.0, "Tt": days_trad / 252.0,
    }


def iran_escrowed_dividend_yield(divs_jalali, S, Tc_years, r, expiry_gregorian, fallback_q=0.0):
    """
    Escrowed-dividend yield, with a CREDIBILITY-WEIGHTED SHRINKAGE mechanism:

    When Tc (the option's remaining life) is much shorter than the stock's
    typical dividend cycle (avg_interval), the escrowed PV rests entirely on
    a single extrapolated future payment -- its exact date and amount are
    uncertain, and annualizing a one-off lumpy payment over a short Tc can
    produce an unrealistically large "rate" even though the underlying PV
    adjustment itself is arithmetically correct for THIS option's expiry.

    To damp that sensitivity, q_eff is a weighted blend of:
      - q_escrowed : the event-specific escrowed-PV yield (as before)
      - q_longrun  : a steady-state estimate, median_amount / avg_interval_years / S,
                     which doesn't depend on exactly which future date the
                     single projected payment lands on
    weighted by coverage = min(1, Tc_years / avg_interval_years) -- i.e. full
    trust in the escrowed number only when the option's life spans at least
    one full typical dividend cycle; linearly shrunk toward the long-run
    estimate otherwise.
    """
    dated = sorted((jalali_to_gregorian(j), a) for j, a in divs_jalali)
    if len(dated) < 2:
        return fallback_q, "fallback (insufficient dividend history)"
    dates = [d for d, a in dated]
    amounts = [a for d, a in dated]
    avg_interval_days = np.mean([(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)])
    avg_interval_years = avg_interval_days / 365.0
    median_amount = float(np.median(amounts))
    last_date = dates[-1]
    today = datetime.date.today()
    projected = []
    d = last_date
    while d < expiry_gregorian:
        d = d + datetime.timedelta(days=max(1, int(round(avg_interval_days))))
        if today < d <= expiry_gregorian:
            projected.append(d)
    if not projected:
        return fallback_q, "fallback (no dividend event expected before expiry)"

    pv = sum(median_amount * np.exp(-r * ((d - today).days / 365.0)) for d in projected)
    S_adj = S - pv
    if S_adj <= 0:
        return fallback_q, "fallback (S_adj <= 0, suspect data)"
    q_escrowed = float(np.clip(-np.log(S_adj / S) / Tc_years, 0.0, 0.5))

    q_longrun = float(np.clip(median_amount / avg_interval_years / S, 0.0, 0.5))
    coverage = float(np.clip(Tc_years / avg_interval_years, 0.0, 1.0))
    q_eff = coverage * q_escrowed + (1 - coverage) * q_longrun

    note = (
        f"escrowed+shrunk ({len(projected)} event(s), coverage={coverage:.2f}, "
        f"raw_escrowed={q_escrowed * 100:.2f}%, longrun={q_longrun * 100:.2f}%, manual data)"
    )
    return q_eff, note
