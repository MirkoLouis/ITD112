"""Tests for dashboard page 9 (Predictive Model), T16 part 2: the page
renders, its labels match the model code, and every number in its
interpretation text is recomputed from model/results/.

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parents[2]
APP_DIR = PROJECT_DIR / "app"
RESULTS_DIR = PROJECT_DIR / "model" / "results"
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(PROJECT_DIR / "model"))

import model_tables  # noqa: E402


def text() -> str:
    """Page 9's interpretation text."""
    return (APP_DIR / "content" / "09_predictive_model.md").read_text(encoding="utf-8")


class LabelTests(unittest.TestCase):
    """The app's model names match the training script's."""

    def test_labels_match_train(self):
        import train
        self.assertEqual(model_tables.MODEL_LABELS, train.LABELS)


class FactTests(unittest.TestCase):
    """Every number in the text matches the results files."""

    def setUp(self):
        summary = pd.read_csv(RESULTS_DIR / "model_summary.csv")
        self.folds = summary[summary["scheme"] == "group_kfold"].set_index("model")
        self.holdout = summary[summary["scheme"] == "time_holdout"].set_index("model")
        self.content = text()

    def test_scores(self):
        forest, baseline = self.folds.loc["random_forest"], self.folds.loc["baseline"]
        self.assertIn(f"{forest['mae_mean']:.2f} years (R² {forest['r2_mean']:.2f}), against "
                      f"{baseline['mae_mean']:.2f} years", self.content)
        self.assertIn(f"Gradient boosting ({self.folds.loc['hist_gradient_boosting', 'mae_mean']:.2f}) and Ridge "
                      f"regression ({self.folds.loc['ridge', 'mae_mean']:.2f})", self.content)
        holdout = self.holdout.loc["random_forest"]
        self.assertIn(f"error is lower, {holdout['mae_mean']:.2f} years (R² {holdout['r2_mean']:.2f})", self.content)
        self.assertLess(holdout["mae_mean"], self.folds.loc["random_forest", "mae_mean"])  # "lower"
        # "more than halves": every model's error is below half the baseline's
        self.assertTrue((self.folds.drop("baseline")["mae_mean"] < baseline["mae_mean"] / 2).all())

    def test_importance(self):
        table = pd.read_csv(RESULTS_DIR / "importance.csv").set_index("feature")
        shap = table["mean_abs_shap"]
        self.assertIn(f"basic sanitation ({shap['sanit_basic']:.2f} years), basic drinking water "
                      f"({shap['water_basic']:.2f}), GDP per capita ({shap['gdp_pc_ppp_log10']:.2f}) and health "
                      f"spending per capita ({shap['che_pc_log10']:.2f})", self.content)
        self.assertEqual(list(table.sort_values("shap_rank").index[:4]),
                         ["sanit_basic", "water_basic", "gdp_pc_ppp_log10", "che_pc_log10"])
        self.assertTrue((table["shap_rank"] == table["permutation_rank"]).all())  # "same order"
        self.assertIn(f"out-of-pocket share ({shap['oop_share']:.2f}) and health spending as a share of GDP "
                      f"({shap['che_gdp']:.2f})", self.content)

    def test_philippines(self):
        # The listed contributions are exactly the top 5 by absolute value, in order
        rows = pd.read_csv(RESULTS_DIR / "shap_philippines.csv")
        top = rows.reindex(rows["shap"].abs().sort_values(ascending=False).index)["feature"].head(5).tolist()
        self.assertEqual(top, ["sanit_basic", "gdp_pc_ppp_log10", "water_basic", "physicians", "che_pc_log10"])
        self.assertIn("**The 5 largest contributions by absolute value:**", self.content)
        summary = pd.read_csv(RESULTS_DIR / "shap_philippines_summary.csv").iloc[0]
        rows = pd.read_csv(RESULTS_DIR / "shap_philippines.csv").set_index("feature")
        self.assertIn(f"### The Philippines, {int(summary['year'])}", self.content)
        self.assertIn(f"Predicted {summary['prediction']:.2f} years, actual {summary['actual']:.2f}", self.content)
        self.assertIn(f"average prediction of {summary['base_value']:.2f} years", self.content)
        expected = [f"basic sanitation ({rows.loc['sanit_basic', 'value']:.0f}% of people) adds "
                    f"{rows.loc['sanit_basic', 'shap']:.2f} years",
                    f"GDP per capita subtracts {-rows.loc['gdp_pc_ppp_log10', 'shap']:.2f}",
                    f"basic drinking water ({rows.loc['water_basic', 'value']:.0f}%) adds "
                    f"{rows.loc['water_basic', 'shap']:.2f}",
                    f"the missing physicians figure subtracts {-rows.loc['physicians', 'shap']:.2f}",
                    f"health spending per capita subtracts {-rows.loc['che_pc_log10', 'shap']:.2f}"]
        # One bullet per contribution, in the stated order
        for line in expected:
            self.assertIn(line, self.content)
        self.assertIn("This prediction is in-sample", self.content)
        self.assertTrue(pd.isna(rows.loc["physicians", "value"]))  # "missing"

    def test_confounding(self):
        screening = pd.read_csv(RESULTS_DIR / "screening.csv").set_index("feature")
        self.assertEqual(screening.loc["gdp_pc_ppp_log10", "most_correlated_feature"], "che_pc_log10")
        self.assertIn(f"(Spearman {screening.loc['gdp_pc_ppp_log10', 'spearman_with_it']:.2f} on the rows where both "
                      "are present)", self.content)

    def test_caveat_numbers(self):
        frame_facts = pd.read_csv(RESULTS_DIR / "model_data_summary.csv").set_index("item")["value"]
        self.assertIn(f"physicians most of all, {frame_facts['missing_pct_physicians']:.1f}% of rows", self.content)
        missing = frame_facts[[item for item in frame_facts.index if item.startswith("missing_pct_")]]
        self.assertEqual(missing.idxmax(), "missing_pct_physicians")  # "most of all"
        years = int(frame_facts["last_year"]) - int(frame_facts["first_year"]) + 1
        self.assertIn(f"up to {years} years of one economy", self.content)


class PageTests(unittest.TestCase):
    """Page 9 renders its sections, figures and text without errors."""

    def test_page(self):
        from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(APP_DIR / "Home.py")).run(timeout=30)
        app.switch_page("pages/9_Predictive_Model.py").run(timeout=60)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual([info.value for info in app.info], [])  # every figure and the text were found
        headings = [block.value for block in app.subheader]
        # The page's three sections (figure headings sit between them)
        for heading in ["Model comparison", "What drives the predictions (random forest, SHAP)",
                        "The Philippines' prediction explained"]:
            self.assertIn(heading, headings)


if __name__ == "__main__":
    unittest.main()
