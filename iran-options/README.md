# TSE Stock Option Pricing: Plain vs Enhanced vs VRP-Adjusted

Compares three option pricing approaches for two TSE (Tehran Stock Exchange) underlyings, **شستا (Shasta)** and **شپنا (Shepna)**, using a live near-ATM call option fetched by scraping TSE Market Watch:

- **Plain** — classic Black-Scholes (1973): flat risk-free rate, no dividends, 30-day historical volatility.
- **Enhanced** — Merton (1973) extension with:
  - a credibility-weighted, escrowed-dividend continuous yield (blended with a long-run steady-state estimate to damp sensitivity to a single lumpy projected payment),
  - a calendar-time / trading-time split (`Tc` / `Tt`),
  - a FIGARCH (falling back to GARCH) volatility forecast instead of a flat historical estimate.
- **VRP-adjusted** — the Enhanced model's volatility, multiplied by an out-of-sample volatility-risk-premium multiplier calibrated from *other* qualifying strikes in the same chain (never the target contract itself, to avoid circularity). Flagged as exploratory unless at least 2 independent strikes agree.

Every strike-selection step (target contract *and* VRP-calibration contracts) goes through the same spread/liquidity quality gate: a two-sided quote, spread ≤ 30%, and ≥ 5 trades — falling back to the least-bad available contract with an explicit "UNRELIABLE" flag rather than silently trusting a thin, one-sided, or low-volume quote.

> Data source: a **TSE Market Watch (TSETMC) crawler** + `finpy_tse` for price history, plus manually curated dividend history and Jalali-calendar handling. See [`../us-options`](../us-options) for the SPX/NDX counterpart, which uses `yfinance` and is kept fully independent from this part (no shared code — different data sources, different market conventions).
>
> See [`../THEORY.md`](../THEORY.md) for the full theoretical background (SDE / Girsanov / Feynman-Kac derivation of the Black-Scholes-Merton formula, the FIGARCH-vs-Brent distinction, and the VRP theory behind the third model here).

## Project structure

```
iran-options/
├── src/iran_option_pricing/  # Core package
│   ├── config.py              # TSE URL, constants, dividend history, quality-gate thresholds
│   ├── pricing.py             # classic_black_scholes, merton_bsm_price, iv_brent_merton
│   ├── volatility.py          # naive_historical_vol, figarch_garch_forecast_sigma
│   ├── jalali_utils.py        # Jalali<->Gregorian conversion, contract-name parsing
│   ├── data.py                 # TSE crawler, contract selection, VRP calibration, dividend yield
│   ├── pipeline.py            # Orchestrates data + all three pricing models into a DataFrame
│   └── visualize.py           # Plot generation
├── scripts/run_analysis.py    # CLI entrypoint
├── notebooks/                  # Original exploratory notebook (outputs cleared)
├── tests/                      # Unit tests for the pure functions (pricing, volatility, dates, dividends)
└── output/                     # Generated plots (git-ignored)
```

## Setup

```bash
cd iran-options
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Usage

Run the full pipeline (scrapes the live TSE option chain, prints the comparison table, and saves plots to `output/`):

```bash
python scripts/run_analysis.py
```

Options:

```bash
python scripts/run_analysis.py --output-dir output --no-plots   # skip plot generation
```

Only works while the TSE market is open (or has recent quotes cached) — the crawler raises a clear error if Market Watch returns empty data. You can also explore the original notebook in `notebooks/TSE_Stock_Enhanced.ipynb`, or import the package directly:

```python
from iran_option_pricing.pipeline import run_all
from iran_option_pricing.visualize import plot_all

df = run_all()  # defaults to شستا + شپنا
plot_all(df, output_dir="output")
```

## Testing

```bash
pytest -v
```

Tests cover the pure functions only (Black-Scholes, Merton, implied-volatility solver, historical vol, Jalali date conversion, contract-name parsing, and the escrowed-dividend estimator) and require no network access. The crawler and live pipeline (`iran_option_pricing/data.py`, `pipeline.py`) depend on TSE Market Watch being reachable and are exercised through the CLI script rather than unit tests.

## Acknowledgments

The TSE Market Watch crawling logic in `fetch_tse_option_chain` (`src/iran_option_pricing/data.py`) — parsing the raw response from TSETMC's `MarketWatchPlus` endpoint into an option chain — is based on code by **Dr. Shapour Mohammadi**. Credit for this part of the project belongs to him.

## Notes & caveats

- Requires a live internet connection to TSE Market Watch (`old.tsetmc.com`); returns a clear error if the market is closed / no data is returned.
- `IRAN_DIVIDENDS` in `config.py` is manually curated — update it as new dividend events are announced.
- `FLAT_RATE_IRAN` (38%) is a single flat rate for all models; Iran has no simple public short-rate curve to interpolate the way the US part does.
- The VRP-adjusted model is explicitly flagged as unreliable/exploratory whenever fewer than 2 independent strikes agree on the multiplier.
- Market data, option chains, and dividend histories change over time — results are not reproducible run-to-run.
