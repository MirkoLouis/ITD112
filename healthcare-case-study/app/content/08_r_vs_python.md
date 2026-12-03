Both toolchains drew the same four charts from the same processed files and the same plot specification (`config/plot_spec.yaml`: colours, size, titles, labels, clustering settings). The comparison below is therefore about the tools, not about styling choices. It relies on what was measured or had to be worked around while building the charts, and it doesn't rank one tool above the other.

### Analytical results

The two toolchains give the same numbers.
- **Cleaning:** the R and Python cleaning scripts write byte-identical processed files (checked by SHA-256).
- **Correlations:** the heatmap's Spearman matrices differed by at most 5 × 10⁻¹¹ when measured, and a test keeps them within 10⁻⁹.
- **Line plot:** the 2023 medians are identical.
- **Clustering:** `hclust(method = "ward.D2")` and scipy's `ward` give the same merge heights for the economy tree, the same four groups, and the same leaf order for both trees. A test checks the groups and leaf orders whenever R is installed.

### Visualization quality

At the same 3000 × 1800 px and 300 dpi, the outputs match on data, colours, legends, titles and captions. The visible differences:
- the default fonts (a Helvetica-like face in R, DejaVu Sans in Python);
- pheatmap places its two cluster-map legends side by side, while seaborn's are stacked.

### Ease of implementation

Each library needed a few non-obvious fixes to match the shared spec.

| | R (ggplot2, pheatmap) | Python (matplotlib, seaborn) |
|---|---|---|
| Units and colours | Line width needs a point conversion (`× 96/72 / .pt`). Gradient scales blend in Lab colour space, so the diverging scale was given 101 RGB-blended steps to match matplotlib. | Point sizes and colormaps map directly to the spec. |
| Legends | Legend order follows an internal hash unless pinned with `guides(order = )`. A vertical line's legend key is vertical unless `key_glyph = "path"`. `ticks = FALSE` still drew faint colour bar ticks. | A figure-level legend placed "outside" ignores the reserved layout area, so legends were anchored by hand. |
| Layout | `theme()` and `facet_wrap()` laid out titles, captions and facets with few changes. pheatmap sizes itself for the open graphics device and has no axis or colour bar titles, so these were added to its gtable. | Constrained layout ignores annotations and free text, so margins for direct labels and captions were reserved explicitly. `sns.clustermap` builds its own figure grid, so its layout was set by hand. |
| Configuration | The YAML reader turns a bare `y` key into `TRUE`, so spec keys were renamed. `$` partially matches list names, so `[[ ]]` is used throughout. | PyYAML keeps a bare `y` key as text (but turns `yes` into `True`), so the same file meant different things to the two readers. The spec now avoids all such words as keys. |

### Code structure and customization

| Chart | R lines | Python lines |
|---|---|---|
| Scatterplot | 97 | 91 |
| Line plot | 132 | 105 |
| Heatmap | 91 | 97 |
| Cluster map | 153 | 132 |
| Shared helpers | 82 | 112 |

*Line counts include comments and docstrings. Shared helpers are `R/plot_spec.R` and `python/viz/plot_spec.py`.*

- **ggplot2 builds a chart declaratively.** Each chart is one expression of layers (`geom_*`), scales and theme, so encodings such as colour, line type and facets are declared rather than drawn step by step.
- **matplotlib is imperative.** Each element is drawn by a call on an axes object.
- **For the matrix charts, seaborn is the higher-level tool.** `sns.heatmap` and `sns.clustermap` handle annotation, masking and dendrograms in one call. In R, the heatmap is built from `geom_tile` on a long table, and the cluster map needs pheatmap outside ggplot2.
- **Both reached every customization the spec asked for.** The effort fell in different places: R on units, colour blending and legend internals; Python on layout.

### Analytical clarity

- **ggplot2:** faceting with free y-axes and grouped legends made the three-panel line plot more direct to express.
- **seaborn:** the masked heatmap and the clustermap with precomputed linkages were more direct to express.

### Strengths and limitations

- **R:** strong for layered statistical graphics and faceting. Its limitations here were unit conversions, Lab colour blending and pheatmap's fixed, device-dependent layout.
- **Python:** strong for matrix charts and fine positional control. Its limitations here were layout engines that ignore free text and figure legends, and seaborn grid figures that bypass them.
- **Neither was superior overall.** The R and Python versions are numerically equivalent and visually equivalent. The choice between them depends on the chart type and on the team's familiarity.
