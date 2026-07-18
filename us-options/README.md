# US Index Option Pricing: Plain vs Enhanced

Compares two option pricing approaches for **SPX** and **NDX** call options, using one live near-ATM expiry per index fetched with `yfinance`:

- **Plain** — classic Black-Scholes (1973): flat risk-free rate, no dividends, 30-day historical volatility.
- **Enhanced** — Merton (1973) extension with:
  - continuous dividend yield estimated by escrowing projected dividends from a liquid ETF proxy (`SPY` / `QQQ`),
  - a calendar-time / trading-time split (`Tc` / `Tt`),
  - a risk-free rate interpolated from a short Treasury-yield curve (`^IRX`, `^FVX`, `^TNX`, `^TYX`),
  - a FIGARCH (falling back to GARCH) volatility forecast instead of a flat historical estimate.

The pipeline reports each model's absolute pricing error against the observed market price and produces several comparison plots (price, error, volatility, price-decay, and price-vs-spot curves).

> Data source: **Yahoo Finance** (`yfinance`). See [`../iran-options`](../iran-options) for the TSE (Tehran Stock Exchange) counterpart, which uses a different data source and is kept fully independent from this part.
>
> See [`../THEORY.md`](../THEORY.md) for the full theoretical background (SDE / Girsanov / Feynman-Kac derivation of the Black-Scholes-Merton formula, and the FIGARCH-vs-Brent distinction behind the Enhanced model here).

## Project structure

```
us-options/
├── src/us_option_pricing/   # Core package
│   ├── config.py            # Tickers, constants, quality-gate thresholds
│   ├── pricing.py           # classic_black_scholes, merton_bsm_price, iv_brent_merton
│   ├── volatility.py        # naive_historical_vol, figarch_garch_forecast_sigma
│   ├── data.py              # yfinance access: price history, option chain, rates, dividends
│   ├── pipeline.py          # Orchestrates data + pricing into a results DataFrame
│   └── visualize.py         # Plot generation
├── scripts/run_analysis.py  # CLI entrypoint
├── notebooks/                # Original exploratory notebook (outputs cleared)
├── tests/                    # Unit tests for the pure pricing/volatility functions
└── output/                   # Generated plots (git-ignored)
```

## Setup

```bash
cd us-options
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Usage

Run the full pipeline (fetches live market data, prints the comparison table, and saves plots to `output/`):

```bash
python scripts/run_analysis.py
```

Options:

```bash
python scripts/run_analysis.py --output-dir output --no-plots   # skip plot generation
```

You can also explore the original notebook in `notebooks/US_Index_Enhanced.ipynb`, or import the package directly:

```python
from us_option_pricing.config import US_ASSET_CANDIDATES
from us_option_pricing.pipeline import run_all
from us_option_pricing.visualize import plot_all

df = run_all(US_ASSET_CANDIDATES)
plot_all(df, output_dir="output")
```

## Testing

```bash
pytest -v
```

Tests cover the pure pricing/volatility functions (Black-Scholes, Merton, implied-volatility solver, historical vol) and require no network access. The data-fetching layer (`us_option_pricing/data.py`) depends on live market data from Yahoo Finance and is exercised through the CLI script rather than unit tests.

## Notes & caveats

- Requires a live internet connection (Yahoo Finance via `yfinance`) to fetch prices, option chains, dividends, and the yield curve.
- `FLAT_RATE_US` and `US_DEFAULT_Q` in `config.py` are fallback values used when live data is unavailable.
- The FIGARCH volatility forecast requires the `arch` package; if unavailable, the pipeline falls back to the historical volatility estimate.
- Market data, option chains, and dividend histories change over time — results are not reproducible run-to-run.
