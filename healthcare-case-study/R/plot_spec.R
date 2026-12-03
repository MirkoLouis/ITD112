# Shared plotting helpers for the ggplot2 and pheatmap figures (T03, used
# by T09): load config/plot_spec.yaml and turn it into a ggplot2 theme,
# colour scales and a save function, so every R figure uses the same
# colours, size and resolution as its Python counterpart
# (python/viz/plot_spec.py).
#
# Chart checklist: every colour or line encoding gets a legend entry;
# render and compare with the Python version before review; read spec
# entries with [[ ]] (no partial matching) and avoid bare y/n YAML keys.
#
# Source after wdi_common.R (which defines PROJECT_DIR helpers):
#     source(file.path(<script folder>, "plot_spec.R"))

# The shared plot specification
load_plot_spec <- function(project_dir) {
    yaml::read_yaml(file.path(project_dir, "config", "plot_spec.yaml"))
}

# ggplot2 theme from the spec: text colours, font size, recessive grid,
# white surface, no minor grid lines
theme_spec <- function(spec) {
    colors <- spec[["colors"]]
    ggplot2::theme_minimal(base_size = spec[["figure"]][["base_font_size"]]) +
        ggplot2::theme(
            plot.background = ggplot2::element_rect(fill = colors[["surface"]], colour = NA),
            panel.background = ggplot2::element_rect(fill = colors[["surface"]], colour = NA),
            text = ggplot2::element_text(colour = colors[["text"]]),
            axis.text = ggplot2::element_text(colour = colors[["text_secondary"]]),
            axis.line = ggplot2::element_line(colour = colors[["text_secondary"]], linewidth = 0.4),
            panel.grid.major = ggplot2::element_line(colour = colors[["grid"]], linewidth = 0.3),
            panel.grid.minor = ggplot2::element_blank(),
            legend.position = "bottom"
        )
}

# ggplot2 linewidth for the spec's width in points. ggplot2 multiplies
# linewidth by .pt to get grid lwd, and one lwd unit is 1/96 inch
# (0.75 pt), so 1.5 pt needs lwd 2, i.e. linewidth 2 / .pt
line_width <- function(spec) {
    spec[["figure"]][["line_width_pt"]] * (96 / 72) / ggplot2::.pt
}

# ggplot2 point size for the spec's marker diameter in points (ggplot2
# draws points at fontsize = size * .pt)
point_size <- function(spec) {
    spec[["figure"]][["point_size_pt"]] / ggplot2::.pt
}

# Dollar tick labels such as "$1,000" for a log-scaled axis
dollar_labels <- function(values) {
    paste0("$", formatC(values, format = "d", big.mark = ","))
}

# n colours of the diverging ramp blended in RGB, as matplotlib's
# LinearSegmentedColormap does; used for pheatmap's color argument too
diverging_colors <- function(spec, n = 101) {
    diverging <- spec[["colors"]][["diverging"]]
    grDevices::colorRampPalette(c(diverging[["low"]], diverging[["mid"]], diverging[["high"]]), space = "rgb")(n)
}

# Diverging fill scale (blue -> grey -> red). ggplot2's gradient scales
# always blend in Lab, so the scale gets 101 RGB-blended steps instead of
# three colours; the mid-tones then match pheatmap and Python. The limits
# must be symmetric about the centre so the grey lands on it
scale_fill_diverging_spec <- function(spec, limits, name = NULL) {
    center <- spec[["colors"]][["diverging"]][["center"]]
    # An asymmetric range would move the grey midpoint off the centre
    if (!isTRUE(all.equal(center - limits[[1]], limits[[2]] - center))) {
        stop("scale_fill_diverging_spec needs limits symmetric about the centre")
    }
    ggplot2::scale_fill_gradientn(colours = diverging_colors(spec), limits = limits, name = name)
}

# Save a ggplot as figures/r/<file_stem>.png at the spec's size and dpi
save_spec <- function(plot, file_stem, spec, project_dir) {
    out_dir <- file.path(project_dir, "figures", "r")
    dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
    path <- file.path(out_dir, paste0(file_stem, ".png"))
    ggplot2::ggsave(path, plot, width = spec[["figure"]][["width_in"]], height = spec[["figure"]][["height_in"]],
                    units = "in", dpi = spec[["figure"]][["dpi"]], bg = spec[["colors"]][["surface"]])
    path
}
