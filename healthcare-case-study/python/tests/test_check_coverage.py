"""Unit tests for check_coverage.py on synthetic data (no network).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

# Make python/ importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_coverage as cc  # noqa: E402


def long_frame(rows):
    """Build the long economy/series/year/value frame the script uses."""
    return pd.DataFrame(rows, columns=["economy", "series", "year", "value"])


class LatestPopulationTests(unittest.TestCase):
    """latest_population picks each economy's newest non-missing value."""

    def test_uses_newest_non_missing_year(self):
        frame = long_frame([
            ("AAA", "SP.POP.TOTL", 2022, 900_000),
            ("AAA", "SP.POP.TOTL", 2023, None),
            ("BBB", "SP.POP.TOTL", 2022, 2_000_000),
            ("BBB", "SP.POP.TOTL", 2023, 2_100_000),
        ])
        self.assertEqual(cc.latest_population(frame), {"AAA": 900_000, "BBB": 2_100_000})


class SelectCountriesTests(unittest.TestCase):
    """select_countries applies region, aggregate, population and focus rules."""

    economies = [
        {"id": "BIG", "region": "EAS", "aggregate": False},
        {"id": "SML", "region": "EAS", "aggregate": False},
        {"id": "PHL", "region": "EAS", "aggregate": False},
        {"id": "OUT", "region": "ECS", "aggregate": False},
        {"id": "EAS", "region": "", "aggregate": True},
        {"id": "NOP", "region": "EAS", "aggregate": False},
    ]

    def test_filters_and_keeps_focus(self):
        population = {"BIG": 5_000_000, "SML": 100_000, "PHL": 500, "OUT": 9_000_000}
        selected = cc.select_countries(self.economies, population, 1_000_000, "PHL")
        # NOP has no population value, so it cannot pass the threshold
        self.assertEqual(selected, ["BIG", "PHL"])

    def test_threshold_is_strictly_greater(self):
        population = {"BIG": 1_000_000}
        self.assertEqual(cc.select_countries(self.economies, population, 1_000_000, "PHL"), ["PHL"])


class WindowCoverageTests(unittest.TestCase):
    """window_coverage counts countries with any value inside the window."""

    def test_counts_and_missing_lists(self):
        frame = long_frame([
            ("AAA", "X", 2018, 1.0),   # outside the window only
            ("BBB", "X", 2020, 2.0),
            ("CCC", "X", 2023, 3.0),
            ("CCC", "X", 2021, None),
            ("DDD", "X", 2019, None),  # in the window but missing
            ("ZZZ", "X", 2020, 9.0),   # not a selected country
        ])
        result = cc.window_coverage(frame, ["AAA", "BBB", "CCC", "DDD"], ["X", "Y"], 2019, 2023)
        self.assertEqual(result["X"]["countries_with_value"], 2)
        self.assertEqual(result["X"]["coverage_pct"], 50.0)
        self.assertEqual(result["X"]["missing"], ["AAA", "DDD"])
        # A code with no rows at all is fully missing, not an error
        self.assertEqual(result["Y"]["coverage_pct"], 0.0)
        self.assertEqual(result["Y"]["missing"], ["AAA", "BBB", "CCC", "DDD"])


class YearlyCoverageTests(unittest.TestCase):
    """yearly_coverage gives the % of countries with a value in each year."""

    def test_percent_per_year(self):
        frame = long_frame([
            ("AAA", "X", 2000, 1.0),
            ("BBB", "X", 2000, 1.0),
            ("AAA", "X", 2001, None),
            ("BBB", "X", 2001, 4.0),
        ])
        result = cc.yearly_coverage(frame, ["AAA", "BBB", "CCC", "DDD"], ["X"], [2000, 2001, 2002])
        self.assertEqual(result["X"], {2000: 50.0, 2001: 25.0, 2002: 0.0})


class LoadConfigTests(unittest.TestCase):
    """load_config rejects malformed indicator entries."""

    def test_real_config_is_valid(self):
        # Guards against YAML flow-mapping splits such as "per 1,000"
        config = cc.load_config()
        self.assertEqual(len(config["indicators"]), 14)
        self.assertIn("1,000", " ".join(i["unit"] for i in config["indicators"]))

    def test_rejects_unexpected_keys(self):
        with self.assertRaises(ValueError):
            cc.validate_indicators([{"group": "G", "short_name": "s", "wdi_code": "C",
                                     "unit": "per 1", "000 people": None}])

    def test_accepts_optional_dropped_reason(self):
        cc.validate_indicators([{"group": "G", "short_name": "s", "wdi_code": "C",
                                 "unit": "u", "dropped": "below 80% coverage"}])

    def test_nurses_is_dropped_in_real_config(self):
        dropped = [i["short_name"] for i in cc.load_config()["indicators"] if i.get("dropped")]
        self.assertEqual(dropped, ["nurses"])


class KeepFlagTests(unittest.TestCase):
    """is_kept compares the exact count ratio with the threshold."""

    def test_threshold_inclusive(self):
        self.assertTrue(cc.is_kept(4, 5, 80))
        self.assertFalse(cc.is_kept(15, 19, 80))

    def test_does_not_round_up_into_threshold(self):
        # 3999/5000 = 79.98%, which rounds to 80.0 but is below 80
        self.assertFalse(cc.is_kept(3999, 5000, 80))

    def test_empty_country_list_is_not_kept(self):
        self.assertFalse(cc.is_kept(0, 0, 80))


class BuildOutputsTests(unittest.TestCase):
    """build_outputs leaves dropped indicators out of the dictionary only."""

    def test_dropped_indicator_only_in_report(self):
        config = {"coverage_threshold_pct": 80, "indicators": [
            {"group": "G", "short_name": "a", "wdi_code": "A", "unit": "u"},
            {"group": "G", "short_name": "b", "wdi_code": "B", "unit": "u",
             "dropped": "below 80% coverage"},
        ]}
        coverage = {
            "A": {"countries_with_value": 2, "coverage_pct": 100.0, "missing": []},
            "B": {"countries_with_value": 1, "coverage_pct": 50.0, "missing": ["Y"]},
        }
        by_year = {"A": {2000: 100.0}, "B": {2000: 50.0}}
        dictionary, report = cc.build_outputs(config, {"A": "Name A", "B": "Name B"},
                                              coverage, by_year, ["X", "Y"], [2000])
        self.assertEqual([row[0] for row in dictionary], ["a"])
        self.assertEqual([(row[0], row[5], row[6]) for row in report],
                         [("a", "yes", ""), ("b", "no", "Y")])


class WriteCsvTests(unittest.TestCase):
    """write_csv uses LF line endings, matching the rest of the repo."""

    def test_lf_line_endings(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.csv"
            cc.write_csv(path, ["a", "b"], [[1, "x,y"]])
            self.assertEqual(path.read_bytes(), b'a,b\n1,"x,y"\n')


if __name__ == "__main__":
    unittest.main()
