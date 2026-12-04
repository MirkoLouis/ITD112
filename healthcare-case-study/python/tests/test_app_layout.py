"""Tests for the dashboard layout (T11): navigation, theme and routing.

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import tomllib
import unittest
from pathlib import Path

import yaml

PROJECT_DIR = Path(__file__).resolve().parents[2]
APP_DIR = PROJECT_DIR / "app"
sys.path.insert(0, str(APP_DIR))

import navigation  # noqa: E402


class NavigationTests(unittest.TestCase):
    """Every page file is in the sidebar exactly once, and nothing else is."""

    def test_pages_listed_once(self):
        listed = [file for _, file, _, _ in navigation.page_entries()]
        on_disk = sorted(f"pages/{path.name}" for path in (APP_DIR / "pages").glob("*.py"))
        self.assertEqual(len(listed), len(set(listed)))
        self.assertEqual(sorted(listed), on_disk)

    def test_titles_unique(self):
        titles = [title for _, _, title, _ in navigation.page_entries()]
        self.assertEqual(len(titles), len(set(titles)))


class ThemeTests(unittest.TestCase):
    """The dashboard theme uses the plot spec's colours."""

    def test_theme_matches_plot_spec(self):
        theme = tomllib.loads((APP_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
        colors = yaml.safe_load((PROJECT_DIR / "config" / "plot_spec.yaml").read_text(encoding="utf-8"))["colors"]
        self.assertEqual((theme["primaryColor"], theme["backgroundColor"], theme["textColor"]),
                         (colors["focus"], colors["surface"], colors["text"]))

    def test_page_spacing_tightened(self):
        # Streamlit's defaults are 6rem above the first line and 10rem after the last
        theme = tomllib.loads((APP_DIR / ".streamlit" / "config.toml").read_text(encoding="utf-8"))["theme"]
        self.assertEqual((theme["paddingTop"], theme["paddingBottom"]), ("1rem", "2rem"))


class RoutingTests(unittest.TestCase):
    """The router opens on the overview, and every page runs through it."""

    def test_every_page_runs(self):
        from streamlit.testing.v1 import AppTest
        home = str(APP_DIR / "Home.py")
        # Each registered page, as a sidebar click selects it. (AppTest's
        # switch_page renders only the page script, not the entrypoint's
        # shared elements, so the footer is checked on the default run.)
        for _, file, title, _ in navigation.page_entries():
            with self.subTest(title):
                app = AppTest.from_file(home).run(timeout=30)
                app.switch_page(file).run(timeout=60)
                self.assertEqual(len(app.exception), 0)
                self.assertTrue(app.title, "every page has a title")

    def test_overview_is_default(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(APP_DIR / "Home.py")).run(timeout=30)
        self.assertEqual(app.title[0].value, "Healthcare System Indicators and Health Outcomes")
        questions = [block for block in app.markdown if block.value[:3] in {f"**{n}" for n in range(1, 10)}]
        self.assertEqual(len(questions), 5)  # the plan's 5 research questions
        self.assertFalse(any("stub" in warning.value.lower() for warning in app.warning))
        footer = [caption.value for caption in app.caption if "CC BY 4.0" in caption.value]
        self.assertEqual(len(footer), 1)  # shared footer
        self.assertTrue(footer[0].startswith("Group 2, Healthcare and Public Health Data."))



class ScopeTests(unittest.TestCase):
    """The overview's headline numbers match the processed data."""

    def test_study_scope(self):
        import eda_tables
        self.assertEqual(eda_tables.study_scope(), {"economies": 19, "cluster_economies": 17, "first_year": 2000,
                                                    "last_year": 2023, "indicators": 13})

    def test_page_title_lookup(self):
        self.assertEqual(navigation.page_title("pages/6_Heatmap.py"), "Heatmap")
        with self.assertRaises(KeyError):
            navigation.page_title("pages/missing.py")


if __name__ == "__main__":
    unittest.main()
