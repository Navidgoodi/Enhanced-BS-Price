"""Plot generation for the Plain-vs-Enhanced comparison results."""

import os

import matplotlib.pyplot as plt
import numpy as np

from .pricing import classic_black_scholes, merton_bsm_price


def plot_price_comparison(df, output_dir="."):
    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(df))
    w = 0.25
    ax.bar(x - w, df["Market"], w, label="Market")
    ax.bar(x, df["Plain"], w, label="Plain (classic BS)")
    ax.bar(x + w, df["Enhanced"], w, label="Enhanced (Merton+FIGARCH)")
    ax.set_xticks(x)
    ax.set_xticklabels(df["Asset"])
    ax.set_ylabel("Option price")
    ax.set_title("Market vs Plain vs Enhanced")
    ax.legend()
    ax.grid(True, alpha=0.3, axis="y")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "US_PriceComparison.png"), dpi=300)
    plt.show()


def plot_error_comparison(df, output_dir="."):
    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(df))
    w = 0.35
    ax.bar(x - w / 2, df["ErrPlain"], w, label="Plain error")
    ax.bar(x + w / 2, df["ErrEnhanced"], w, label="Enhanced error")
    ax.set_xticks(x)
    ax.set_xticklabels(df["Asset"])
    ax.set_ylabel("Absolute error vs market price (%)")
    ax.set_title("Pricing Error: Plain vs Enhanced")
    ax.legend()
    ax.grid(True, alpha=0.3, axis="y")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "US_ErrorComparison.png"), dpi=300)
    plt.show()


def plot_vol_comparison(df, output_dir="."):
    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(df))
    w = 0.3
    ax.bar(x - w, df["SigmaPlain"], w, label="Sigma Plain (30d historical)")
    ax.bar(x, df["SigmaEnhanced"], w, label="Sigma Enhanced (FIGARCH)")
    ax.bar(x + w, df["MarketIV"], w, label="Market IV (diagnostic)")
    ax.set_xticks(x)
    ax.set_xticklabels(df["Asset"])
    ax.set_ylabel("Annualized volatility (%)")
    ax.set_title("Volatility Estimates vs Market-Implied Volatility")
    ax.legend()
    ax.grid(True, alpha=0.3, axis="y")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "US_VolComparison.png"), dpi=300)
    plt.show()


def plot_price_decay(df, output_dir="."):
    fig, axes = plt.subplots(1, len(df), figsize=(7 * len(df), 5), squeeze=False)
    axes = axes[0]
    for ax, (_, row) in zip(axes, df.iterrows()):
        S, K, Tc, r, q = row["S"], row["K"], row["Tc"], row["r"], row["q"]
        sig_plain, sig_enh = row["_sigma_plain_raw"], row["_sigma_enh_raw"]
        tau_days = np.linspace(Tc * 365, 0.5, 200)
        tau_years = tau_days / 365.0
        price_plain_curve = [classic_black_scholes(S, K, t, r, sig_plain) for t in tau_years]
        price_enh_curve = [merton_bsm_price(S, K, t, t, r, q, sig_enh) for t in tau_years]
        ax.plot(tau_days, price_plain_curve, label="Plain (classic BS)", color="#4472C4")
        ax.plot(tau_days, price_enh_curve, label="Enhanced (Merton+FIGARCH)", color="#ED7D31")
        ax.scatter([Tc * 365], [row["Market"]], color="black", zorder=5, s=45, label="Market (today)")
        ax.axvline(0, color="gray", linewidth=0.8, linestyle=":")
        ax.invert_xaxis()
        ax.set_xlabel("Days to expiry")
        ax.set_ylabel("Option price")
        ax.set_title(f"{row['Asset']}  (K={K:,.0f}, K/S={K / S:.3f})")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "US_PriceDecay.png"), dpi=300)
    plt.show()


def plot_price_vs_spot(df, output_dir="."):
    fig, axes = plt.subplots(1, len(df), figsize=(7 * len(df), 5), squeeze=False)
    axes = axes[0]
    for ax, (_, row) in zip(axes, df.iterrows()):
        S, K, Tc, r, q = row["S"], row["K"], row["Tc"], row["r"], row["q"]
        sig_plain, sig_enh = row["_sigma_plain_raw"], row["_sigma_enh_raw"]
        S_range = np.linspace(0.7 * S, 1.3 * S, 200)
        price_plain_curve = [classic_black_scholes(s, K, Tc, r, sig_plain) for s in S_range]
        price_enh_curve = [merton_bsm_price(s, K, Tc, Tc, r, q, sig_enh) for s in S_range]
        ax.plot(S_range, price_plain_curve, label="Plain (classic BS)", color="#4472C4")
        ax.plot(S_range, price_enh_curve, label="Enhanced (Merton+FIGARCH)", color="#ED7D31")
        ax.scatter([S], [row["Market"]], color="black", zorder=5, s=45, label="Market (today)")
        ax.axvline(S, color="gray", linewidth=0.8, linestyle=":", label="Current spot")
        ax.axvline(K, color="red", linewidth=0.8, linestyle=":", label="Strike")
        ax.set_xlabel("Spot price")
        ax.set_ylabel("Option price")
        ax.set_title(f"{row['Asset']}  (Tc={Tc * 365:.0f}d remaining)")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "US_PriceVsSpot.png"), dpi=300)
    plt.show()


def plot_all(df, output_dir="."):
    os.makedirs(output_dir, exist_ok=True)
    plot_price_comparison(df, output_dir)
    plot_error_comparison(df, output_dir)
    plot_vol_comparison(df, output_dir)
    plot_price_decay(df, output_dir)
    plot_price_vs_spot(df, output_dir)
