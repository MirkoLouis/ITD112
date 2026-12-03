"""T10 chart 3 (Seaborn): Spearman correlation of the 13 indicators.

Reads data/processed/xsec_eap.csv (latest value 2019-2023 per economy),
computes the Spearman rank correlation of every pair of indicators over
the economies with both values, and draws the lower triangle with
sns.heatmap on the diverging scale centred on 0. Saves
figures/py/03_heatmap.png; the R twin is R/12_heatmap.R.

Run from healthcare-case-study/ with .venv active:
    python python/viz/heatmap.py
"""

import sys

import numpy as np
import pandas as pd
import seaborn as sns

from plot_spec import PROCESSED_DIR, add_caption, apply_theme, diverging_cmap, load_spec, new_figure, save_figure


def spearman_matrix(xsec: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Spearman correlation of each pair of columns, ranked over the rows
    where both are present (R: cor(use = "pairwise.complete.obs"))."""
    return xsec[columns].corr(method="spearman")


def pair_counts(xsec: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Number of rows with both values, for each pair of columns."""
    present = xsec[columns].notna().astype(int)
    return present.T @ present


def lower_triangle(matrix: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """The matrix without its empty first row and last column, and a mask
    that hides the diagonal and everything above it (each pair once)."""
    trimmed = matrix.iloc[1:, :-1]
    mask = np.triu(np.ones(trimmed.shape, dtype=bool), k=1)
    return trimmed, mask


def main() -> int:
    """Draw and save the correlation heatmap."""
    # Spec entries: colours, chart settings, indicator display names
    spec = load_spec()
    apply_theme(spec)
    colors, chart, labels = spec["colors"], spec["charts"]["heatmap"], spec["indicator_labels"]
    columns = list(labels)
    xsec = pd.read_csv(PROCESSED_DIR / "xsec_eap.csv")

    # Correlations and pair counts, trimmed to the lower triangle
    matrix = spearman_matrix(xsec, columns).rename(index=labels, columns=labels)
    trimmed, mask = lower_triangle(matrix)
    counts, _ = lower_triangle(pair_counts(xsec, columns))
    shown_counts = counts.to_numpy()[~mask]
    shown_values = trimmed.to_numpy()[~mask]

    # Cells with value labels, diverging colours centred on 0, colour bar on the right
    fig, ax = new_figure(spec)
    low, high = chart["limits"]
    # Thin surface-coloured gaps between cells; text colour on every cell
    sns.heatmap(trimmed, mask=mask, cmap=diverging_cmap(spec), vmin=low, vmax=high,
                center=spec["colors"]["diverging"]["center"], annot=True,
                fmt=f".{chart['annotate_decimals']}f", linewidths=1, linecolor=colors["surface"],
                annot_kws={"fontsize": spec["figure"]["base_font_size"] * 0.75, "color": colors["text"]},
                cbar_kws={"ticks": [-1, -0.5, 0, 0.5, 1], "shrink": 0.7}, ax=ax)
    ax.grid(False)
    ax.set(xlabel=chart["x_label"], ylabel=chart["y_label"])
    ax.set_title(chart["title"], loc="left")
    # Axis text at ggplot2's size (0.8 x base), no tick marks, as in R
    tick_size = spec["figure"]["base_font_size"] * 0.8
    ax.tick_params(axis="x", labelrotation=45, length=0, labelsize=tick_size)
    ax.tick_params(axis="y", labelrotation=0, length=0, labelsize=tick_size)
    # Colour bar titled on top and shortened (shrink) so the title clears the
    # chart title, like ggplot2's colourbar guide
    colorbar = ax.collections[0].colorbar
    colorbar.ax.set_title(chart["legend_title"], loc="left", fontsize=spec["figure"]["base_font_size"])
    colorbar.ax.tick_params(length=0, labelsize=tick_size)
    colorbar.outline.set_visible(False)
    # Rotated x labels end at their tick, as hjust = 1 does in R
    for tick in ax.get_xticklabels():
        tick.set_horizontalalignment("right")
        tick.set_rotation_mode("anchor")
    # Room for the caption below and the colour bar title on the right (it is
    # wider than the bar, and constrained layout does not count it)
    fig.get_layout_engine().set(rect=(0, 0.05, 0.95, 0.95))
    add_caption(fig, chart["caption"], spec)

    # Save, then report what was drawn (the R twin prints the same line)
    path = save_figure(fig, chart["file"], spec)
    print(f"Wrote {path.name}: {len(shown_values)} pairs, n = {shown_counts.min()} to {shown_counts.max()}, "
          f"correlation {shown_values.min():.2f} to {shown_values.max():.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
