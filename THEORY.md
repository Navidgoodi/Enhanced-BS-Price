# Theoretical Background: Enhancing the Black-Scholes-Merton Model for Option Pricing

This document provides the shared theoretical background for both parts of this project (`us-options` and `iran-options`): the derivation of the Black-Scholes-Merton formula from an underlying stochastic process, and the rationale behind every enhancement applied on top of the plain model. The content is adapted from the project's final report ("Enhancing the Black-Scholes-Merton Model for Option Pricing: Two Foreign Assets, Two Iranian Assets").

## 1. Project Goal

The assignment was: *add improvements to the Black-Scholes model that make it more accurate, then put the price your model computes next to the market price and the classic Black-Scholes price, and see which one is closer to the market* — for two foreign options (index options) and two options on Iranian-market stocks.

This project covers two foreign assets — the S&P 500 index option (**SPX**) and the Nasdaq 100 index option (**NDX**) — and two Iranian assets — **Shasta** (شستا, Social Security Investment Co.) and **Shepna** (شپنا, Esfahan Oil Refining Co.). Unlike many similar projects that simply run a model once and report the result, this document deliberately documents the *path* to the final result as well: initial assumptions that turned out to be wrong, subtle bugs discovered through careful review, and methodological decisions that changed along the way. This transparency is intentional — it shows that the final result came out of a critical, defensible process, not the first run of a script.

## 2. Theoretical Foundations: From a Stochastic Process to a Closed-Form Formula

### 2.1 The Underlying Process Under the Real-World Measure

The underlying asset price is assumed to follow geometric Brownian motion (GBM) under the real-world probability measure $P$:

$$dS_t = \mu S_t\, dt + \sigma S_t\, dW_t^{P}$$

where $\mu$ is the expected return, $\sigma$ is the volatility, and $W_t^{P}$ is a standard Brownian motion under $P$.

### 2.2 Change of Measure via Girsanov's Theorem

