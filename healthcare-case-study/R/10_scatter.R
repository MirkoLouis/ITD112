# T09 chart 1 (ggplot2): health spending per capita vs life expectancy.
#
# Reads data/processed/xsec_eap.csv (latest value 2019-2023 per economy)
# and draws geom_point on a log spending axis with geom_smooth(method =
# "lm"), the least-squares trend of life expectancy on log10 spending.
# Labels the Philippines and the economies furthest from the trend. Saves
# figures/r/01_scatter.png; the Python twin is python/viz/scatter.py and
# uses the same rule and spec values.
#
# Run from any folder:
#     Rscript R/10_scatter.R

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
    library(dplyr)
    library(readr)
})

# Economies that have both values, sorted by iso3
complete_points <- function(xsec, x, y) {
    xsec %>%
        filter(!is.na(.data[[x]]), !is.na(.data[[y]])) %>%
        arrange(iso3)
}

# Residuals of a least-squares fit of y on log10(x)
trend_residuals <- function(points, x, y) {
    fit <- lm(points[[y]] ~ log10(points[[x]]))
    unname(residuals(fit))
}

# Always-labelled economies plus the n others with the largest absolute
# residual (ties broken by iso3, as in Python)
labelled_iso3 <- function(points, residuals, always, outliers) {
    ranked <- points %>%
        mutate(abs_residual = abs(residuals)) %>%
        filter(!iso3 %in% always) %>%
        arrange(desc(abs_residual), iso3)
    c(always, head(ranked[["iso3"]], outliers))
}

main <- function() {
    spec <- load_plot_spec(PROJECT_DIR)
    colors <- spec[["colors"]]
    chart <- spec[["charts"]][["scatter"]]
    # [[ ]] instead of $: no silent partial matching of list names
    x <- chart[["x_column"]]
    y <- chart[["y_column"]]

    xsec <- read_csv(file.path(PROJECT_DIR, "data", "processed", "xsec_eap.csv"),
                     na = "", show_col_types = FALSE, progress = FALSE)
    points <- complete_points(xsec, x, y)
    labels <- labelled_iso3(points, trend_residuals(points, x, y), unlist(chart[["label"]]),
                            chart[["label_outliers"]])
    legend <- chart[["legend"]]
    # Legend group per point: the focus country or the other economies
    points <- points %>%
        mutate(group = factor(ifelse(iso3 %in% unlist(chart[["label"]]), legend[["focus"]], legend[["context"]]),
                              levels = c(legend[["focus"]], legend[["context"]])))

    plot <- ggplot(points, aes(x = .data[[x]], y = .data[[y]])) +
        # Trend first so the points sit on top; fitted on the log10 axis
        geom_smooth(aes(linetype = legend[["trend"]]), method = "lm", formula = y ~ x, se = FALSE,
                    colour = colors[["text_secondary"]], linewidth = line_width(spec)) +
        geom_point(aes(colour = group), size = point_size(spec)) +
        scale_colour_manual(values = setNames(c(colors[["focus"]], colors[["context"]]),
                                              c(legend[["focus"]], legend[["context"]])), name = NULL) +
        scale_linetype_manual(values = setNames("solid", legend[["trend"]]), name = NULL) +
        # Explicit legend order (trend, then points) as in Python; ggplot2
        # otherwise orders guides by an internal hash of the mappings
        guides(linetype = guide_legend(order = 1), colour = guide_legend(order = 2)) +
        # Country names next to the labelled points, in text colour
        geom_text(data = filter(points, iso3 %in% labels), aes(label = country), hjust = 0,
                  nudge_x = 0.02, colour = colors[["text"]], size = spec[["figure"]][["base_font_size"]] / .pt) +
        scale_x_log10(breaks = unlist(chart[["x_breaks"]]), labels = dollar_labels) +
        labs(title = chart[["title"]], x = chart[["x_label"]], y = chart[["y_label"]], caption = chart[["caption"]]) +
        theme_spec(spec) +
        theme(plot.caption = element_text(hjust = 0, colour = colors[["text_secondary"]]),
              plot.caption.position = "plot")

    save_spec(plot, chart[["file"]], spec, PROJECT_DIR)
    cat(sprintf("Wrote 01_scatter.png: %d economies; labelled %s\n", nrow(points),
                paste(labels, collapse = ", ")))
}

main()
