# T09 chart 2 (ggplot2): health outcomes and out-of-pocket share over time.
#
# Reads data/processed/panel_eap.csv and draws three small multiples with
# geom_line (facet_wrap, free y-axes): the Philippines against the median
# and interquartile range of the other East Asia and Pacific economies,
# 2000 to 2023, with the 2019 UHC Act and the 2020-2021 COVID-19 years
# marked. Saves figures/r/02_line.png; the Python twin is python/viz/line.py.
#
# Run from any folder:
#     Rscript R/11_line.R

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

# Per year: median and interquartile range of a column across the economies
# other than the focus one (missing values skipped; type 7 = pandas linear)
others_summary <- function(panel, column, focus) {
    panel %>%
        filter(iso3 != focus, !is.na(.data[[column]])) %>%
        group_by(year) %>%
        summarise(median = median(.data[[column]]),
                  q1 = quantile(.data[[column]], 0.25, type = 7),
                  q3 = quantile(.data[[column]], 0.75, type = 7),
                  count = n(), .groups = "drop")
}

main <- function() {
    spec <- load_plot_spec(PROJECT_DIR)
    colors <- spec[["colors"]]
    chart <- spec[["charts"]][["line"]]
    focus <- chart[["focus"]]
    panel <- read_csv(file.path(PROJECT_DIR, "data", "processed", "panel_eap.csv"),
                      na = "", show_col_types = FALSE, progress = FALSE)

    panel_labels <- vapply(chart[["panels"]], function(entry) entry[["label"]], character(1))
    summaries <- list()
    focus_lines <- list()
    # One long-format block per indicator, tagged with its panel title
    for (entry in chart[["panels"]]) {
        column <- entry[["column"]]
        summary <- others_summary(panel, column, focus) %>% mutate(panel = entry[["label"]])
        focus_values <- panel %>%
            filter(iso3 == focus, !is.na(.data[[column]])) %>%
            transmute(year, value = .data[[column]], panel = entry[["label"]])
        summaries[[column]] <- summary
        focus_lines[[column]] <- focus_values
        latest <- summary %>% filter(year == 2023)
        cat(sprintf("%s: 2023 Philippines %.2f, others median %.2f (n = %d)\n", column,
                    focus_values$value[focus_values$year == 2023], latest$median, latest$count))
    }
    summary <- bind_rows(summaries) %>% mutate(panel = factor(panel, levels = panel_labels))
    focus_line <- bind_rows(focus_lines) %>% mutate(panel = factor(panel, levels = panel_labels))

    # Direct labels at the line ends, in the last panel only (margin reserved)
    last_panel <- tail(panel_labels, 1)
    ends <- bind_rows(
        summary %>% filter(panel == last_panel) %>% slice_max(year) %>%
            transmute(panel, year, value = median, text = chart[["comparison_label"]]),
        focus_line %>% filter(panel == last_panel) %>% slice_max(year) %>%
            transmute(panel, year, value, text = chart[["focus_label"]])
    )

    events <- chart[["events"]]
    single <- Filter(function(event) event[["start"]] == event[["end"]], events)
    spans <- Filter(function(event) event[["start"]] != event[["end"]], events)
    span_rows <- data.frame(
        xmin = vapply(spans, function(event) event[["start"]], numeric(1)),
        xmax = vapply(spans, function(event) event[["end"]], numeric(1)),
        label = vapply(spans, function(event) event[["label"]], character(1)))
    line_rows <- data.frame(
        x = vapply(single, function(event) event[["start"]], numeric(1)),
        label = vapply(single, function(event) event[["label"]], character(1)))

    fill_values <- setNames(c(colors[["comparison"]], chart[["event_fill"]]),
                            c(chart[["band_label"]], span_rows$label))
    colour_values <- setNames(c(colors[["comparison"]], colors[["focus"]]),
                              c(chart[["comparison_label"]], chart[["focus_label"]]))

    plot <- ggplot() +
        # Events behind the data: grey band for COVID-19, dashed line for the UHC Act
        geom_rect(data = span_rows, aes(xmin = xmin, xmax = xmax, ymin = -Inf, ymax = Inf, fill = label)) +
        # key_glyph = "path": horizontal dashed legend key, as in Python
        geom_vline(data = line_rows, aes(xintercept = x, linetype = label),
                   colour = colors[["text_secondary"]], linewidth = 0.4, key_glyph = "path") +
        geom_ribbon(data = summary, aes(x = year, ymin = q1, ymax = q3, fill = chart[["band_label"]]),
                    alpha = colors[["band_alpha"]]) +
        geom_line(data = summary, aes(x = year, y = median, colour = chart[["comparison_label"]]),
                  linewidth = line_width(spec)) +
        geom_line(data = focus_line, aes(x = year, y = value, colour = chart[["focus_label"]]),
                  linewidth = line_width(spec)) +
        geom_text(data = ends, aes(x = year, y = value, label = text), hjust = -0.05,
                  colour = colors[["text"]], size = spec[["figure"]][["base_font_size"]] / .pt) +
        facet_wrap(~panel, nrow = 1, scales = "free_y") +
        scale_fill_manual(values = fill_values, breaks = names(fill_values), name = NULL) +
        scale_colour_manual(values = colour_values, breaks = names(colour_values), name = NULL) +
        scale_linetype_manual(values = setNames("dashed", line_rows$label), name = NULL) +
        scale_x_continuous(breaks = c(2000, 2010, 2020)) +
        # Legend order (fills, lines, then the dashed event), as in Python
        # Two rows per group, like Python's three-column legend
        guides(fill = guide_legend(order = 1, nrow = 2), colour = guide_legend(order = 2, nrow = 2),
               linetype = guide_legend(order = 3, nrow = 2)) +
        coord_cartesian(clip = "off") +
        labs(title = chart[["title"]], x = chart[["x_label"]], y = NULL, caption = chart[["caption"]]) +
        theme_spec(spec) +
        theme(strip.text = element_text(size = spec[["figure"]][["base_font_size"]],
                                        colour = colors[["text"]]),
              panel.spacing.x = unit(12, "pt"),
              plot.caption = element_text(hjust = 0, colour = colors[["text_secondary"]]),
              plot.caption.position = "plot",
              legend.box = "horizontal",  # the three legend groups side by side
              legend.spacing.x = unit(12, "pt"),
              plot.margin = margin(5.5, spec[["figure"]][["label_margin_pt"]], 5.5, 5.5))

    save_spec(plot, chart[["file"]], spec, PROJECT_DIR)
    cat("Wrote 02_line.png\n")
}

main()
