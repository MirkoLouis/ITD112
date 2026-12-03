"""Unit tests for python/eda.py and app/eda_tables.py (T14).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

# Make python/ and app/ importable without turning them into packages
PYTHON_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PYTHON_DIR))
sys.path.insert(0, str(PYTHON_DIR.parent / "app"))

import eda  # noqa: E402
import eda_tables  # noqa: E402


def dictionary() -> pd.DataFrame:
    """Data dictionary rows for the toy indicator x."""
    return pd.DataFrame({"short_name": ["x"], "description": ["Thing"], "unit": ["units"]}).set_index("short_name")


class DescriptiveTests(unittest.TestCase):
    """Statistics skip missing values; tied extremes are all named."""

    def test_stats_and_ties(self):
        xsec = pd.DataFrame({"country": ["A", "B", "C", "D", "E"], "x": [1.0, 4.0, 4.0, 2.0, None]})
        row = eda.descriptive_table(xsec, ["x"], dictionary()).iloc[0]
        self.assertEqual((row["n"], row["missing"], row["mean"], row["median"]), (4, 1, 2.75, 3.0))
        # Linear quartiles of 1, 2, 4, 4 (R type 7)
        self.assertEqual((row["q1"], row["q3"]), (1.75, 4.0))
        self.assertEqual((row["min_economy"], row["max_economy"]), ("A", "B; C"))


class MissingTests(unittest.TestCase):
    """Missing cells are counted over the whole panel."""

    def test_counts_and_never_reported(self):
        panel = pd.DataFrame({"iso3": ["AAA", "AAA", "BBB", "BBB"], "x": [1.0, None, None, None]})
        row = eda.missing_table(panel, ["x"]).iloc[0]
        self.assertEqual((row["missing_cells"], row["total_cells"], row["missing_pct"], row["never_reported"]),
                         (3, 4, 75.0, "BBB"))


class FocusTests(unittest.TestCase):
    """The focus economy is ranked by value and left out of the median."""

    def test_rank_and_median(self):
        xsec = pd.DataFrame({"iso3": ["PHL", "A", "B", "C"], "x": [5.0, 9.0, 1.0, 3.0],
                             "x_year": [2023, 2023, 2022, 2021]})
        row = eda.focus_table(xsec, ["x"], "PHL").iloc[0]
        self.assertEqual((row["value"], row["year"], row["others_median"], row["rank_highest_first"],
                          row["tied_with"], row["economies"]), (5.0, 2023, 3.0, 2, 0, 4))

    def test_tie_counted(self):
        xsec = pd.DataFrame({"iso3": ["PHL", "A", "B"], "x": [9.0, 9.0, 1.0], "x_year": [2023, 2023, 2023]})
        row = eda.focus_table(xsec, ["x"], "PHL").iloc[0]
        self.assertEqual((row["rank_highest_first"], row["tied_with"]), (1, 1))

    def test_missing_focus_value(self):
        xsec = pd.DataFrame({"iso3": ["PHL", "A"], "x": [None, 2.0], "x_year": [None, 2023]})
        self.assertTrue(pd.isna(eda.focus_table(xsec, ["x"], "PHL").iloc[0]["rank_highest_first"]))


class ObservationTests(unittest.TestCase):
    """Rank wording for the page's observations."""

    def test_ordinal(self):
        self.assertEqual([eda_tables.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21, 22, 111)],
                         ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "111th"])

    def test_rank_position(self):
        positions = [eda_tables.rank_position(rank, 18, 2) for rank in (1, 2, 3, 17, 18)]
        self.assertEqual(positions, ["highest", "2nd highest", None, "2nd lowest", "lowest"])

    def test_rank_position_ties(self):
        # Ties share the best rank; a tied bottom block counts from its last member
        self.assertEqual(eda_tables.rank_position(1, 18, 2, tied_with=1), "tied for highest")
        self.assertEqual(eda_tables.rank_position(17, 18, 2, tied_with=1), "tied for lowest")
        self.assertEqual(eda_tables.rank_position(16, 18, 2, tied_with=1), "tied for 2nd lowest")

    def test_focus_extremes_skips_middle_and_missing(self):
        philippines = pd.DataFrame({"indicator": ["a", "b", "c"], "value": [9.0, 5.0, None],
                                    "year": [2023, 2023, None], "others_median": [3.0, 5.0, 4.0],
                                    "rank_highest_first": [1, 5, None], "tied_with": [0, 0, None],
                                    "economies": [10, 10, 9]})
        descriptive = pd.DataFrame({"indicator": ["a", "b", "c"], "description": ["A", "B", "C"]})
        lines = eda_tables.focus_extremes(philippines, descriptive)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("A: the Philippines has the highest value of 10 economies"))


class PageHelperTests(unittest.TestCase):
    """Loading, sizes and the spread and completeness observations."""

    def setUp(self):
        self.descriptive = pd.DataFrame({
            "indicator": ["a", "b"], "description": ["A", "B"], "n": [3, 2], "missing": [0, 1],
            "mean": [10.0, 10.0], "sd": [1.0, 20.0], "min": [9.0, 1.0], "max": [11.0, 40.0],
            "min_economy": ["X", "Y"], "max_economy": ["Z", "X; Z"]})
        self.missing = pd.DataFrame({"indicator": ["a", "b"], "missing_cells": [0, 9],
                                     "total_cells": [72, 72], "missing_pct": [0.0, 12.5]})

    def test_missing_table_file_returns_none(self):
        # An empty docs folder: the page must get None and show its placeholder
        original = eda_tables.DOCS_DIR
        with tempfile.TemporaryDirectory() as folder:
            eda_tables.DOCS_DIR = Path(folder)
            try:
                self.assertIsNone(eda_tables.load_tables())
            finally:
                eda_tables.DOCS_DIR = original

    def test_panel_size(self):
        self.assertEqual(eda_tables.panel_size(self.descriptive, self.missing), (3, 24, 72))

    def test_widest_spread_orders_by_cv(self):
        lines = eda_tables.widest_spread(self.descriptive, count=1)
        self.assertEqual(lines, ["B: values range from 1.00 (Y) to 40.00 (X; Z); "
                                 "the standard deviation is 200% of the mean."])

    def test_least_complete(self):
        self.assertEqual(eda_tables.least_complete(self.missing, self.descriptive),
                         "B is the least complete series over time: 9 of 72 country-years (12.5%) are missing.")


if __name__ == "__main__":
    unittest.main()
