"""Draw the README charts from outputs/*.csv into reports/figures/*.png.

    python make_charts.py        (run_pipeline.py calls this automatically)
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).parent
OUT = ROOT / "outputs"
FIG = ROOT / "reports" / "figures"

# Palette (validated reference palette) ---------------------------------------
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
BLUE = "#2a78d6"
ORANGE = "#eb6834"
CRITICAL = "#d03b3b"
SEQ_BLUE = ["#f0efec", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

plt.rcParams.update({
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "font.family": ["Segoe UI", "DejaVu Sans"],
    "font.size": 10,
    "text.color": INK,
    "axes.labelcolor": INK_2,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 0.8,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 30,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.grid": False,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "legend.frameon": False,
})


def _save(fig, name: str) -> None:
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=160)
    plt.close(fig)


def subtitle(ax, text: str) -> None:
    ax.text(0, 1.025, text, transform=ax.transAxes, color=INK_2, fontsize=9.5, va="bottom")


# 1. Monthly GMV -----------------------------------------------------------------
def monthly_gmv() -> None:
    df = pd.read_csv(OUT / "monthly_kpis.csv", parse_dates=["purchase_month"])
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(df["purchase_month"], df["gmv"] / 1e6, color=BLUE, lw=2)
    ax.scatter(df["purchase_month"], df["gmv"] / 1e6, color=BLUE, s=18, zorder=3,
               edgecolor=SURFACE, linewidth=1.5)
    peak = df.loc[df["gmv"].idxmax()]
    ax.annotate(f"Nov 2017 (Black Friday)\nR$ {peak.gmv / 1e6:.2f}M", (peak.purchase_month, peak.gmv / 1e6),
                xytext=(-140, -6), textcoords="offset points", color=INK_2, fontsize=9, va="top")
    ax.set_ylabel("GMV (R$ millions)")
    ax.yaxis.grid(True)
    ax.set_ylim(0, df["gmv"].max() / 1e6 * 1.12)
    ax.set_title("Monthly GMV grew ~8x through 2017, then plateaued near R$1.1M in 2018")
    subtitle(ax, "Valid purchases (excl. canceled/unavailable), Jan 2017 - Aug 2018")
    _save(fig, "01_monthly_gmv.png")


# 2. Cohort retention heatmap ------------------------------------------------------
def cohort_heatmap() -> None:
    df = pd.read_csv(OUT / "cohort_retention.csv", parse_dates=["cohort_month"])
    df = df[(df.month_number >= 1) & (df.month_number <= 12)]
    pivot = df.pivot(index="cohort_month", columns="month_number", values="retention_rate") * 100
    sizes = df.groupby("cohort_month")["cohort_customers"].first()

    cmap = LinearSegmentedColormap.from_list("seq", SEQ_BLUE)
    cmap.set_bad(SURFACE)
    fig, ax = plt.subplots(figsize=(10, 7))
    data = np.ma.masked_invalid(pivot.values)
    im = ax.imshow(data, cmap=cmap, aspect="auto", vmin=0, vmax=0.8)
    for (i, j), v in np.ndenumerate(pivot.values):
        if not np.isnan(v):
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                    color="#ffffff" if v > 0.5 else INK)
    ax.set_xticks(range(pivot.shape[1]), [f"M{c}" for c in pivot.columns])
    ax.set_yticks(range(pivot.shape[0]),
                  [f"{d:%b %Y}  (n={sizes[d]:,})" for d in pivot.index], fontsize=8.5)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.set_label("% of cohort purchasing in month", color=INK_2)
    cb.outline.set_visible(False)
    ax.set_title("Fewer than 1 in 100 customers buys again in any later month")
    subtitle(ax, "Monthly retention (%) by first-purchase cohort. Blank = month not yet observable.")
    _save(fig, "02_cohort_retention_heatmap.png")


# 3. Review score by delivery timeliness ---------------------------------------------
def review_by_delivery() -> None:
    df = pd.read_csv(OUT / "review_by_delivery.csv")
    labels = df["delivery_bucket"].str[3:]
    late = df["delivery_bucket"].str.contains("late")
    fig, ax = plt.subplots(figsize=(9, 4.2))
    bars = ax.bar(labels, df["avg_review_score"], width=0.6,
                  color=np.where(late, CRITICAL, BLUE), edgecolor=SURFACE, linewidth=2)
    for b, v, share in zip(bars, df["avg_review_score"], df["share_of_orders"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.06, f"{v:.2f}", ha="center",
                color=INK, fontweight="bold")
        ax.text(b.get_x() + b.get_width() / 2, 0.12, f"{share:.1%}\nof orders", ha="center",
                color="#ffffff", fontsize=8)
    ax.set_ylim(0, 5)
    ax.set_ylabel("Average review score (1-5)")
    ax.yaxis.grid(True)
    ax.set_axisbelow(True)
    ax.set_title("A late delivery drops the average review from 4.3 to 1.7 stars")
    subtitle(ax, "Delivered orders by actual vs. estimated delivery date. Red = late.")
    _save(fig, "03_review_by_delivery.png")


# 4. 180-day return rate by first-order delivery, with 95% CI -------------------------
def return_by_delivery() -> None:
    df = pd.read_csv(OUT / "repeat_by_first_experience.csv")
    df = df[df.dimension == "delivery_vs_estimate"].reset_index(drop=True)
    labels = df["bucket"].str[3:]
    y = df["return_rate_180d"] * 100
    err = np.vstack([y - df["ci95_low"] * 100, df["ci95_high"] * 100 - y])
    colors = [CRITICAL if "late" in b else BLUE for b in df["bucket"]]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for i in range(len(df)):
        ax.errorbar(i, y[i], yerr=err[:, [i]], fmt="o", color=colors[i], ms=9,
                    mec=SURFACE, mew=2, elinewidth=2, capsize=0)
        ax.text(i + 0.08, y[i], f"{y[i]:.2f}%  (n={df.customers[i]:,})", va="center",
                color=INK_2, fontsize=9)
    ax.set_xticks(range(len(df)), labels)
    ax.set_xlim(-0.4, len(df) - 0.2)
    ax.set_ylim(0, df["ci95_high"].max() * 100 * 1.12)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=1))
    ax.yaxis.grid(True)
    ax.set_ylabel("Returned within 180 days")
    ax.set_title("Late first deliveries return less, but the gap is small and uncertain")
    subtitle(ax, "180-day return rate by first-order delivery vs. estimate. Bars = 95% Wilson CI.")
    _save(fig, "04_return_rate_by_first_delivery.png")


# 5. RFM: share of customers vs share of GMV ------------------------------------------
def rfm_segments() -> None:
    df = pd.read_csv(OUT / "rfm_segments.csv").sort_values("share_of_gmv")
    y = np.arange(len(df))
    h = 0.38
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.barh(y + h / 2, df["share_of_customers"] * 100, h, color=BLUE, label="Share of customers",
            edgecolor=SURFACE, linewidth=1)
    ax.barh(y - h / 2, df["share_of_gmv"] * 100, h, color=ORANGE, label="Share of GMV",
            edgecolor=SURFACE, linewidth=1)
    for yi, c, g in zip(y, df["share_of_customers"] * 100, df["share_of_gmv"] * 100):
        ax.text(c + 0.4, yi + h / 2, f"{c:.1f}%", va="center", fontsize=8, color=INK_2)
        ax.text(g + 0.4, yi - h / 2, f"{g:.1f}%", va="center", fontsize=8, color=INK_2)
    ax.set_yticks(y, df["segment"])
    ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
    ax.xaxis.grid(True)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right")
    ax.set_title("Two one-time, high-value segments hold 56% of GMV")
    subtitle(ax, "RFM segments: share of customers vs. share of GMV (Jan 2017 - Aug 2018)")
    _save(fig, "05_rfm_segments.png")


# 6. Fulfilment funnel -------------------------------------------------------------------
def funnel() -> None:
    df = pd.read_csv(OUT / "funnel.csv")
    fig, ax = plt.subplots(figsize=(9, 3.6))
    y = np.arange(len(df))[::-1]
    ax.barh(y, df["orders"], color=BLUE, height=0.62, edgecolor=SURFACE, linewidth=2)
    for yi, n, p in zip(y, df["orders"], df["pct_of_placed"]):
        ax.text(n + 800, yi, f"{n:,}  ({p:.1%})", va="center", color=INK, fontsize=9)
    ax.set_yticks(y, df["stage"])
    ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.set_xlim(0, df["orders"].max() * 1.22)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v / 1000:.0f}K"))
    ax.set_title("97% of orders are delivered, but 1 in 15 deliveries is late")
    subtitle(ax, "Orders reaching each fulfilment stage (share of placed)")
    _save(fig, "06_fulfilment_funnel.png")


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    for fn in (monthly_gmv, cohort_heatmap, review_by_delivery, return_by_delivery,
               rfm_segments, funnel):
        fn()
    print(f"  drew 6 charts -> {FIG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
