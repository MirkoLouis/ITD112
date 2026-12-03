# T08 (R side): clean the frozen WDI snapshot into the four processed files.
#
# Implements the same rules as python/clean.py and must write
# byte-identical files (python/check_clean_match.py verifies this):
#     panel_all.csv       all economies by year
#     panel_eap.csv       East Asia and Pacific countries by year
#     xsec_eap.csv        one row per EAP country, latest value 2019-2023
#                         and the year used, per indicator
#     cluster_matrix.csv  EAP countries with every indicator, z-scored
# Shared output format: numbers "%.6f", years as integers, missing values
# empty, rows sorted by iso3 then year, LF line endings, minimal quoting.
#
# Run from any folder:
#     Rscript R/02_clean.R [--out DIR]

# Load the shared helpers from this script's folder (interactive: ./R)
local({
    file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
    here <- if (length(file_arg) > 0) dirname(normalizePath(sub("^--file=", "", file_arg))) else "R"
    source(file.path(here, "wdi_common.R"))
})

PROJECT_DIR <- dirname(script_dir())
activate_renv(PROJECT_DIR)

suppressPackageStartupMessages({
    library(readr)
    library(dplyr)
})

ID_COLUMNS <- c("iso3", "country", "region", "income_group")

# The raw country-year table and the country metadata of the configured snapshot
load_snapshot <- function(config) {
    date <- config$raw_snapshot
    # The snapshot must be named explicitly, never picked as "the newest"
    if (is.null(date)) {
        stop("config/indicators.yaml has no raw_snapshot date")
    }
    raw_dir <- file.path(PROJECT_DIR, "data", "raw")
    raw <- read_csv(file.path(raw_dir, sprintf("wdi_%s.csv", date)), na = "",
                    col_types = cols(iso3 = col_character(), country = col_character(),
                                     year = col_integer(), .default = col_double()),
                    progress = FALSE)
    countries <- read_csv(file.path(raw_dir, sprintf("wdi_countries_%s.csv", date)), na = character(),
                          col_types = cols(.default = col_character()), progress = FALSE)
    list(raw = raw, countries = countries)
}

# Region members whose latest population is above the threshold, plus the
# focus country, sorted by iso3 (same rule as T02 and python/clean.py)
select_eap <- function(countries, raw, region_name, threshold, focus) {
    latest <- raw %>%
        filter(!is.na(.data[[POPULATION_CODE]])) %>%
        arrange(year) %>%
        group_by(iso3) %>%
        summarise(population = last(.data[[POPULATION_CODE]]), .groups = "drop")
    in_region <- countries$iso3[countries$region == region_name]
    large <- latest$iso3[latest$population > threshold]
    sort(unique(c(intersect(in_region, large), focus)), method = "radix")
}

# <name>_log10 columns (cleaning rule 3); missing or non-positive stays NA
add_log10 <- function(frame, names) {
    # One log column per listed indicator
    for (name in names) {
        values <- frame[[name]]
        frame[[paste0(name, "_log10")]] <- ifelse(!is.na(values) & values > 0, log10(values), NA_real_)
    }
    frame
}

# Country-year panel with short names, metadata and log10 columns
build_panel <- function(raw, countries, indicators, log10_names) {
    codes <- vapply(indicators, function(indicator) indicator$wdi_code, character(1))
    names <- vapply(indicators, function(indicator) indicator$short_name, character(1))
    panel <- raw[, c("iso3", "year", codes)]
    colnames(panel) <- c("iso3", "year", names)
    panel <- left_join(panel, countries[, ID_COLUMNS], by = "iso3")
    panel <- add_log10(panel, log10_names)
    panel <- panel[, c(ID_COLUMNS, "year", names, paste0(log10_names, "_log10"))]
    panel[order(panel$iso3, panel$year, method = "radix"), ]
}

