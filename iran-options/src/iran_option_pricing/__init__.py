"""TSE Stock Option Pricing: Classic Black-Scholes vs Merton-Enhanced vs VRP-Adjusted.

Kept fully independent from the ``us_option_pricing`` package (../../us-options):
different data source (TSE Market Watch crawler instead of yfinance), different
calendar (Jalali), and an extra VRP-adjusted model not present in the US part.
"""

__version__ = "0.1.0"
