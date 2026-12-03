"""Unit tests for python/viz/clustermap.py (T10 chart 4).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import io
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import dendrogram, linkage

# Make python/viz importable without turning it into a package
PYTHON_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_DIR / "viz"))

import clustermap  # noqa: E402
from plot_spec import load_spec  # noqa: E402

PROJECT_DIR = PYTHON_DIR.parent
CLUSTER_PATH = PROJECT_DIR / "data" / "processed" / "cluster_matrix.csv"
# R snippet: source the cluster map script's functions without running
# main(), then print each economy's group and the row and column leaf orders
# (eval runs only the parsed expressions of this repo's own R script, never
# outside input)
R_PARITY = '''
source(file.path("R", "wdi_common.R")); activate_renv(".")
exprs <- parse(file.path("R", "13_clustermap.R"))
for (e in exprs[-length(exprs)]) eval(e)
chart <- yaml::read_yaml(file.path("config", "plot_spec.yaml"))[["charts"]][["clustermap"]]
scores <- feature_matrix(readr::read_csv(file.path("data", "processed", "cluster_matrix.csv"), na = "",
                                         show_col_types = FALSE))
clustering <- yaml::read_yaml(file.path("config", "plot_spec.yaml"))[["clustering"]]
row_tree <- cluster_linkage(scores, clustering)
groups <- numbered_groups(scores, row_tree, chart[["groups"]], chart[["group_order_column"]])
write.csv(data.frame(iso3 = names(groups), group = unname(groups)), stdout(), row.names = FALSE)
cat("ROWS", row_tree$labels[row_tree$order], "\\n")
column_tree <- cluster_linkage(t(scores), clustering)
cat("COLS", column_tree$labels[column_tree$order], "\\n")
'''


class LabelTests(unittest.TestCase):
    """Log10 copies are labelled as their raw indicator plus the suffix."""

    def test_log10_suffix(self):
        labels = {"gdp": "GDP per capita", "life": "Life expectancy"}
        self.assertEqual(clustermap.column_label("gdp_log10", labels, " (log10)"), "GDP per capita (log10)")
        self.assertEqual(clustermap.column_label("life", labels, " (log10)"), "Life expectancy")


class GroupNumberTests(unittest.TestCase):
    """Groups are numbered by the order column's mean, highest first."""

    def test_numbering_follows_order_column(self):
        # Two tight pairs far apart: (A, B) low on "rich", (C, D) high
        matrix = pd.DataFrame({"rich": [0.0, 0.1, 5.0, 5.1], "other": [0.0, 0.0, 0.0, 0.1]},
                              index=["A", "B", "C", "D"])
        clustering = load_spec()["clustering"]
        groups = clustermap.numbered_groups(matrix, clustermap.cluster_linkage(matrix, clustering), 2, "rich")
        self.assertEqual(groups.to_dict(), {"A": 2, "B": 2, "C": 1, "D": 1})


class RealDataTests(unittest.TestCase):
    """The real matrix gives the four groups reported in the paper."""

    def test_philippines_group(self):
        chart = load_spec()["charts"]["clustermap"]
        matrix = clustermap.feature_matrix(pd.read_csv(CLUSTER_PATH))
        groups = clustermap.numbered_groups(matrix, clustermap.cluster_linkage(matrix, load_spec()["clustering"]),
                                            chart["groups"], chart["group_order_column"])
        self.assertEqual(sorted(groups.index[groups == groups["PHL"]]),
                         ["IDN", "KHM", "LAO", "MMR", "PHL", "TLS", "VNM"])
        self.assertEqual(sorted(groups.value_counts().tolist()), [1, 4, 5, 7])


class SettingsTests(unittest.TestCase):
    """The spec holds the agreed clustering settings, and the scripts use them."""

    def setUp(self):
        spec = load_spec()
        self.clustering, self.chart = spec["clustering"], spec["charts"]["clustermap"]

    def test_spec_values(self):
        expected = {"distance": "euclidean", "linkage": "ward", "r_method": "ward.D2", "python_method": "ward",
                    "input": "z_scored", "scaling": "none"}
        self.assertEqual(self.clustering, expected)
        # Symmetric limits keep the diverging grey at 0
        self.assertEqual(self.chart["limits"], [-3.5, 3.5])

    def test_linkage_follows_spec(self):
        # cluster_linkage must equal scipy Ward on Euclidean distances
        matrix = clustermap.feature_matrix(pd.read_csv(CLUSTER_PATH))
        np.testing.assert_allclose(clustermap.cluster_linkage(matrix, self.clustering),
                                   linkage(matrix.to_numpy(), method="ward", metric="euclidean"))

    def test_other_scaling_refused(self):
        # The script has no code for extra scaling, so it must refuse it
        with self.assertRaises(ValueError):
            clustermap.check_no_scaling({**self.clustering, "scaling": "row"})
        clustermap.check_no_scaling(self.clustering)  # the agreed settings pass


@unittest.skipIf(shutil.which("Rscript") is None, "Rscript not installed")
class ParityTests(unittest.TestCase):
    """R (hclust ward.D2) and scipy (ward) give the same groups and leaf orders."""

    def test_r_matches_scipy(self):
        # Argument list, no shell; run from the project folder like the scripts
        result = subprocess.run(["Rscript", "-e", R_PARITY], cwd=PROJECT_DIR, capture_output=True,
                                text=True, timeout=120, check=True)
        csv_text, _, orders = result.stdout.partition("ROWS")
        r_groups = pd.read_csv(io.StringIO(csv_text)).set_index("iso3")["group"]
        r_rows, _, r_columns = orders.partition("COLS")

        chart = load_spec()["charts"]["clustermap"]
        matrix = clustermap.feature_matrix(pd.read_csv(CLUSTER_PATH))
        clustering = load_spec()["clustering"]
        row_linkage = clustermap.cluster_linkage(matrix, clustering)
        groups = clustermap.numbered_groups(matrix, row_linkage, chart["groups"], chart["group_order_column"])
        self.assertEqual(r_groups.sort_index().to_dict(), groups.sort_index().to_dict())
        # Leaf orders as drawn by sns.clustermap (scipy dendrogram)
        rows = [matrix.index[i] for i in dendrogram(row_linkage, no_plot=True)["leaves"]]
        columns = [matrix.columns[i] for i in
                   dendrogram(clustermap.cluster_linkage(matrix.T, clustering), no_plot=True)["leaves"]]
        self.assertEqual(r_rows.split(), rows)
        self.assertEqual(r_columns.split(), columns)


if __name__ == "__main__":
    unittest.main()
