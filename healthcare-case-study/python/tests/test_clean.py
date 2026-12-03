"""Unit tests for clean.py on synthetic data (no network, no snapshot).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import math
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

# Make python/ importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import clean  # noqa: E402

NAN = float("nan")


class ConfigKeyTests(unittest.TestCase):
    """load_config names a missing cleaning key instead of a later KeyError."""

    def test_missing_cleaning_key_is_reported(self):
        from wdi_common import CONFIG_PATH, load_config

        text = CONFIG_PATH.read_text(encoding="utf-8")
        broken = "\n".join(line for line in text.splitlines() if not line.startswith("raw_snapshot:"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "indicators.yaml"
            path.write_text(broken, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "raw_snapshot"):
                load_config(path)


class SelectEapTests(unittest.TestCase):
    """select_eap applies region, latest population and focus rules."""

    def test_region_population_and_focus(self):
        countries = pd.DataFrame({
            "iso3": ["AUS", "FJI", "PHL", "FRA"],
            "region": ["East Asia & Pacific"] * 3 + ["Europe & Central Asia"],
        })
        raw = pd.DataFrame({
            "iso3": ["AUS", "AUS", "FJI", "FJI", "PHL", "FRA"],
            "year": [2022, 2023, 2022, 2023, 2023, 2023],
            "SP.POP.TOTL": [26e6, NAN, 0.9e6, 0.95e6, 115e6, 68e6],
        })
        # AUS: latest value is 2022 (2023 missing); FJI under 1M; FRA other region
        self.assertEqual(clean.select_eap(countries, raw, "East Asia & Pacific", 1_000_000, "PHL"),
                         ["AUS", "PHL"])

    def test_focus_kept_even_if_small(self):
        countries = pd.DataFrame({"iso3": ["PHL"], "region": ["East Asia & Pacific"]})
        raw = pd.DataFrame({"iso3": ["PHL"], "year": [2023], "SP.POP.TOTL": [10.0]})
        self.assertEqual(clean.select_eap(countries, raw, "East Asia & Pacific", 1_000_000, "PHL"), ["PHL"])


class Log10Tests(unittest.TestCase):
    """add_log10 adds <name>_log10 and leaves missing or non-positive empty."""

    def test_values_and_gaps(self):
        frame = pd.DataFrame({"che_pc": [1000.0, NAN, 0.0]})
        result = clean.add_log10(frame, ["che_pc"])
        self.assertEqual(result["che_pc_log10"].iloc[0], 3.0)
        self.assertTrue(math.isnan(result["che_pc_log10"].iloc[1]))
        self.assertTrue(math.isnan(result["che_pc_log10"].iloc[2]))


class LatestValuesTests(unittest.TestCase):
    """latest_values takes each indicator's newest value inside the window."""

    def test_per_indicator_year(self):
        panel = pd.DataFrame({
            "iso3": ["AAA"] * 4, "country": ["A"] * 4, "region": ["R"] * 4, "income_group": ["I"] * 4,
            "year": [2018, 2019, 2022, 2023],
            "x": [1.0, 2.0, 3.0, NAN],      # latest in window: 2022
            "y": [9.0, NAN, NAN, NAN],      # only outside the window: empty
        })
        xsec = clean.latest_values(panel, ["x", "y"], 2019, 2023)
        row = xsec.iloc[0]
        self.assertEqual(list(xsec.columns), ["iso3", "country", "region", "income_group",
                                              "x", "x_year", "y", "y_year"])
        self.assertEqual((row["x"], row["x_year"]), (3.0, 2022))
        self.assertTrue(math.isnan(row["y"]) and pd.isna(row["y_year"]))


class ClusterMatrixTests(unittest.TestCase):
    """cluster_matrix keeps complete rows and z-scores with the sample sd."""

    def test_complete_rows_and_zscore(self):
        xsec = pd.DataFrame({
            "iso3": ["A", "B", "C", "D"], "country": list("abcd"), "region": ["R"] * 4,
            "income_group": ["I"] * 4,
            "f": [1.0, 2.0, 3.0, 100.0], "g": [10.0, 20.0, 30.0, NAN],
        })
        matrix = clean.cluster_matrix(xsec, ["f", "g"])
        self.assertEqual(matrix["iso3"].tolist(), ["A", "B", "C"])  # D dropped: g missing
        # f over A..C is 1, 2, 3: mean 2, sample sd 1
        self.assertEqual(matrix["f"].tolist(), [-1.0, 0.0, 1.0])
        self.assertEqual(matrix["g"].tolist(), [-1.0, 0.0, 1.0])


class FormatTests(unittest.TestCase):
    """Values are written exactly as the R script writes them."""

    def test_format_value(self):
        self.assertEqual(clean.format_value(72.939), "72.939000")
        self.assertEqual(clean.format_value(NAN), "")
        self.assertEqual(clean.format_value(-1e-9), "-0.000000")

    def test_write_frame_bytes(self):
        frame = pd.DataFrame({"iso3": ["HKG"], "country": ["Hong Kong SAR, China"],
                              "year": [2020], "x": [1.5], "x_year": [pd.NA]})
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "out.csv"
            clean.write_frame(frame, path, integer_columns=["year", "x_year"])
            self.assertEqual(path.read_bytes(),
                             b'iso3,country,year,x,x_year\nHKG,"Hong Kong SAR, China",2020,1.500000,\n')


if __name__ == "__main__":
    unittest.main()
