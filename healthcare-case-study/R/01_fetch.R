# T07 (R side): re-download the WDI data with the WDI package and verify
# it against the frozen raw snapshot written by python/fetch.py.
#
# The Python snapshot in data/raw/ is the single raw input of the T08
# cleaning scripts in both languages. This script shows that R gets the
# same data from the same source: every country-year present in the
# snapshot must have the same values (relative difference <= 1e-9) and
# the same missing cells. It writes nothing and exits with status 1 on
# any mismatch.
#
# Run from any folder (the project's renv is activated automatically):
#     Rscript R/01_fetch.R [data/raw/wdi_YYYY-MM-DD.csv]
# Without a path it checks the snapshot named by raw_snapshot in the config.

# Load the shared helpers from this script's folder (interactive: ./R)
local({
    file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
    here <- if (length(file_arg) > 0) dirname(normalizePath(sub("^--file=", "", file_arg))) else "R"
    source(file.path(here, "wdi_common.R"))
})

PROJECT_DIR <- dirname(script_dir())
activate_renv(PROJECT_DIR)

suppressPackageStartupMessages({
    library(WDI)
    library(yaml)
    library(readr)
    library(dplyr)
})

TOLERANCE <- 1e-9

# Indicator codes in the frozen list (dropped entries skipped) plus population
active_codes <- function(config) {
    kept <- active_indicators(config)
    c(vapply(kept, function(indicator) indicator$wdi_code, character(1)), POPULATION_CODE)
}

# The snapshot named in the config unless a path is given on the command line
snapshot_path <- function(project_dir, config, args) {
    # An explicit path wins
    if (length(args) >= 1) {
        return(normalizePath(args[[1]]))
    }
    path <- file.path(project_dir, "data", "raw", sprintf("wdi_%s.csv", config$raw_snapshot))
    # Nothing to verify without the Python snapshot
    if (!file.exists(path)) {
        stop(sprintf("%s not found; run python/fetch.py first.", path))
    }
    path
}

# Compare one code column: returns the number of mismatching cells. The
# tolerance is purely relative: |a - b| <= 1e-9 * max(|a|, |b|), so equal
# values (zero included) always match and small values get no extra slack
count_mismatches <- function(snapshot_values, fresh_values) {
    one_missing <- xor(is.na(snapshot_values), is.na(fresh_values))
    both_present <- !is.na(snapshot_values) & !is.na(fresh_values)
    difference <- abs(snapshot_values - fresh_values)
    too_far <- both_present &
        difference > TOLERANCE * pmax(abs(snapshot_values), abs(fresh_values))
    sum(one_missing) + sum(too_far)
}

# Snapshot rows WDI did not return; rows with no values at all are ignored,
# because the API may omit an empty country-year without any data changing
count_missing_rows <- function(snapshot, fresh, codes) {
    returned <- paste(snapshot$iso3, snapshot$year) %in% paste(fresh$iso3, fresh$year)
    has_values <- rowSums(!is.na(snapshot[codes])) > 0
    sum(!returned & has_values)
}

main <- function() {
    project_dir <- PROJECT_DIR
    config <- load_config(project_dir)
    codes <- active_codes(config)
    years <- unlist(config$years)
    path <- snapshot_path(project_dir, config, commandArgs(trailingOnly = TRUE))

    column_types <- cols(iso3 = col_character(), country = col_character(),
                         year = col_integer(), .default = col_double())
    snapshot <- read_csv(path, col_types = column_types, progress = FALSE)

    # Download every economy, then keep the ones in the snapshot
    fresh <- WDI(country = "all", indicator = codes, start = years[[1]], end = years[[2]],
                 extra = TRUE)
    fresh <- fresh %>%
        filter(iso3c %in% snapshot$iso3) %>%
        transmute(iso3 = iso3c, year = as.integer(year), across(all_of(codes)))

    # Duplicate country-years would silently multiply rows in the join
    duplicates <- sum(duplicated(fresh[c("iso3", "year")]))
    if (duplicates > 0) {
        cat(sprintf("FAILED: the R download has %d duplicate country-years\n", duplicates))
        quit(status = 1)
    }

    joined <- left_join(snapshot, fresh, by = c("iso3", "year"), suffix = c(".snapshot", ".r"))
    missing_rows <- count_missing_rows(snapshot, fresh, codes)

    cat(sprintf("Snapshot: %s (%d rows, %d economies)\n", basename(path), nrow(snapshot),
                length(unique(snapshot$iso3))))
    cat(sprintf("R download: %d matching country-years; %d non-empty snapshot rows not returned by WDI\n",
                nrow(fresh), missing_rows))

    total <- missing_rows
    # One line per series so a mismatch points at the indicator
    for (code in codes) {
        mismatches <- count_mismatches(joined[[paste0(code, ".snapshot")]], joined[[paste0(code, ".r")]])
        total <- total + mismatches
        cat(sprintf("  %-18s %s\n", code, if (mismatches == 0) "match" else sprintf("%d mismatches", mismatches)))
    }

    # Non-zero exit so a failed verification cannot go unnoticed
    if (total > 0) {
        cat(sprintf("FAILED: %d differences between R and the Python snapshot\n", total))
        quit(status = 1)
    }
    cat("OK: R reproduces the Python snapshot\n")
}

main()