# One row per country: each indicator's newest value in [start, end] and its year
latest_values <- function(panel, names, start, end) {
    window <- panel[panel$year >= start & panel$year <= end, ]
    rows <- list()
    # Countries in iso3 order; each indicator picks its own latest year
    for (iso3 in sort(unique(window$iso3), method = "radix")) {
        group <- window[window$iso3 == iso3, ]
        row <- as.list(group[1, ID_COLUMNS])
        for (name in names) {
            present <- group[!is.na(group[[name]]), ]
            # No value in the window: leave the value and its year empty
            if (nrow(present) == 0) {
                row[[name]] <- NA_real_
                row[[paste0(name, "_year")]] <- NA_integer_
                next
            }
            newest <- present[which.max(present$year), ]
            row[[name]] <- newest[[name]]
            row[[paste0(name, "_year")]] <- as.integer(newest$year)
        }
        rows[[length(rows) + 1]] <- as_tibble(row)
    }
    bind_rows(rows)
}

# (x - mean) / sd with the sample sd (n - 1); sum() accumulates in extended
# precision, matching python's exactly rounded math.fsum for this data
zscore <- function(values) {
    count <- length(values)
    mean_value <- sum(values) / count
    sd_value <- sqrt(sum((values - mean_value)^2) / (count - 1))
    (values - mean_value) / sd_value
}

# Countries with every feature present, each feature z-scored
cluster_matrix <- function(xsec, features) {
    complete <- xsec[stats::complete.cases(xsec[, features]), ]
    matrix <- complete[, ID_COLUMNS]
    # Each feature is standardized on its own column
    for (feature in features) {
        matrix[[feature]] <- zscore(complete[[feature]])
    }
    matrix
}

# Text for every cell: integers plain, other numbers "%.6f", missing empty
format_frame <- function(frame, integer_columns) {
    # Convert column by column into character vectors
    for (column in colnames(frame)) {
        values <- frame[[column]]
        if (is.character(values)) {
            next
        }
        text <- if (column %in% integer_columns) {
            as.character(as.integer(values))
        } else {
            sprintf("%.6f", values)
        }
        text[is.na(values)] <- NA_character_
        frame[[column]] <- text
    }
    frame
}

# Write in the shared byte-exact format
write_frame <- function(frame, path, integer_columns) {
    dir.create(dirname(path), recursive = TRUE, showWarnings = FALSE)
    write_csv(format_frame(frame, integer_columns), path, na = "", quote = "needed", eol = "\n")
}

# Output folder: data/processed unless --out DIR is given
output_dir <- function(args) {
    flag <- which(args == "--out")
    # No flag: the default processed folder
    if (length(flag) == 0) {
        return(file.path(PROJECT_DIR, "data", "processed"))
    }
    normalizePath(args[[flag + 1]], mustWork = FALSE)
}

main <- function() {
    config <- load_config(PROJECT_DIR)
    snapshot <- load_snapshot(config)
    indicators <- active_indicators(config)
    names <- vapply(indicators, function(indicator) indicator$short_name, character(1))
    log10_names <- unlist(config$log10_columns)
    window <- unlist(config$latest_window)
    out_dir <- output_dir(commandArgs(trailingOnly = TRUE))

    panel_all <- build_panel(snapshot$raw, snapshot$countries, indicators, log10_names)
    eap <- select_eap(snapshot$countries, snapshot$raw, config$region_name,
                      config$population_threshold, config$focus_country)
    panel_eap <- panel_all[panel_all$iso3 %in% eap, ]
    xsec <- add_log10(latest_values(panel_eap, names, window[[1]], window[[2]]), log10_names)
    features <- ifelse(names %in% log10_names, paste0(names, "_log10"), names)
    matrix <- cluster_matrix(xsec, features)

    year_columns <- c("year", paste0(names, "_year"))
    outputs <- list(panel_all.csv = panel_all, panel_eap.csv = panel_eap,
                    xsec_eap.csv = xsec, cluster_matrix.csv = matrix)
    # Same writer for all four files
    for (file_name in names(outputs)) {
        write_frame(outputs[[file_name]], file.path(out_dir, file_name), year_columns)
        cat(sprintf("%s: %d rows\n", file_name, nrow(outputs[[file_name]])))
    }
}

main()
