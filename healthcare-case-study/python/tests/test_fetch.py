"""Unit tests for fetch.py on synthetic data (no network).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

# Make python/ importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fetch  # noqa: E402


class CountriesFrameTests(unittest.TestCase):
    """countries_frame keeps real economies and names their groups."""

    def test_drops_aggregates_and_maps_names(self):
        economies = [
            {"id": "PHL", "value": "Philippines", "region": "EAS", "incomeLevel": "LMC", "aggregate": False},
            {"id": "EAS", "value": "East Asia & Pacific", "region": "", "incomeLevel": "", "aggregate": True},
            {"id": "AUS", "value": "Australia", "region": "EAS", "incomeLevel": "HIC", "aggregate": False},
        ]
        frame = fetch.countries_frame(economies, {"EAS": "East Asia & Pacific"},
                                      {"LMC": "Lower middle income", "HIC": "High income"})
        self.assertEqual(list(frame.columns), ["iso3", "country", "region", "income_group"])
        self.assertEqual(frame["iso3"].tolist(), ["AUS", "PHL"])
        self.assertEqual(frame.loc[frame["iso3"] == "PHL", "income_group"].item(), "Lower middle income")

    def test_strips_padding_from_api_names(self):
        # The API returns some names with a trailing space, e.g. "Latin America & Caribbean "
        economies = [{"id": "ABW", "value": "Aruba ", "region": "LCN", "incomeLevel": "HIC", "aggregate": False}]
        frame = fetch.countries_frame(economies, {"LCN": "Latin America & Caribbean "}, {"HIC": "High income"})
        self.assertEqual(frame.iloc[0].tolist(), ["ABW", "Aruba", "Latin America & Caribbean", "High income"])


class ToWideTests(unittest.TestCase):
    """to_wide builds the full country-year grid with one column per code."""

    def test_full_grid_and_column_order(self):
        long = pd.DataFrame([
            ("PHL", "B", 2000, 2.0),
            ("PHL", "A", 2001, 1.5),
            ("AUS", "A", 2000, 9.0),
            ("ZZZ", "A", 2000, 7.0),   # not a listed country: ignored
            ("AUS", "B", 2001, None),  # missing value stays empty
        ], columns=["economy", "series", "year", "value"])
        countries = pd.DataFrame({"iso3": ["AUS", "PHL"], "country": ["Australia", "Philippines"]})
        wide = fetch.to_wide(long, countries, [2000, 2001], ["A", "B"])
        self.assertEqual(list(wide.columns), ["iso3", "country", "year", "A", "B"])
        self.assertEqual(len(wide), 4)  # 2 countries x 2 years, even where all values are missing
        self.assertEqual(wide[["iso3", "year"]].values.tolist(),
                         [["AUS", 2000], ["AUS", 2001], ["PHL", 2000], ["PHL", 2001]])
        phl_2001 = wide[(wide["iso3"] == "PHL") & (wide["year"] == 2001)]
        self.assertEqual(phl_2001["A"].item(), 1.5)
        self.assertTrue(pd.isna(phl_2001["B"].item()))


class RenvVersionTests(unittest.TestCase):
    """renv_package_version reads a pinned R package version from renv.lock."""

    def test_reads_version_and_handles_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            lock = Path(folder) / "renv.lock"
            lock.write_text('{"Packages": {"WDI": {"Package": "WDI", "Version": "2.8.0"}}}')
            self.assertEqual(fetch.renv_package_version(lock, "WDI"), "2.8.0")
            self.assertIsNone(fetch.renv_package_version(lock, "dplyr"))
            self.assertIsNone(fetch.renv_package_version(Path(folder) / "absent.lock", "WDI"))

    def test_real_lockfile_pins_wdi(self):
        self.assertIsNotNone(fetch.renv_package_version(fetch.RENV_LOCK, "WDI"))


class SnapshotPathTests(unittest.TestCase):
    """The raw snapshot is named by date and never overwritten by default."""

    def test_paths_use_the_date(self):
        paths = fetch.snapshot_paths(Path("/x"), "2026-12-03")
        self.assertEqual(paths["data"].name, "wdi_2026-12-03.csv")
        self.assertEqual(paths["countries"].name, "wdi_countries_2026-12-03.csv")
        self.assertEqual(paths["manifest"].name, "wdi_2026-12-03.manifest.json")

    def test_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            paths = fetch.snapshot_paths(Path(folder), "2026-12-03")
            paths["data"].write_text("existing")
            with self.assertRaises(FileExistsError):
                fetch.ensure_new(paths, force=False)
            fetch.ensure_new(paths, force=True)  # --force allows it


if __name__ == "__main__":
    unittest.main()
