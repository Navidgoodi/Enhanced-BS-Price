"""Static configuration and constants for the TSE (Tehran Stock Exchange) pricing pipeline."""

# TSE Market Watch endpoint scraped for live option-chain quotes.
TSETMC_URL = "http://old.tsetmc.com/tsev2/data/MarketWatchPlus.aspx"

# Flat risk-free rate used by all three pricing models (Iran has no simple public short-rate curve).
FLAT_RATE_IRAN = 0.38

# Minimum number of calendar days to expiry required when selecting an option chain.
MIN_DAYS = 70

# Manually curated cash-dividend history per underlying: (Jalali ex-date, amount per share, in Rial).
IRAN_DIVIDENDS = {
    "شستا": [("1401/08/01", 135), ("1402/08/01", 188), ("1403/07/30", 150), ("1404/08/03", 190)],
    "شپنا": [("1401/04/29", 650), ("1402/04/30", 900), ("1403/05/08", 610), ("1404/04/30", 360)],
}

# English labels for display/reporting.
IRAN_LABELS_EN = {"شستا": "Shasta", "شپنا": "Shepna"}

# Contract-selection quality gate (see iran_option_pricing.data.select_by_spread_gate).
MAX_SPREAD_PCT = 30
"""Hard quality gate: a contract with a wider spread than this is never trusted
as "ground truth" market price, no matter how close to ATM or how many trades it has."""

MIN_TRADES = 5
"""Hard quality gate: a tight spread with almost no trades behind it (e.g. a single
resting quote nobody has hit) is not real price discovery."""

# Out-of-sample VRP calibration: +/- moneyness band around ATM used to pick calibration
# strikes. Deep ITM/OTM strikes have low Vega, so tiny price/quote noise there can produce
# a wildly unreliable implied volatility.
CALIB_MONEYNESS_BAND = 0.20
