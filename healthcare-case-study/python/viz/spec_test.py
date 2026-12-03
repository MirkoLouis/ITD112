"""T03 test plot (Python): proves the Seaborn side reads config/plot_spec.yaml.

Draws the Philippines' life expectancy against the East Asia and Pacific
median with an interquartile band, using only spec values (colours,
labels, size, dpi), and saves figures/py/00_spec_test.png. The R twin is
R/00_spec_test.R.

Run from healthcare-case-study/ with .venv active:
    python python/viz/spec_test.py
"""

import sys

import pandas as pd
import seaborn as sns

from plot_spec import (PROCESSED_DIR, apply_theme, load_spec, new_figure, reserve_label_margin,
                       save_figure)


def regional_summary(panel: pd.DataFrame, column: str) -> pd.DataFrame:
    """Median and interquartile range of a column across economies, per year."""
    grouped = panel.groupby("year")[column]
    return pd.DataFrame({"median": grouped.median(), "q1": grouped.quantile(0.25),
                         "q3": grouped.quantile(0.75)}).reset_index()


def main() -> int:
    """Draw and save the test plot."""
    spec = load_spec()
    apply_theme(spec)
    colors, test = spec["colors"], spec["spec_test"]
    line = spec["charts"]["line"]

    panel = pd.read_csv(PROCESSED_DIR / "panel_eap.csv")
    summary = regional_summary(panel, test["column"])
    philippines = panel[panel["iso3"] == "PHL"]

    fig, ax = new_figure(spec)
    reserve_label_margin(fig, spec)
    ax.fill_between(summary["year"], summary["q1"], summary["q3"], color=colors["comparison"],
                    alpha=colors["band_alpha"], linewidth=0, label=line["band_label"])
    sns.lineplot(data=summary, x="year", y="median", color=colors["comparison"], ax=ax,
                 label=line["comparison_label"])
    sns.lineplot(data=philippines, x="year", y=test["column"], color=colors["focus"], ax=ax,
                 label=line["focus_label"])
    # Direct labels at the line ends, in text colour (identity never by colour alone)
    for frame, y, text in ((summary, "median", line["comparison_label"]),
                           (philippines, test["column"], line["focus_label"])):
        last = frame.dropna(subset=[y]).iloc[-1]
        ax.annotate(text, (last["year"], last[y]), xytext=(4, 0), textcoords="offset points",
                    va="center", color=colors["text"])
    ax.set(xlabel=line["x_label"], ylabel=test["y_label"])
    # Left-aligned like ggplot2's default, so a long title runs right into the label margin
    ax.set_title(test["title"], loc="left")
    # Legend below the plot, as in the R version (theme_spec puts it at the bottom)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, frameon=False)
    path = save_figure(fig, test["file"], spec)
    print(f"Wrote {path.relative_to(PROCESSED_DIR.parents[1])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
