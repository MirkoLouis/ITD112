"""T10 chart 1 (Seaborn): health spending per capita vs life expectancy.

Reads data/processed/xsec_eap.csv (latest value 2019-2023 per economy)
and draws sns.scatterplot on a log spending axis with a least-squares
trend of life expectancy on log10 spending. Labels the Philippines and
the economies furthest from the trend. Saves figures/py/01_scatter.png;
the R twin is R/10_scatter.R and uses the same rule and spec values.

Run from healthcare-case-study/ with .venv active:
    python python/viz/scatter.py
"""

import sys

import matplotlib.ticker as ticker
import numpy as np
import pandas as pd
import seaborn as sns

from plot_spec import (PROCESSED_DIR, apply_theme, dollar_label, load_spec, marker_area,
                       new_figure, save_figure)


def complete_points(xsec: pd.DataFrame, x: str, y: str) -> pd.DataFrame:
    """Economies that have both values, sorted by iso3."""
    return xsec.dropna(subset=[x, y]).sort_values("iso3", ignore_index=True)


def trend_residuals(points: pd.DataFrame, x: str, y: str) -> pd.Series:
    """Residuals of a least-squares fit of y on log10(x)."""
    slope, intercept = np.polyfit(np.log10(points[x]), points[y], 1)
    return points[y] - (intercept + slope * np.log10(points[x]))


def labelled_iso3(points: pd.DataFrame, residuals: pd.Series, always: list[str],
                  outliers: int) -> list[str]:
    """Always-labelled economies plus the n others with the largest
    absolute residual (ties broken by iso3, as in R)."""
    ranked = points.assign(abs_residual=residuals.abs())
    ranked = ranked[~ranked["iso3"].isin(always)]
    ranked = ranked.sort_values(["abs_residual", "iso3"], ascending=[False, True])
    return list(always) + ranked["iso3"].head(outliers).tolist()


def main() -> int:
    """Draw and save the scatterplot."""
    spec = load_spec()
    apply_theme(spec)
    colors, chart = spec["colors"], spec["charts"]["scatter"]
    x, y = chart["x_column"], chart["y_column"]

    points = complete_points(pd.read_csv(PROCESSED_DIR / "xsec_eap.csv"), x, y)
    labels = labelled_iso3(points, trend_residuals(points, x, y), chart["label"],
                           chart["label_outliers"])
    focus = points["iso3"].isin(chart["label"])

    fig, ax = new_figure(spec)
    # Trend first so the points sit on top; logx fits y on log(x), the same line as log10
    legend = chart["legend"]
    sns.regplot(data=points, x=x, y=y, logx=True, scatter=False, ci=None, ax=ax,
                color=colors["text_secondary"], label=legend["trend"],
                line_kws={"linewidth": spec["figure"]["line_width_pt"]})
    sns.scatterplot(data=points[focus], x=x, y=y, color=colors["focus"], s=marker_area(spec),
                    edgecolor="none", ax=ax, label=legend["focus"])
    sns.scatterplot(data=points[~focus], x=x, y=y, color=colors["context"], s=marker_area(spec),
                    edgecolor="none", ax=ax, label=legend["context"])
    # Country names next to the labelled points, in text colour
    for row in points[points["iso3"].isin(labels)].itertuples():
        ax.annotate(row.country, (getattr(row, x), getattr(row, y)), xytext=(6, 0),
                    textcoords="offset points", va="center", color=colors["text"])

    ax.set_xscale("log")
    ax.xaxis.set_major_locator(ticker.FixedLocator(chart["x_breaks"]))
    ax.xaxis.set_major_formatter(ticker.FuncFormatter(lambda value, _: dollar_label(value)))
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.set(xlabel=chart["x_label"], ylabel=chart["y_label"])
    ax.set_title(chart["title"], loc="left")
    # Legend below the plot, as theme_spec places it in R
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, frameon=False)
    # Caption at ggplot2's caption size (0.8 x base); wraps because DejaVu Sans is wider
    fig.text(0.01, 0.01, chart["caption"], color=colors["text_secondary"], ha="left", wrap=True,
             fontsize=spec["figure"]["base_font_size"] * 0.8)
    fig.get_layout_engine().set(rect=(0, 0.075, 1, 0.925))  # room for a two-line caption

    path = save_figure(fig, chart["file"], spec)
    print(f"Wrote {path.name}: {len(points)} economies; labelled {', '.join(labels)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
