# T03 test plot (R): proves the ggplot2 side reads config/plot_spec.yaml.
#
# Draws the Philippines' life expectancy against the East Asia and Pacific
# median with an interquartile band, using only spec values (colours,
# labels, size, dpi), and saves figures/r/00_spec_test.png. The Python twin
# is python/viz/spec_test.py.
#
# Run from any folder:
#     Rscript R/00_spec_test.R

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

# Median and interquartile range of a column across economies, per year.
# quantile type 7 is the default in both R and pandas
regional_summary <- function(panel, column) {
    panel %>%
        group_by(year) %>%
        summarise(median = median(.data[[column]], na.rm = TRUE),
                  q1 = quantile(.data[[column]], 0.25, na.rm = TRUE, type = 7),
                  q3 = quantile(.data[[column]], 0.75, na.rm = TRUE, type = 7),
                  .groups = "drop")
}

main <- function() {
    spec <- load_plot_spec(PROJECT_DIR)
    colors <- spec[["colors"]]
    test <- spec[["spec_test"]]
    line <- spec[["charts"]][["line"]]

    panel <- read_csv(file.path(PROJECT_DIR, "data", "processed", "panel_eap.csv"),
                      na = "", show_col_types = FALSE, progress = FALSE)
    summary <- regional_summary(panel, test[["column"]])
    philippines <- panel %>%
        filter(iso3 == "PHL", !is.na(.data[[test[["column"]]]])) %>%
        transmute(year, value = .data[[test[["column"]]]])

    # Series names map to spec colours through one manual scale
    series_colors <- setNames(c(colors[["comparison"]], colors[["focus"]]),
                              c(line[["comparison_label"]], line[["focus_label"]]))
    ends <- bind_rows(
        summary %>% slice_max(year) %>% transmute(year, value = median, series = line[["comparison_label"]]),
        philippines %>% slice_max(year) %>% mutate(series = line[["focus_label"]])
    )

    plot <- ggplot() +
        geom_ribbon(data = summary, aes(x = year, ymin = q1, ymax = q3, fill = line[["band_label"]]),
                    alpha = colors[["band_alpha"]]) +
        geom_line(data = summary, aes(x = year, y = median, colour = line[["comparison_label"]]),
                  linewidth = line_width(spec)) +
        geom_line(data = philippines, aes(x = year, y = value, colour = line[["focus_label"]]),
                  linewidth = line_width(spec)) +
        # Direct labels at the line ends, in text colour
        geom_text(data = ends, aes(x = year, y = value, label = series), hjust = -0.05,
                  colour = colors[["text"]], size = spec[["figure"]][["base_font_size"]] / .pt) +
        scale_colour_manual(values = series_colors, name = NULL) +
        scale_fill_manual(values = setNames(colors[["comparison"]], line[["band_label"]]), name = NULL) +
        scale_x_continuous(expand = expansion(mult = c(0.02, 0.02))) +
        # Let the direct labels run into the right margin instead of clipping
        coord_cartesian(clip = "off") +
        # Explicit legend order (band, median, Philippines) as in Python; ggplot2
        # otherwise orders guides by an internal hash of the mappings
        guides(fill = guide_legend(order = 1), colour = guide_legend(order = 2)) +
        labs(title = test[["title"]], x = line[["x_label"]], y = test[["y_label"]]) +
        theme_spec(spec) +
        theme(plot.margin = margin(5.5, spec[["figure"]][["label_margin_pt"]], 5.5, 5.5))

    path <- save_spec(plot, test[["file"]], spec, PROJECT_DIR)
    cat(sprintf("Wrote %s\n", sub(paste0(PROJECT_DIR, "/"), "", path, fixed = TRUE)))
}

main()