$\mu$ is an unobservable, subjective quantity (it depends on the investor's risk appetite), so it cannot serve as the basis for unbiased pricing. Defining the market price of risk:

$$\theta = \frac{\mu - r + q}{\sigma}$$

Girsanov's theorem guarantees the existence of an equivalent probability measure $Q$ (the risk-neutral measure) under which:

$$dS_t = (r-q) S_t\, dt + \sigma S_t\, dW_t^{Q}$$

That is, the drift no longer depends on the unobservable $\mu$; under measure $Q$, every asset grows on average at the risk-free rate (net of the dividend yield).

### 2.3 The Black-Scholes Partial Differential Equation

By proving that the discounted price process $e^{-rt}S_t$ is a martingale under $Q$ (via Itô's lemma), and using a delta-hedging portfolio argument — constructing a portfolio of the option plus the right amount of the underlying share that is instantaneously risk-free — the Black-Scholes partial differential equation is derived.

### 2.4 The Feynman-Kac Theorem and the Closed-Form Solution

The Feynman-Kac theorem bridges this PDE and the discounted risk-neutral expectation of the payoff function. For a European call with payoff $\Phi(S) = \max(S-K, 0)$, this bridge leads to the closed-form formula:

$$C = S \cdot e^{-q\tau}\cdot N(d_1) - K \cdot e^{-r\tau}\cdot N(d_2)$$

$$d_1 = \frac{\ln(S/K) + \left(r-q+\frac{1}{2}\sigma^2\right)\tau}{\sigma\sqrt{\tau}}, \qquad d_2 = d_1 - \sigma\sqrt{\tau}$$

This is exactly what's implemented in the code as `merton_bsm_price`. Setting $q=0$ reduces it to exactly this project's **Plain** model (`classic_black_scholes`) — deliberately kept faithful to the original Black & Scholes (1973) formula, before Merton added a continuous dividend yield to it later that same year. This historical fidelity is the reason the codebase has two separate functions (`classic_black_scholes` vs. `merton_bsm_price`), not an arbitrary design choice.

## 3. Enhancements Applied on Top of the Base Model

Four enhancements were applied to the plain model, each replacing one model input with a real-data-driven estimate:

| Enhancement | Description | US market (`us-options`) | Iran market (`iran-options`) |
|---|---|---|---|
| $T_c/T_t$ time split | Drift on a calendar-day basis (365), volatility on a trading-day basis (252) — a deterministic time change on the Brownian motion that preserves the martingale property | ✓ | ✓ |
| Interest-rate curve | Rate interpolated from a yield curve built from live US Treasury rates (`^IRX`/`^FVX`/`^TNX`/`^TYX`), matched to the option's maturity | ✓ | ✗ (flat 38% rate — no reliable multi-maturity yield-curve source for Iran exists; see Section 8) |
| Discrete (escrowed) dividends | The present value of the actual projected dividend cash flow is subtracted from spot price and converted into an equivalent continuous yield | ✓ (from SPY/QQQ proxy data) | ✓ (from manually collected data; see Section 6) |
| FIGARCH/GARCH volatility | Forecasts the conditional variance path instead of using simple historical volatility | ✓ | ✓ |

## 4. Why FIGARCH? — And How It Differs From the Brent Method

Both methods are used in this project, but for two entirely different purposes — this distinction is the central conceptual point of the whole project.

### 4.1 Brent / Newton-Raphson — Solving the Inverse Problem (Calibration)

These methods take an option's market price and find the $\sigma$ that makes the Black-Scholes formula reproduce exactly that price. Brent (a derivative-free, bracketing method) and Newton-Raphson (a derivative-based method) both find the root of a monotonic single-variable function (thanks to $\text{Vega}>0$). The key point: these methods produce no new information about the future of volatility — they merely *translate* the market into Black-Scholes language. In the code, this role is played by `iv_brent_merton`.

### 4.2 FIGARCH/GARCH — Solving the Forward Problem (Forecasting)

These are time-series econometric models that are fed only historical returns of the underlying and forecast the future conditional-variance path — with no information from the target option's price whatsoever.

**Why this distinction is critical:** if the target option's own market-implied volatility were used as the model's $\sigma$ input instead of an independent forecast, a circular (tautological) argument would result: since $\sigma$ would be exactly the value that makes the formula match the market price, the model's error would always be near zero — not because the model is good, but because we already knew the answer and were arriving back at it (this is exactly the mistake the first version of the VRP model made — see Section 5).

**Why FIGARCH instead of plain GARCH(1,1):** equity-return volatility typically exhibits long memory — the autocorrelation of conditional variance decays slowly. GARCH(1,1) models this decay as exponential (fast), which can underestimate volatility at longer horizons (like this project's 60-120 day maturities). FIGARCH, with its fractional-differencing parameter $d$, models the (slower) hyperbolic decay instead. The project's code (`figarch_garch_forecast_sigma`) first tries FIGARCH(1,1) and, if it fails to converge (which can happen on short or noisy series), automatically falls back to GARCH(1,1) — and explicitly reports which model was actually used in the output.

### 4.3 How Both Methods Coexist in the Project

Brent hasn't been removed from this project — its role has shifted: in a "diagnostic" capacity (not as a model input), the actual market-implied volatility is extracted from the market price of the same ATM contract, purely to compare against the plain model's $\sigma$ and the enhanced model's $\sigma$ (the `MarketIV` column in the results tables). In short: **Brent answers "what volatility did the market actually price in?"; FIGARCH answers "what volatility do we forecast for the future?"**

## 5. A Third Model for Iran: Volatility Risk Premium (VRP) Adjustment

During analysis of the Iran data, it became clear that FIGARCH alone is not sufficient for this market. The reason: FIGARCH forecasts **physical volatility** — what actually happened in the past — but an option's market price depends on **risk-neutral volatility**, which also embeds a **Volatility Risk Premium (VRP)**. In developed markets this gap is usually small (~10-20%), but in the Iranian options market this gap can be much larger.

To model this gap **without falling into the circular-reasoning trap** (Section 4.2), a third model was introduced: FIGARCH multiplied by a VRP factor calibrated from a *different* contract (or contracts), never the target contract itself:

$$\text{VRP\_multiplier} = \frac{IV(\text{calibration strike})}{\sigma_{FIGARCH}}, \qquad \sigma_{\text{final}} = \sigma_{FIGARCH} \times \text{VRP\_multiplier}$$

Since $\sigma_{FIGARCH}$ is purely a function of the underlying's returns (not of any specific strike), this multiplier comes from a completely independent contract's price and is then applied to the target contract — with zero information leakage from the target price into the calibration. In the code, this logic lives in `calibrate_vrp_multistrike`, and is calibrated from **every** qualifying strike (not just one), so that the median and dispersion of the multiplier can be reported; if fewer than two independent strikes meet the quality bar simultaneously, the result is explicitly flagged "Exploratory" rather than "Confirmed."

## 6. Methodological Notes: Why the Code Is Designed This Way

This section summarizes the evolutionary path of the methodology — several key decisions that are directly reflected in the current code structure:

- **Fixing circular reasoning in VRP** (the most important fix): the first version of the VRP model computed its multiplier as $\text{VRP\_multiplier} = Market\_IV_{\text{target}} / \sigma_{\text{historical}}$. Algebraic substitution shows $\sigma_{\text{calibrated}} = \sigma_{\text{hist}} \times (Market\_IV/\sigma_{\text{hist}}) = Market\_IV$ — meaning the model would always (almost exactly) match the market price, not because the model was good, but because it already knew the answer. The fix: the VRP multiplier is calibrated from a completely different contract, which makes the result genuinely falsifiable — precisely the hallmark of a valid model.
- **Liquidity-based selection instead of "closest to ATM"**: in Iran's thin market, the strike closest to spot is often exactly where liquidity is zero. Selection was changed to "the most liquid contract within a reasonable band around $S$" (`select_by_spread_gate`).
- **Independent hard quality gates**: a tight spread alone isn't enough — a contract can have a small spread from a single resting order nobody has traded against. Two independent hard gates were added: a maximum relative spread of 30% (`MAX_SPREAD_PCT`) and a minimum of 5 trades (`MIN_TRADES`).
- **Moneyness restriction specific to VRP calibration**: deep ITM/OTM strikes have very low Vega, so the option price is almost entirely intrinsic value and barely sensitive to $\sigma$ — even small price noise, when inverted through the BSM formula, can throw the implied volatility to meaningless values (one real case: $K/S=0.744$ produced an implied vol of 130% on a stock with ~38% historical volatility). Calibration-contract selection was restricted to a ±20% moneyness band around ATM (`CALIB_MONEYNESS_BAND`).
- **Credibility-weighted shrinkage for single-event dividends**: when only one dividend event is projected within a short remaining option life, converting its present value into an annualized continuous rate can produce a misleading number. The final $q$ is a weighted blend of the escrowed $q$ and a stable long-run rate; the weight (coverage) is the ratio of the option's remaining life to the average dividend interval (`iran_escrowed_dividend_yield`).
- **Multi-strike VRP calibration with dispersion reporting**: calibration is performed across all qualifying strikes, the median and standard deviation of the multipliers are reported, and results with fewer than two independent qualifying strikes are labeled "Exploratory."

## 7. Results (From the Run Reported in the Project's Final Report)

**Note:** these numbers are the result of one specific historical run (recorded in the project's final report), not something every new run will reproduce — since market prices, option chains, and volatility data change every day.

### 7.1 Foreign Options (SPX, NDX)

| Asset | Market Price | Plain | Plain Error | Enhanced | Enhanced Error |
|---|---|---|---|---|---|
| S&P 500 (SPX) | 201.85 | 223.67 | 10.81% | 207.92 | 3.01% |
| Nasdaq 100 (NDX) | 1257.75 | 1572.68 | 25.04% | 1320.61 | 5.00% |

For both assets, the Enhanced model (FIGARCH + real dividends + rate curve) noticeably reduced the error. The main driver is volatility estimation: for NDX, simple historical volatility is off from the market's true implied volatility by 6.09 percentage points, while FIGARCH is off by only 1.26 percentage points.

### 7.2 Iranian Options (Shasta, Shepna)

| Asset | Moneyness | Market Price | Plain | Plain Error | Enhanced (FIGARCH) | Enhanced Error | VRP-adjusted | VRP Error |
|---|---|---|---|---|---|---|---|---|
| Shasta | 0.719 | 726 | 710 | 2.19% | 709 | 2.30% | — | 1.67% |
| Shepna | 0.893 | 2796 | 2213 | 20.83% | 1979 | 29.22% | — | 8.73% |

For Shasta and Shepna the pattern is completely different: improving physical-volatility forecasting alone (Enhanced/FIGARCH) not only didn't help, it made Shepna's result worse (20.83% → 29.22%) — exactly confirming the theoretical prediction of Section 5: when the VRP gap is large, improving physical-volatility forecasting alone has a hard ceiling. Only after adding the VRP adjustment (calibrated from one independent strike) did both models get closer to the market (Shasta: 2.30% → 1.67%; Shepna: 29.22% → 8.73%).

**A necessary caveat:** since the VRP multiplier for both Iranian assets was calibrated from only a single calibration strike (not multiple independent strikes in agreement), these results should be read as "directionally strong evidence," not "statistically confirmed" — this limitation is due to the low depth of the Iranian dividend-stock options market at this particular maturity, not a weakness of the model or method.

## 8. Limitations

1. The enhanced model is not a full stochastic-volatility model (like Heston) and does not reproduce the volatility smile; it only calibrates a single point on the volatility surface.
2. For the Iran market, due to the lack of a reliable multi-maturity yield-curve source, the interest rate is held flat (38%) for all three models — the rate-curve enhancement is only applied to the US part.
3. The VRP-adjusted model for Iran is calibrated only cross-sectionally (across strikes at the same point in time), not from an independent historical period — since live historical Iranian option-chain data was not available.
4. Dividend projection is based on repeating the median of recent payments at the historical average interval, and does not model future growth or changes in dividend policy.
5. Trading-day counting only excludes weekends, not official holidays.
6. With $n=2$ Iranian assets, no statistical significance test (e.g. a t-test) on the VRP improvement is valid; the results are descriptive, not inferential.

## 9. Future Work

- Apply this same VRP framework (multi-strike calibration with dispersion reporting) to SPX/NDX options, where market depth is far greater, to test whether VRP is a statistically measurable, persistent phenomenon — a test that Iran's shallow market currently cannot support.
- If a historical (not just live) option-chain data source becomes available, perform genuine out-of-sample-in-time validation: calibrate VRP from one day's data, and test its accuracy on subsequent days' pricing.

## 10. References

- Black, F. and Scholes, M. (1973). *The Pricing of Options and Corporate Liabilities*. Journal of Political Economy.
- Merton, R. C. (1973). *Theory of Rational Option Pricing*. Bell Journal of Economics and Management Science.
- Girsanov, I. V. (1960). *On Transforming a Certain Class of Stochastic Processes by Absolutely Continuous Substitution of Measures*.
- French, K. R. (1984). *Stock Returns and the Weekend Effect*. Journal of Financial Economics.
- Nelson, D. B. (1990). *ARCH Models as Diffusion Approximations*. Journal of Econometrics.
- Baillie, R. T., Bollerslev, T., and Mikkelsen, H. O. (1996). *Fractionally Integrated GARCH*. Journal of Econometrics.
- Bollerslev, T., Tauchen, G., and Zhou, H. (2009). *Expected Stock Returns and Variance Risk Premia*. Review of Financial Studies.

## 11. Code Credits

The Tehran Stock Exchange option-chain crawling logic (`fetch_tse_option_chain` in [`iran-options/src/iran_option_pricing/data.py`](iran-options/src/iran_option_pricing/data.py)) — i.e. the method for fetching and parsing the raw data from TSETMC's Market Watch service — is based on code by **Dr. Shapour Mohammadi**. Credit for this part of the project belongs to him.
