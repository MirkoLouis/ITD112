# T09 chart 3 (ggplot2): Spearman correlation of the 13 indicators.
#
# Reads data/processed/xsec_eap.csv (latest value 2019-2023 per economy),
# computes the Spearman rank correlation of every pair of indicators over
# the economies with both values, and draws the lower triangle with
# geom_tile on the diverging scale centred on 0. Saves
# figures/r/03_heatmap.png; the Python twin is python/viz/heatmap.py.
#
# Run from any folder:
#     Rscript R/12_heatmap.R

# Load the shared helpers from this script's folder (interactive: ./R)
local({
    file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
    here <- if (length(file_arg) > 0) dirname(normalizePath(sub("^--file=", "", file_arg))) else "R"
    source(file.path(here, "wdi_common.R"))
    source(file.path(here, "plot_spec.R"))
})

PROJECT_DIR <- dirname(script_dir())
activate_renv(PROJECT_DIR)

suppressPackageStartupMessages({
    library(ggplot2)
    library(readr)
})

# Spearman correlation of each pair of columns, ranked over the rows
# where both are present (pandas .corr(method = "spearman") does the same)
spearman_matrix <- function(xsec, columns) {
    cor(as.matrix(xsec[columns]), method = "spearman", use = "pairwise.complete.obs")
}

# Number of rows with both values, for each pair of columns
pair_counts <- function(xsec, columns) {
    present <- !is.na(as.matrix(xsec[columns]))
    crossprod(present)
}

# Long table of the cells below the diagonal (each pair once): row and
# column labels as factors in indicator order, the first row at the top
lower_triangle <- function(matrix, counts, labels) {
    cells <- which(lower.tri(matrix), arr.ind = TRUE)
    data.frame(
        row = factor(labels[cells[, "row"]], levels = rev(labels[-1])),
        column = factor(labels[cells[, "col"]], levels = labels[-length(labels)]),
        value = matrix[cells],
        count = counts[cells]
    )
}

main <- function() {
    # Spec entries: colours, chart settings, indicator display names
    spec <- load_plot_spec(PROJECT_DIR)
    colors <- spec[["colors"]]
    chart <- spec[["charts"]][["heatmap"]]
    labels <- unlist(spec[["indicator_labels"]])
    columns <- names(labels)

    # Correlations as one row per lower-triangle cell
    xsec <- read_csv(file.path(PROJECT_DIR, "data", "processed", "xsec_eap.csv"),
                     na = "", show_col_types = FALSE, progress = FALSE)
    cells <- lower_triangle(spearman_matrix(xsec, columns), pair_counts(xsec, columns), unname(labels))
    decimals <- chart[["annotate_decimals"]]

    # Tiles with value labels, diverging fill centred on 0, colour bar on the right
    plot <- ggplot(cells, aes(x = column, y = row, fill = value)) +
        # Thin surface-coloured gaps between cells; text colour on every cell
        geom_tile(colour = colors[["surface"]], linewidth = 0.5) +
        geom_text(aes(label = sprintf(paste0("%.", decimals, "f"), value)), colour = colors[["text"]],
                  size = spec[["figure"]][["base_font_size"]] * 0.75 / .pt) +
        scale_fill_diverging_spec(spec, limits = unlist(chart[["limits"]]), name = chart[["legend_title"]]) +
        guides(fill = guide_colourbar(barheight = grid::unit(0.6, "npc"))) +
        labs(title = chart[["title"]], x = chart[["x_label"]], y = chart[["y_label"]], caption = chart[["caption"]]) +
        theme_spec(spec) +
        theme(panel.grid.major = element_blank(), axis.line = element_blank(),
              axis.text.x = element_text(angle = 45, hjust = 1, vjust = 1),
              legend.position = "right",
              # No tick marks on the colour bar (guide_colourbar(ticks = FALSE)
              # still drew faint ones here)
              legend.ticks.length = grid::unit(0, "pt"),
              plot.caption = element_text(hjust = 0, colour = colors[["text_secondary"]]),
              plot.caption.position = "plot")

    # Save, then report what was drawn (the Python twin prints the same line)
    save_spec(plot, chart[["file"]], spec, PROJECT_DIR)
    cat(sprintf("Wrote 03_heatmap.png: %d pairs, n = %d to %d, correlation %.2f to %.2f\n", nrow(cells),
                min(cells$count), max(cells$count), min(cells$value), max(cells$value)))
}

main()
