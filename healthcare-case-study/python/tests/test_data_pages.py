"""Tests for dashboard pages 1 (Dataset) and 2 (Preparation), T16 part 1.

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
APP_DIR = PROJECT_DIR / "app"
sys.path.insert(0, str(APP_DIR))

import dataset_tables  # noqa: E402


class TableTests(unittest.TestCase):
    """The page tables match the files and the cleaning log."""

    def test_processed_summary(self):
        rows = dict(zip(dataset_tables.processed_summary()["file"], dataset_tables.processed_summary()["rows"]))
        # Row counts stated in docs/cleaning_log.md
        self.assertEqual(rows, {"data/processed/panel_all.csv": 5208, "data/processed/panel_eap.csv": 456,
                                "data/processed/xsec_eap.csv": 19, "data/processed/cluster_matrix.csv": 17})

    def test_economies(self):
        table = dataset_tables.economies()
        self.assertEqual(len(table), 19)
        outside = sorted(table.loc[table["in cluster map"] != "yes", "iso3"])
        self.assertEqual(outside, ["HKG", "PRK"])

    def test_missing_cells_match_log(self):
        # docs/cleaning_log.md: "493 of 5,928 indicator cells ... are empty"
        missing = dataset_tables.missing_by_economy()
        self.assertEqual((int(missing.values.sum()), missing.shape), (493, (19, 13)))

    def test_coverage_includes_dropped_indicator(self):
        table = dataset_tables.coverage_decisions().set_index("short_name")
        self.assertEqual(table.loc["nurses", "keep"], "no")
        self.assertEqual((table["keep"] == "yes").sum(), 13)

    def test_cleaning_log_without_title(self):
        text = dataset_tables.cleaning_log()
        self.assertFalse(text.startswith("# "))
        self.assertIn("#### Missing Values", text)

    def test_cleaning_log_headings_nest_under_subheader(self):
        # Every log heading is h4 or smaller, below the page's h3 "Cleaning steps performed"
        levels = [len(line) - len(line.lstrip("#")) for line in dataset_tables.cleaning_log().splitlines()
                  if line.startswith("#")]
        self.assertTrue(levels)
        self.assertGreaterEqual(min(levels), 4)

    def test_snapshot_is_the_configured_one(self):
        # The pages describe the snapshot the cleaning scripts read, not the newest file
        config = dataset_tables.project_config()
        self.assertEqual(dataset_tables.manifest(config)["file"], f"wdi_{config['raw_snapshot']}.csv")

    def test_description_table(self):
        table = dataset_tables.dataset_description(dataset_tables.project_config()).set_index("item")
        self.assertEqual(list(table.index), ["Source", "Licence", "Access", "Snapshot", "Period", "Records",
                                             "Variables", "Region filter", "Why these indicators"])
        self.assertIn("5,208 country-years (217 economies)", table.loc["Records", "description"])
        self.assertIn("456 (19 economies)", table.loc["Records", "description"])
        self.assertTrue(table.loc["Variables", "description"].startswith("13 indicators in 5 groups"))

    def test_downloads_exist(self):
        files = dataset_tables.download_files(dataset_tables.project_config())
        self.assertEqual(len(files), 7)  # raw snapshot, countries, manifest, 4 processed
        # Every offered file exists and stays inside the project's data folder
        for label, path in files:
            self.assertTrue(path.is_file(), label)
            self.assertTrue(path.resolve().is_relative_to((PROJECT_DIR / "data").resolve()), label)

    def test_processed_files_match_cleaning(self):
        # The app's list must name exactly the files the cleaning scripts write
        sys.path.insert(0, str(PROJECT_DIR / "python"))
        import check_clean_match
        self.assertEqual(sorted(dataset_tables.PROCESSED_FILES), sorted(check_clean_match.FILES))


class GuardTests(unittest.TestCase):
    """A missing project file stops the page with a message naming it."""

    def test_missing_file_message(self):
        from streamlit.testing.v1 import AppTest
        script = (
            "import sys\n"
            f"sys.path.insert(0, {str(APP_DIR)!r})\n"
            "from pathlib import Path\n"
            "from figure_compare import PROJECT_DIR, stop_if_missing\n"
            "import streamlit as st\n"
            "stop_if_missing([PROJECT_DIR / 'docs' / 'no_such_file.csv'])\n"
            "st.write('not reached')\n"
        )
        app = AppTest.from_string(script).run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertIn("docs/no_such_file.csv", app.error[0].value)
        self.assertNotIn("not reached", [block.value for block in app.markdown])

    def test_required_files_exist(self):
        for path in dataset_tables.required_files(dataset_tables.project_config()):
            self.assertTrue(path.is_file(), path)


class PageTests(unittest.TestCase):
    """Both pages render their sections without errors or placeholders."""

    def test_pages(self):
        from streamlit.testing.v1 import AppTest
        expected = {"pages/1_Dataset.py": ["Dataset description", "Processed files", "East Asia and Pacific economies", "Data dictionary",
                                           "Indicator selection", "Downloads"],
                    "pages/2_Preparation.py": ["Missing data by economy and indicator", "Cleaning steps performed"]}
        # Each page through the router, as a sidebar click
        for page, subheaders in expected.items():
            with self.subTest(page):
                app = AppTest.from_file(str(APP_DIR / "Home.py")).run(timeout=30)
                app.switch_page(page).run(timeout=60)
                self.assertEqual(len(app.exception), 0)
                self.assertEqual([info.value for info in app.info], [])
                self.assertEqual([block.value for block in app.subheader], subheaders)


if __name__ == "__main__":
    unittest.main()
