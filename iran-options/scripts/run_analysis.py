#!/usr/bin/env python3
"""CLI entrypoint: run the TSE (Shasta/Shepna) Plain vs Enhanced vs VRP-adjusted
option pricing comparison and save plots."""

import argparse
import sys
import warnings
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from iran_option_pricing.pipeline import run_all  # noqa: E402
from iran_option_pricing.visualize import plot_all  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir", default="output", help="Directory to save generated plots (default: output)"
    )
    parser.add_argument("--no-plots", action="store_true", help="Skip generating/saving plots")
    args = parser.parse_args()

    warnings.filterwarnings("ignore")
    np.random.seed(42)

    df = run_all()
    if df.empty:
        print("No results were produced (market data unavailable, e.g. market closed). Exiting.")
        sys.exit(1)

    cols = [
        "Asset", "S", "K", "Moneyness", "Trades", "Spread%", "Market",
        "Plain", "ErrPlain", "Enhanced", "ErrEnhanced", "VRP_Price", "ErrVRP",
        "VRP_Multiplier", "VRP_NStrikes", "VRP_Reliable", "MarketIV",
    ]
    print("\n" + df[cols].to_string(index=False))

    if not args.no_plots:
        plot_all(df, output_dir=args.output_dir)
        print(f"\nPlots saved to: {args.output_dir}/")


if __name__ == "__main__":
    main()
