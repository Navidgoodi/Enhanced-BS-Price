"""Static configuration and constants for the SPX/NDX pricing pipeline."""

# Candidate tickers per asset, tried in order until one exposes an option chain.
US_ASSET_CANDIDATES = {"SPX": ["^SPX", "SPX"], "NDX": ["^NDX", "NDX"]}

# Underlying history ticker used to estimate volatility for each asset.
US_HISTORY_SYMBOL = {"SPX": "^GSPC", "NDX": "^NDX"}

# Liquid ETF proxy used to estimate the dividend schedule for each index.
US_DIV_PROXY = {"SPX": "SPY", "NDX": "QQQ"}

# Fallback continuous dividend yield if no better estimate is available.
US_DEFAULT_Q = {"^SPX": 0.013, "SPX": 0.013, "^NDX": 0.007, "NDX": 0.007}

# Tickers used to interpolate a simple risk-free rate curve (maturity in years -> ticker).
YIELD_CURVE_TICKERS = {0.25: "^IRX", 5.0: "^FVX", 10.0: "^TNX", 30.0: "^TYX"}

# Flat risk-free rate used by the "Plain" classic Black-Scholes model.
FLAT_RATE_US = 0.045

# Minimum number of calendar days to expiry required when selecting an option chain.
MIN_DAYS_US = 60

# Contract-selection quality gate (see us_option_pricing.data.select_by_spread_gate).
MAX_SPREAD_PCT = 30
MIN_TRADES = 5
