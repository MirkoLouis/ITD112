"""T10 chart 2 (Seaborn): health outcomes and out-of-pocket share over time.

Reads data/processed/panel_eap.csv and draws three small multiples with
sns.lineplot: the Philippines against the median and interquartile range
of the other East Asia and Pacific economies, 2000 to 2023, with the 2019
UHC Act and the 2020-2021 COVID-19 years marked. Saves
figures/py/02_line.png; the R twin is R/11_line.R.

Run from healthcare-case-study/ with .venv active:
    python python/viz/line.py
"""

import sys

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from plot_spec import (PROCESSED_DIR, add_caption, apply_theme, load_spec, reserve_label_margin,
                       save_figure)


def others_summary(panel: pd.DataFrame, column: str, focus: str) -> pd.DataFrame:
    """Per year: median and interquartile range of the column across the
    economies other than the focus one (missing values skipped; pandas'
    linear quantile is R's type 7)."""
    grouped = panel[panel["iso3"] != focus].groupby("year")[column]
    return pd.DataFrame({"median": grouped.median(), "q1": grouped.quantile(0.25),
                         "q3": grouped.quantile(0.75), "count": grouped.count()}).reset_index()


def draw_events(ax, events: list[dict], fill: str, edge: str) -> None:
    """Grey band for multi-year events, dashed line for single years, each
    labelled so it appears in the legend."""
    # Single-year events are lines, longer ones are bands
    for event in events:
        if event["start"] == event["end"]:
            ax.axvline(event["start"], color=edge, linestyle="--", linewidth=1, zorder=0,
                       label=event["label"])
        else:
            ax.axvspan(event["start"], event["end"], color=fill, linewidth=0, zorder=0,
                       label=event["label"])


def legend_order(chart: dict) -> list[str]:
    """Legend labels in R's order, which groups entries by scale: fills
    (band, then multi-year events), lines (median, Philippines), then
    dashed single-year events. Built from labels, not drawing positions."""
    spans = [e["label"] for e in chart["events"] if e["start"] != e["end"]]
    singles = [e["label"] for e in chart["events"] if e["start"] == e["end"]]
    return [chart["band_label"], *spans, chart["comparison_label"], chart["focus_label"], *singles]


def main() -> int:
    """Draw and save the three-panel line plot."""
    spec = load_spec()
    apply_theme(spec)
    colors, chart = spec["colors"], spec["charts"]["line"]
    panel = pd.read_csv(PROCESSED_DIR / "panel_eap.csv")
    philippines = panel[panel["iso3"] == chart["focus"]]

    figure = spec["figure"]
    fig, axes = plt.subplots(1, len(chart["panels"]), figsize=(figure["width_in"], figure["height_in"]),
                             layout="constrained")
    reserve_label_margin(fig, spec, bottom_fraction=0.14)  # bottom strip: 2-row legend over caption
    # One panel per indicator, each with its own y-axis
    for index, (ax, entry) in enumerate(zip(axes, chart["panels"])):
        column = entry["column"]
        summary = others_summary(panel, column, chart["focus"])
        draw_events(ax, chart["events"], chart["event_fill"], colors["text_secondary"])
        ax.fill_between(summary["year"], summary["q1"], summary["q3"], color=colors["comparison"],
                        alpha=colors["band_alpha"], linewidth=0, label=chart["band_label"])
        sns.lineplot(data=summary, x="year", y="median", color=colors["comparison"], ax=ax,
                     label=chart["comparison_label"], legend=False)
        sns.lineplot(data=philippines, x="year", y=column, color=colors["focus"], ax=ax,
                     label=chart["focus_label"], legend=False)
        ax.set(title=entry["label"], xlabel=chart["x_label"], ylabel=None, xticks=[2000, 2010, 2020])
        ax.title.set_fontsize(figure["base_font_size"])
        # Direct labels at the line ends, in the last panel only (margin reserved)
        if index == len(axes) - 1:
            for frame, y, text in ((summary, "median", chart["comparison_label"]),
                                   (philippines, column, chart["focus_label"])):
                last = frame.dropna(subset=[y]).iloc[-1]
                ax.annotate(text, (last["year"], last[y]), xytext=(4, 0), textcoords="offset points",
                            va="center", color=colors["text"])
        print(f"{column}: 2023 Philippines {philippines.loc[philippines['year'] == 2023, column].item():.2f}, "
              f"others median {summary.loc[summary['year'] == 2023, 'median'].item():.2f} "
              f"(n = {int(summary.loc[summary['year'] == 2023, 'count'].item())})")

    # Title on top; shared legend in the reserved bottom strip, just above the
    # caption (as in R). "outside" placement would ignore the reserved strip
    fig.suptitle(chart["title"], x=0.01, ha="left", fontsize=figure["base_font_size"] * 1.2)
    handles, labels = axes[0].get_legend_handles_labels()
    by_label = dict(zip(labels, handles))
    order = legend_order(chart)
    fig.legend([by_label[label] for label in order], order, loc="lower center",
               bbox_to_anchor=(0.5, 0.04), ncol=3, frameon=False)
    add_caption(fig, chart["caption"], spec)
    path = save_figure(fig, chart["file"], spec)
    print(f"Wrote {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
