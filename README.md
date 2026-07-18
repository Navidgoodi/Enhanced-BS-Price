# Option Pricing: Iran & US

Two fully independent option-pricing projects, kept side by side in one repository because they explore the same core idea (classic Black-Scholes vs a dividend/volatility-enhanced model) on two very different markets. **They share no code** — each part has its own pricing/volatility implementation, since each is driven by a completely different live data source and market convention.

| | [`us-options/`](us-options) | [`iran-options/`](iran-options) |
|---|---|---|
| **Market** | SPX & NDX (US index options) | TSE stocks: شستا (Shasta), شپنا (Shepna) |
| **Data source** | `yfinance` (Yahoo Finance) | TSE Market Watch crawler + `finpy_tse` |
| **Calendar** | Gregorian | Jalali (Iranian solar Hijri) |
| **Models compared** | Plain (classic BS) vs Enhanced (Merton + FIGARCH + rate curve + dividend) | Plain vs Enhanced (Merton + FIGARCH) vs VRP-adjusted (out-of-sample) |
| **Package** | `us_option_pricing` | `iran_option_pricing` |

Each part is a self-contained project: its own `src/`, `scripts/`, `notebooks/`, `tests/`, `requirements*.txt`, `pyproject.toml`, and `README.md`. See the README inside each folder for setup and usage instructions specific to that part.

For the shared mathematical foundations behind both parts — the SDE / Girsanov / Feynman-Kac derivation of the Black-Scholes-Merton formula, why FIGARCH is used for volatility forecasting instead of (and alongside) Brent-solved implied volatility, the theory behind the Iran-only VRP-adjusted model, sample results, and limitations — see **[`THEORY.md`](THEORY.md)**.

## Repository layout

```
option-pricing-iran-us/
├── us-options/        # SPX/NDX pricing (yfinance) — see us-options/README.md
├── iran-options/       # TSE stock pricing (own crawler) — see iran-options/README.md
├── THEORY.md           # Shared theoretical background for both parts
├── .github/workflows/  # CI: lints + tests both parts independently
├── LICENSE
└── .gitignore
```

## License

MIT — see [LICENSE](LICENSE). Applies to both parts.
