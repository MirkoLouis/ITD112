# T09 chart 4 (pheatmap): hierarchical clustering of the economies.
#
# Reads data/processed/cluster_matrix.csv (17 economies by 13 indicators,
# already z-scored) and draws pheatmap with Euclidean distance and Ward
# linkage (ward.D2) on rows and columns, no further scaling. The row tree
# is cut into the spec's number of groups, shown as a coloured strip with
# a legend. Saves figures/r/04_clustermap.png; the Python twin is
# python/viz/clustermap.py.
#
# Run from any folder:
#     Rscript R/13_clustermap.R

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
    library(pheatmap)
    library(readr)
    library(grid)
})

DESCRIPTIVE_COLUMNS <- c("iso3", "country", "region", "income_group")

# Economies (iso3 row names) by indicator z-scores
feature_matrix <- function(cluster) {
    scores <- as.matrix(cluster[setdiff(names(cluster), DESCRIPTIVE_COLUMNS)])
    rownames(scores) <- cluster[["iso3"]]
    scores
}

# Display names of the matrix columns; log10 copies get the suffix
column_labels <- function(columns, labels, suffix) {
    base <- sub("_log10$", "", columns)
    shown <- unname(unlist(labels[base]))
    # A *_log10 column is labelled as its raw indicator plus the suffix
    ifelse(grepl("_log10$", columns), paste0(shown, suffix), shown)
}

# Stop unless the spec says the input is already z-scored and gets no
# further scaling (pheatmap scale = "none" below relies on it)
check_no_scaling <- function(clustering) {
    if (clustering[["input"]] != "z_scored" || clustering[["scaling"]] != "none") {
        stop("13_clustermap.R expects z-scored input and scaling: none in the clustering spec")
    }
}

# Linkage of the rows with the spec's distance and R method (ward.D2 on
# Euclidean distances; Python: scipy linkage(method = "ward"))
cluster_linkage <- function(scores, clustering) {
    hclust(dist(scores, method = clustering[["distance"]]), method = clustering[["r_method"]])
}

# Cut the row tree into groups and number them by the mean of
# order_column, highest first, so the numbers never depend on how a
# library orders the leaves
numbered_groups <- function(scores, tree, groups, order_column) {
    raw <- cutree(tree, k = groups)
    means <- tapply(scores[, order_column], raw, mean)
    ranking <- as.integer(names(sort(means, decreasing = TRUE)))
    setNames(match(raw, ranking), names(raw))
}

# Add a text row (top or bottom) or column to the pheatmap gtable, placed
# over the named cell so it lines up with the matrix
add_text_row <- function(table, grob, height, position, columns) {
    table <- gtable::gtable_add_rows(table, height, pos = position)
    row <- if (position == 0) 1 else nrow(table)
    gtable::gtable_add_grob(table, grob, t = row, l = min(columns), r = max(columns), clip = "off")
}

main <- function() {
    # Spec entries: colours, chart and clustering settings, display names
    spec <- load_plot_spec(PROJECT_DIR)
    colors <- spec[["colors"]]
    chart <- spec[["charts"]][["clustermap"]]
    figure <- spec[["figure"]]
    base_size <- figure[["base_font_size"]]
    cluster <- read_csv(file.path(PROJECT_DIR, "data", "processed", "cluster_matrix.csv"),
                        na = "", show_col_types = FALSE, progress = FALSE)
    scores <- feature_matrix(cluster)
    check_no_scaling(spec[["clustering"]])

    # Trees for rows and columns, and the numbered row groups
    row_tree <- cluster_linkage(scores, spec[["clustering"]])
    column_tree <- cluster_linkage(t(scores), spec[["clustering"]])
    groups <- numbered_groups(scores, row_tree, chart[["groups"]], chart[["group_order_column"]])
    group_names <- paste("Group", seq_len(chart[["groups"]]))
    legend_title <- chart[["group_legend_title"]]
    annotation <- data.frame(factor(group_names[groups], levels = group_names), row.names = names(groups))
    names(annotation) <- legend_title
    annotation_colors <- setNames(list(setNames(unlist(chart[["group_colors"]]), group_names)), legend_title)

    # Open the output first: pheatmap sizes its parts for the current
    # device, so it is built at the spec's size and dpi
    out_dir <- file.path(PROJECT_DIR, "figures", "r")
    dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
    path <- file.path(out_dir, paste0(chart[["file"]], ".png"))
    png(path, width = figure[["width_in"]], height = figure[["height_in"]], units = "in", res = figure[["dpi"]],
        bg = colors[["surface"]])

    # Clustered heatmap with the precomputed trees (scale = "none"); 101
    # RGB-blended colours over symmetric breaks keep the grey at 0
    limits <- unlist(chart[["limits"]])
    heat <- pheatmap(scores, cluster_rows = row_tree, cluster_cols = column_tree, scale = "none",
                     color = diverging_colors(spec), breaks = seq(limits[[1]], limits[[2]], length.out = 102),
                     legend_breaks = -3:3, annotation_row = annotation, annotation_colors = annotation_colors,
                     annotation_names_row = FALSE, labels_row = cluster[["country"]],
                     labels_col = column_labels(colnames(scores), spec[["indicator_labels"]], chart[["log10_suffix"]]),
                     angle_col = 45, border_color = colors[["surface"]], fontsize = base_size * 0.8,
                     treeheight_row = 60, treeheight_col = 40, silent = TRUE)

    # Axis titles, chart title and caption around the matrix, as in Python
    table <- heat$gtable
    cells <- table$layout[table$layout$name == "matrix", ]
    names_column <- table$layout[table$layout$name == "row_names", "l"]
    title_grob <- function(label, ...) textGrob(label, gp = gpar(fontsize = base_size, col = colors[["text"]]), ...)
    table <- gtable::gtable_add_cols(table, unit(1.6, "lines"), pos = names_column)
    table <- gtable::gtable_add_grob(table, title_grob(chart[["y_label"]], rot = 90), t = cells$t, l = names_column + 1)
    table <- add_text_row(table, title_grob(chart[["x_label"]]), unit(2, "lines"), -1, cells$l)
    # Colour bar title just above the bar (pheatmap has no legend title)
    bar <- table$layout[table$layout$name == "legend", ]
    table <- gtable::gtable_add_grob(table, title_grob(chart[["legend_title"]], x = 0, hjust = 0, vjust = 0,
                                                 y = unit(1, "npc") + unit(0.4, "lines")),
                                     t = bar$t, l = bar$l, clip = "off", name = "legend_title")

    # Title on top and caption at the bottom of the page; the table goes in
    # the band between them (the same strips Python keeps free)
    grid.newpage()
    grid.text(chart[["title"]], x = 0.01, y = 0.965, hjust = 0,
              gp = gpar(fontsize = base_size * 1.2, col = colors[["text"]]))
    grid.text(paste(strwrap(chart[["caption"]], 150), collapse = "\n"), x = 0.01, y = 0.01, hjust = 0, vjust = 0,
              gp = gpar(fontsize = base_size * 0.8, col = colors[["text_secondary"]]))
    pushViewport(viewport(x = 0.01, y = 0.08, width = 0.98, height = 0.84, just = c("left", "bottom")))
    grid.draw(table)
    popViewport()
    invisible(dev.off())

    # Report the groups (the Python twin prints the same lines)
    cat(sprintf("Wrote 04_clustermap.png: %d economies, %d indicators\n", nrow(scores), ncol(scores)))
    for (number in seq_len(chart[["groups"]])) {
        cat(sprintf("Group %d: %s\n", number, paste(sort(names(groups)[groups == number]), collapse = " ")))
    }
}

main()
