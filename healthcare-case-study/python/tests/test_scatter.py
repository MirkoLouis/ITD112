"""Unit tests for python/viz/scatter.py (T10 chart 1).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

# Make python/viz importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viz"))

import scatter  # noqa: E402


class LabelRuleTests(unittest.TestCase):
    """The focus country plus the largest absolute residuals are labelled."""

    def points(self):
        # Life expectancy = 10 * log10(spend) + 40 exactly, except C (+5) and D (-3)
        return pd.DataFrame({
            "iso3": ["A", "B", "C", "D", "PHL"],
            "spend": [100.0, 1000.0, 1000.0, 100.0, 10000.0],
            "life": [60.0, 70.0, 75.0, 57.0, 80.0],
        })

    def test_residual_order_and_focus(self):
        points = self.points()
        residuals = scatter.trend_residuals(points, "spend", "life")
        labels = scatter.labelled_iso3(points, residuals, ["PHL"], 2)
        self.assertEqual(labels[0], "PHL")
        self.assertEqual(labels[1:], ["C", "D"])

    def test_focus_not_counted_as_outlier(self):
        points = self.points()
        residuals = pd.Series([0.0, 0.0, 0.0, 0.0, 99.0])  # PHL has the largest residual
        self.assertEqual(scatter.labelled_iso3(points, residuals, ["PHL"], 1), ["PHL", "A"])

    def test_complete_points_drops_missing(self):
        frame = pd.DataFrame({"iso3": ["B", "A"], "x": [1.0, None], "y": [2.0, 3.0]})
        self.assertEqual(scatter.complete_points(frame, "x", "y")["iso3"].tolist(), ["B"])


if __name__ == "__main__":
    unittest.main()
