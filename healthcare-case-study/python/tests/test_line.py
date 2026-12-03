"""Unit tests for python/viz/line.py (T10 chart 2).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

# Make python/viz importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "viz"))

import line  # noqa: E402


class OthersSummaryTests(unittest.TestCase):
    """The comparison excludes the focus country and skips missing values."""

    def setUp(self):
        self.panel = pd.DataFrame({
            "iso3": ["PHL", "A", "B", "C", "D", "PHL", "A", "B"],
            "year": [2000, 2000, 2000, 2000, 2000, 2001, 2001, 2001],
            "x": [100.0, 1.0, 2.0, 3.0, 4.0, 100.0, 5.0, None],
        })

    def test_focus_excluded(self):
        summary = line.others_summary(self.panel, "x", "PHL")
        row = summary[summary["year"] == 2000].iloc[0]
        # Others are 1, 2, 3, 4: median 2.5; linear quartiles 1.75 and 3.25 (R type 7)
        self.assertEqual((row["median"], row["q1"], row["q3"], row["count"]), (2.5, 1.75, 3.25, 4))

    def test_missing_skipped(self):
        summary = line.others_summary(self.panel, "x", "PHL")
        row = summary[summary["year"] == 2001].iloc[0]
        self.assertEqual((row["median"], row["count"]), (5.0, 1))


class LegendOrderTests(unittest.TestCase):
    """The legend order follows R's grouping, whatever the drawing order."""

    def test_groups_fills_lines_then_dashed_events(self):
        chart = {"band_label": "Band", "comparison_label": "Median", "focus_label": "PH",
                 "events": [{"start": 2019, "end": 2019, "label": "UHC"},
                            {"start": 2020, "end": 2021, "label": "COVID"}]}
        self.assertEqual(line.legend_order(chart), ["Band", "COVID", "Median", "PH", "UHC"])


if __name__ == "__main__":
    unittest.main()
