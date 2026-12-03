"""Tests for the T15 interpretation text (app/content/*.md) and the pages
that show it.

The fact tests recompute key numbers from the processed files and check
that the text still states them, so the text cannot silently drift from
the data. Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

# Make app/ importable without turning it into a package
PROJECT_DIR = Path(__file__).resolve().parents[2]
APP_DIR = PROJECT_DIR / "app"
sys.path.insert(0, str(APP_DIR))

import figure_compare  # noqa: E402

PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
PAGES = {"4_Scatterplot.py": "04_scatterplot", "5_Line_Plot.py": "05_line_plot", "6_Heatmap.py": "06_heatmap",
         "7_Cluster_Map.py": "07_cluster_map", "8_R_vs_Python.py": "08_r_vs_python"}


def text(name: str) -> str:
    """The interpretation file's text."""
    return figure_compare.content_path(name).read_text(encoding="utf-8")


class ContentPathTests(unittest.TestCase):
    """Content files resolve inside app/content only."""

    def test_traversal_refused(self):
        with self.assertRaises(ValueError):
            figure_compare.content_path("../../README")

    def test_every_page_has_its_file(self):
        for name in PAGES.values():
            self.assertTrue(figure_compare.content_path(name).is_file(), name)


class PageTests(unittest.TestCase):
    """Pages 4 to 8 render their text without errors or placeholders."""

    def test_pages_render(self):
        from streamlit.testing.v1 import AppTest
        # Each page is run headlessly from the app folder, as Streamlit does
        for page, name in PAGES.items():
            app = AppTest.from_file(str(APP_DIR / "pages" / page)).run(timeout=30)
            self.assertEqual(len(app.exception), 0, page)
            self.assertEqual([info.value for info in app.info], [], page)
            rendered = "\n".join(block.value for block in app.markdown)
            self.assertIn(text(name).splitlines()[0].strip(), rendered, page)


class FactTests(unittest.TestCase):
    """Numbers in the text match the data."""

    @classmethod
    def setUpClass(cls):
        cls.xsec = pd.read_csv(PROCESSED_DIR / "xsec_eap.csv")
        cls.panel = pd.read_csv(PROCESSED_DIR / "panel_eap.csv")

    def test_scatter_trend(self):
        points = self.xsec.dropna(subset=["che_pc", "life_exp"])
        slope, intercept = np.polyfit(np.log10(points["che_pc"]), points["life_exp"], 1)
        r = np.corrcoef(np.log10(points["che_pc"]), points["life_exp"])[0, 1]
        philippines = points[points["iso3"] == "PHL"].iloc[0]
        residual = philippines["life_exp"] - (intercept + slope * np.log10(philippines["che_pc"]))
        content = text("04_scatterplot")
        self.assertIn(f"by {slope:.1f} years for each tenfold increase", content)
        self.assertIn(f"Pearson r = {r:.2f} (R² = {r ** 2:.2f})", content)
        self.assertIn(f"{-residual:.1f} years below the trend line", content)

    def test_line_values(self):
        philippines = self.panel[self.panel["iso3"] == "PHL"].set_index("year")
        content = text("05_line_plot")
        peak_year = int(philippines["oop_share"].idxmax())
        self.assertIn(f"peak of {philippines['oop_share'].max():.1f}% in {peak_year}", content)
        self.assertIn(f"from {philippines.loc[2020, 'life_exp']:.1f} in 2020 to "
                      f"{philippines.loc[2021, 'life_exp']:.1f} in 2021", content)

    def test_heatmap_count(self):
        columns = list(pd.read_csv(PROJECT_DIR / "docs" / "data_dictionary.csv")["short_name"])
        matrix = self.xsec[columns].corr("spearman").to_numpy()
        lower = matrix[np.tril_indices_from(matrix, k=-1)]
        self.assertIn(f"{int((np.abs(lower) >= 0.7).sum())} of the {len(lower)} pairs", text("06_heatmap"))

    def test_heatmap_top_pairs(self):
        # The listed pairs are the eight largest by absolute value, in order
        columns = list(pd.read_csv(PROJECT_DIR / "docs" / "data_dictionary.csv")["short_name"])
        matrix = self.xsec[columns].corr("spearman").to_numpy()
        rows, cols = np.tril_indices_from(matrix, k=-1)
        top = sorted(matrix[rows, cols], key=abs, reverse=True)[:8]
        listed = [line for line in text("06_heatmap").splitlines() if line.startswith("  - ")][:8]
        stated = [float(line.rsplit("(", 1)[1].rstrip(");.").replace("\u2212", "-")) for line in listed]
        self.assertEqual(stated, [round(value, 2) for value in top])

    def test_line_medians(self):
        others = self.panel[self.panel["iso3"] != "PHL"].groupby("year")
        content = text("05_line_plot")
        life = others["life_exp"].median()
        self.assertIn(f"rose from {life[2000]:.1f} to {life[2023]:.1f}", content)
        oop = others["oop_share"].median()
        self.assertIn(f"from {oop[2019]:.1f}% in 2019 to {oop[2021]:.1f}% in 2021", content)
        self.assertIn(f"fell from {oop[2000]:.1f}% to {oop[2023]:.1f}%", content)

    def test_cluster_group_means(self):
        # Group 3 is the Philippines' group in the cluster map
        cluster = pd.read_csv(PROCESSED_DIR / "cluster_matrix.csv").set_index("iso3").iloc[:, 3:]
        group = cluster.loc[["IDN", "KHM", "LAO", "MMR", "PHL", "TLS", "VNM"]].mean()
        content = text("07_cluster_map")
        self.assertIn(f"under-5 {group['u5_mort']:.2f}, maternal {group['mat_mort']:.2f}", content)
        difference = cluster.loc["PHL"] - group
        self.assertIn(f"maternal mortality is below it ({difference['mat_mort']:.2f})".replace("-", "\u2212"),
                      content)

    def test_line_counts(self):
        # Page 8's table must match the scripts as committed
        content = text("08_r_vs_python")
        pairs = {"Scatterplot": ("R/10_scatter.R", "python/viz/scatter.py"),
                 "Line plot": ("R/11_line.R", "python/viz/line.py"),
                 "Heatmap": ("R/12_heatmap.R", "python/viz/heatmap.py"),
                 "Cluster map": ("R/13_clustermap.R", "python/viz/clustermap.py"),
                 "Shared helpers": ("R/plot_spec.R", "python/viz/plot_spec.py")}
        # One table row per chart: "| name | R lines | Python lines |"
        for name, (r_file, python_file) in pairs.items():
            counts = [len((PROJECT_DIR / f).read_text(encoding="utf-8").splitlines()) for f in (r_file, python_file)]
            self.assertIn(f"| {name} | {counts[0]} | {counts[1]} |", content)


if __name__ == "__main__":
    unittest.main()
