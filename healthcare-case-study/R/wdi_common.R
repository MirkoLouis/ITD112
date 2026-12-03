# Shared helpers for the R scripts (01_fetch.R, 02_clean.R), the R
# counterpart of python/wdi_common.py: project renv activation, the
# indicator config and the active indicator list.
#
# Each script finds its own folder and sources this file first:
#     source(file.path(<script folder>, "wdi_common.R"))

POPULATION_CODE <- "SP.POP.TOTL"

# Folder of the running script, so paths work from any working directory
script_dir <- function() {
    file_arg <- grep("^--file=", commandArgs(trailingOnly = FALSE), value = TRUE)
    # Running interactively: fall back to the working directory
    if (length(file_arg) == 0) {
        return(normalizePath("R"))
    }
    dirname(normalizePath(sub("^--file=", "", file_arg)))
}

# Use the project's renv library even when started from another folder,
# where .Rprofile (which normally activates renv) is not read
activate_renv <- function(project_dir) {
    activate <- file.path(project_dir, "renv", "activate.R")
    # Already active, or no renv in this project: nothing to do
    if (nzchar(Sys.getenv("RENV_PROJECT")) || !file.exists(activate)) {
        return(invisible())
    }
    previous <- setwd(project_dir)
    on.exit(setwd(previous))
    source(activate)
}

# The indicator config (config/indicators.yaml)
load_config <- function(project_dir) {
    yaml::read_yaml(file.path(project_dir, "config", "indicators.yaml"))
}

# Indicators in the frozen list, i.e. without a "dropped" entry
active_indicators <- function(config) {
    Filter(function(indicator) is.null(indicator$dropped), config$indicators)
}
