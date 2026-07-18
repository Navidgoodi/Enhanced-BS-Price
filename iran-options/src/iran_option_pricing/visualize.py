"""Plot generation for the Plain / Enhanced / VRP-adjusted comparison results."""

import os

import matplotlib.pyplot as plt
import numpy as np

from .pricing import classic_black_scholes, merton_bsm_price


def plot_error_comparison(df, output_dir="."):
    if df.empty:
        return
    x = np.arange(len(df))
    w = 0.25
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(x - w, df["ErrPlain"], w, label="Plain (classic BS)")
    ax.bar(x, df["ErrEnhanced"], w, label="Enhanced (Merton+FIGARCH)")
    ax.bar(x + w, df["ErrVRP"], w, label="VRP-adjusted (out-of-sample)")
    ax.set_xticks(x)
    ax.set_xticklabels(df["Asset"])
    ax.set_ylabel("Absolute error vs market price (%)")
    ax.set_title("TSE Options: Pricing Error by Model")
    ax.legend()
    ax.grid(True, alpha=0.3, axis="y")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Iran_Error_Comparison.png"), dpi=300)
    plt.show()


def plot_price_decay(df, output_dir="."):
    """Price decay as time-to-expiry shrinks toward zero, holding S fixed at today's spot.

    Re-prices using the exact S/K/r/q/sigma each model actually used (stored as raw
    fields), so this is not a re-fit -- just the same three pricing functions evaluated
    over a range of tau.
    """
    if df.empty:
        return
    fig, axes = plt.subplots(1, len(df), figsize=(7 * len(df), 5), squeeze=False)
    axes = axes[0]
    for ax, (_, row) in zip(axes, df.iterrows()):
        S, K, Tc, r, q = row["_S_raw"], row["_K_raw"], row["_Tc_raw"], row["_r_raw"], row["_q_raw"]
        sig_plain, sig_enh, sig_vrp = row["_SigmaPlain_raw"], row["_SigmaEnhanced_raw"], row["_SigmaVRP_raw"]

        tau_days = np.linspace(Tc * 365, 0.5, 200)
        tau_years = tau_days / 365.0

        price_plain_curve = [classic_black_scholes(S, K, t, r, sig_plain) for t in tau_years]
        price_enh_curve = [merton_bsm_price(S, K, t, t, r, q, sig_enh) for t in tau_years]
        ax.plot(tau_days, price_plain_curve, label="Plain (classic BS)", color="#4472C4")
        ax.plot(tau_days, price_enh_curve, label="Enhanced (Merton+FIGARCH)", color="#ED7D31")

        if not np.isnan(sig_vrp):
            price_vrp_curve = [merton_bsm_price(S, K, t, t, r, q, sig_vrp) for t in tau_years]
            ax.plot(tau_days, price_vrp_curve, label="VRP-adjusted", color="#548235")

        ax.scatter([Tc * 365], [row["_Market_raw"]], color="black", zorder=5, s=45, label="Market (today)")
        ax.axvline(0, color="gray", linewidth=0.8, linestyle=":")
        ax.invert_xaxis()  # time flows left-to-right toward expiry (right = expiry)
        ax.set_xlabel("Days to expiry")
        ax.set_ylabel("Option price")
        ax.set_title(f"{row['Asset']}  (K={K:,.0f}, K/S={K / S:.3f})")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Iran_PriceDecay_ByModel.png"), dpi=300)
    plt.show()


def plot_price_vs_spot(df, output_dir="."):
    """Price sensitivity to the spot price, holding time-to-expiry fixed at today's Tc."""
    if df.empty:
        return
    fig, axes = plt.subplots(1, len(df), figsize=(7 * len(df), 5), squeeze=False)
    axes = axes[0]
    for ax, (_, row) in zip(axes, df.iterrows()):
        S, K, Tc, r, q = row["_S_raw"], row["_K_raw"], row["_Tc_raw"], row["_r_raw"], row["_q_raw"]
        sig_plain, sig_enh, sig_vrp = row["_SigmaPlain_raw"], row["_SigmaEnhanced_raw"], row["_SigmaVRP_raw"]

        S_range = np.linspace(0.7 * S, 1.3 * S, 200)

        price_plain_curve = [classic_black_scholes(s, K, Tc, r, sig_plain) for s in S_range]
        price_enh_curve = [merton_bsm_price(s, K, Tc, Tc, r, q, sig_enh) for s in S_range]
        ax.plot(S_range, price_plain_curve, label="Plain (classic BS)", color="#4472C4")
        ax.plot(S_range, price_enh_curve, label="Enhanced (Merton+FIGARCH)", color="#ED7D31")

        if not np.isnan(sig_vrp):
            price_vrp_curve = [merton_bsm_price(s, K, Tc, Tc, r, q, sig_vrp) for s in S_range]
            ax.plot(S_range, price_vrp_curve, label="VRP-adjusted", color="#548235")

        ax.scatter([S], [row["_Market_raw"]], color="black", zorder=5, s=45, label="Market (today)")
        ax.axvline(S, color="gray", linewidth=0.8, linestyle=":", label="Current spot")
        ax.axvline(K, color="red", linewidth=0.8, linestyle=":", label="Strike")
        ax.set_xlabel("Spot price")
        ax.set_ylabel("Option price")
        ax.set_title(f"{row['Asset']}  (Tc={Tc * 365:.0f}d remaining)")
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "Iran_PriceVsSpot_ByModel.png"), dpi=300)
    plt.show()


def plot_all(df, output_dir="."):
    os.makedirs(output_dir, exist_ok=True)
    plot_error_comparison(df, output_dir)
    plot_price_decay(df, output_dir)
    plot_price_vs_spot(df, output_dir)
