"""T10 chart 4 (Seaborn): hierarchical clustering of the economies.

Reads data/processed/cluster_matrix.csv (17 economies by 13 indicators,
already z-scored) and draws sns.clustermap with Euclidean distance and
Ward linkage on rows and columns, no further scaling. The row tree is
cut into the spec's number of groups, shown as a coloured strip with a
legend. Saves figures/py/04_clustermap.png; the R twin is
R/13_clustermap.R.

Run from healthcare-case-study/ with .venv active:
    python python/viz/clustermap.py
"""

import sys

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from matplotlib.patches import Patch
from scipy.cluster.hierarchy import fcluster, linkage

from plot_spec import PROCESSED_DIR, add_caption, apply_theme, diverging_cmap, load_spec, save_figure

DESCRIPTIVE_COLUMNS = ["country", "region", "income_group"]  # kept out of the clustering


def feature_matrix(cluster: pd.DataFrame) -> pd.DataFrame:
    """Economies (iso3 index) by indicator z-scores."""
    return cluster.set_index("iso3").drop(columns=DESCRIPTIVE_COLUMNS)


def column_label(column: str, labels: dict, suffix: str) -> str:
    """Display name of a matrix column; log10 copies get the suffix."""
    # A *_log10 column is labelled as its raw indicator plus the suffix
    if column.endswith("_log10"):
        return labels[column.removesuffix("_log10")] + suffix
    return labels[column]


def check_no_scaling(clustering: dict) -> None:
    """Stop unless the spec says the input is already z-scored and gets
    no further scaling (z_score and standard_scale stay None below)."""
    # Any other setting would need code this script does not have
    if clustering["input"] != "z_scored" or clustering["scaling"] != "none":
        raise ValueError("clustermap.py expects z-scored input and scaling: none in the clustering spec")


def cluster_linkage(matrix: pd.DataFrame, clustering: dict):
    """Linkage of the rows with the spec's distance and Python method
    (Ward on Euclidean distances; R: hclust "ward.D2" on dist())."""
    return linkage(matrix.to_numpy(), method=clustering["python_method"], metric=clustering["distance"])


def numbered_groups(matrix: pd.DataFrame, row_linkage, groups: int, order_column: str) -> pd.Series:
    """Cut the row tree into groups and number them by the mean of
    order_column, highest first, so the numbers never depend on how a
    library orders the leaves."""
    raw = pd.Series(fcluster(row_linkage, groups, criterion="maxclust"), index=matrix.index)
    ranking = matrix[order_column].groupby(raw).mean().sort_values(ascending=False)
    renumber = {cluster: number for number, cluster in enumerate(ranking.index, start=1)}
    return raw.map(renumber)


def main() -> int:
    """Draw and save the cluster map."""
    # Spec entries: colours, chart and clustering settings, display names
    spec = load_spec()
    apply_theme(spec)
    colors, chart, figure = spec["colors"], spec["charts"]["clustermap"], spec["figure"]
    cluster = pd.read_csv(PROCESSED_DIR / "cluster_matrix.csv")
    matrix = feature_matrix(cluster)
    check_no_scaling(spec["clustering"])

    # Trees for rows and columns, and the numbered row groups
    row_linkage = cluster_linkage(matrix, spec["clustering"])
    column_linkage = cluster_linkage(matrix.T, spec["clustering"])
    groups = numbered_groups(matrix, row_linkage, chart["groups"], chart["group_order_column"])
    group_names = [f"Group {number}" for number in range(1, chart["groups"] + 1)]
    group_colors = groups.map(lambda number: chart["group_colors"][number - 1])

    # Display names: country names on rows, indicator names on columns
    countries = cluster.set_index("iso3")["country"]
    shown = matrix.rename(index=countries,
                          columns=lambda c: column_label(c, spec["indicator_labels"], chart["log10_suffix"]))
    group_colors.index = shown.index
    group_colors.name = chart["group_legend_title"]

    # Clustered heatmap with the precomputed trees (no further scaling)
    low, high = chart["limits"]
    grid = sns.clustermap(shown, row_linkage=row_linkage, col_linkage=column_linkage, row_colors=group_colors,
                          cmap=diverging_cmap(spec), vmin=low, vmax=high, center=colors["diverging"]["center"],
                          z_score=None, standard_scale=None, linewidths=0.5, linecolor=colors["surface"],
                          figsize=(figure["width_in"], figure["height_in"]), dendrogram_ratio=(0.12, 0.12),
                          colors_ratio=0.02, cbar_kws={"ticks": [-3, -2, -1, 0, 1, 2, 3]})
    fig = grid.figure
    # Fixed layout: trees and cells on the left, names in the middle, colour
    # bar and group legend on the right, caption strip at the bottom
    grid.gs.update(left=0.01, right=0.72, top=0.9, bottom=0.42)
    grid.ax_cbar.set_position((0.88, 0.62, 0.018, 0.25))
    for ax in (grid.ax_heatmap, grid.ax_row_colors, grid.ax_cbar):
        ax.grid(False)  # the theme's grid would cross the cells
    tick_size = figure["base_font_size"] * 0.8
    heat = grid.ax_heatmap
    heat.set(xlabel=chart["x_label"], ylabel=chart["y_label"])
    heat.tick_params(axis="both", length=0, labelsize=tick_size)
    heat.tick_params(axis="x", labelrotation=45)
    # Rotated x labels end at their tick, as angle_col = 45 does in R
    for tick in heat.get_xticklabels():
        tick.set_horizontalalignment("right")
        tick.set_rotation_mode("anchor")
    grid.ax_row_colors.set_xticks([])  # the legend names the strip
    grid.ax_cbar.set_title(chart["legend_title"], loc="left", fontsize=figure["base_font_size"])
    grid.ax_cbar.tick_params(length=0, labelsize=tick_size)

    # One legend entry per group colour (the strip has no labels of its own)
    handles = [Patch(color=color, label=name) for color, name in zip(chart["group_colors"], group_names)]
    fig.legend(handles=handles, title=chart["group_legend_title"], loc="upper left", bbox_to_anchor=(0.875, 0.55),
               frameon=False, fontsize=tick_size, title_fontsize=figure["base_font_size"], alignment="left")
    fig.suptitle(chart["title"], x=0.01, ha="left", fontsize=figure["base_font_size"] * 1.2)
    add_caption(fig, chart["caption"], spec)

    # Save, then report the groups (the R twin prints the same lines)
    path = save_figure(fig, chart["file"], spec)
    plt.close("all")
    print(f"Wrote {path.name}: {len(matrix)} economies, {matrix.shape[1]} indicators")
    for number in range(1, chart["groups"] + 1):
        print(f"Group {number}: {' '.join(sorted(groups.index[groups == number]))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
