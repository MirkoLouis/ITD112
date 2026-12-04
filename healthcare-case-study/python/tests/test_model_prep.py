"""Unit tests for model/common.py and model/prepare.py (T12, ITD105).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline

# Make model/ importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model"))

import common  # noqa: E402
import prepare  # noqa: E402


def toy_config(folds: int = 2) -> dict:
    """Settings for the toy frames: two features, year 2018 holdout."""
    return {"data": "unused", "target": "y", "group_column": "iso3", "features": ["a", "b"],
            "min_features_present": 1, "validation": {"group_folds": folds, "holdout_start_year": 2018},
            "metrics": ["mae", "rmse", "r2"]}


def toy_panel() -> pd.DataFrame:
    """Four economies over 2016-2019 with a few gaps."""
    rows = []
    # Economy index drives the values so folds differ
    for index, iso3 in enumerate(["AAA", "BBB", "CCC", "DDD"]):
        for year in range(2016, 2020):
            rows.append({"iso3": iso3, "year": year, "y": 60.0 + index + (year - 2016),
                         "a": float(index), "b": float(year - 2016)})
    panel = pd.DataFrame(rows)
    panel.loc[0, ["a", "b"]] = np.nan   # AAA 2016: no features at all
    panel.loc[1, "a"] = np.nan          # AAA 2017: one feature left
    panel.loc[5, "y"] = np.nan          # BBB 2017: no target
    return panel


class ModelFrameTests(unittest.TestCase):
    """Rows need the target and at least one feature."""

    def test_filtering(self):
        frame = common.model_frame(toy_panel(), toy_config())
        self.assertEqual(len(frame), 14)  # 16 minus the featureless row and the targetless row
        self.assertEqual(list(frame.columns), ["iso3", "year", "y", "a", "b"])
        self.assertTrue(frame["a"].isna().any())  # partial rows are kept for imputation


class SplitTests(unittest.TestCase):
    """Group folds never share an economy; the holdout splits on year."""

    def setUp(self):
        self.config = toy_config()
        self.frame = common.model_frame(toy_panel(), self.config)

    def test_group_folds_disjoint(self):
        group_splits = [split for split in common.splits(self.frame, self.config) if split[0] != "time_holdout"]
        self.assertEqual(len(group_splits), 2)
        # Each economy appears on one side only, and every row is tested once
        for _, train, test in group_splits:
            self.assertFalse(set(self.frame.loc[train, "iso3"]) & set(self.frame.loc[test, "iso3"]))
        tested = np.concatenate([test for _, _, test in group_splits])
        self.assertEqual(sorted(tested), list(range(len(self.frame))))

    def test_time_holdout(self):
        name, train, test = common.splits(self.frame, self.config)[-1]
        self.assertEqual(name, "time_holdout")
        self.assertTrue((self.frame.loc[train, "year"] < 2018).all())
        self.assertTrue((self.frame.loc[test, "year"] >= 2018).all())


class EvaluateTests(unittest.TestCase):
    """The mean baseline is scored per split and summarized."""

    def test_baseline_and_summary(self):
        config = toy_config()
        frame = common.model_frame(toy_panel(), config)
        results = common.evaluate(lambda: DummyRegressor(strategy="mean"), frame, config)
        self.assertEqual(results["split"].tolist(), ["group_fold_1", "group_fold_2", "time_holdout"])
        # The holdout's baseline predicts the training mean for every test row
        _, train, test = common.splits(frame, config)[-1]
        expected = np.abs(frame.loc[test, "y"] - frame.loc[train, "y"].mean()).mean()
        self.assertAlmostEqual(results.iloc[-1]["mae"], expected)
        summary = common.summarize(results, config["metrics"])
        self.assertEqual(summary["scheme"].tolist(), ["group_kfold", "time_holdout"])
        self.assertAlmostEqual(summary.iloc[0]["mae_mean"], results.iloc[:2]["mae"].mean())

    def test_score_perfect(self):
        self.assertEqual(common.score([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], ["mae", "rmse", "r2"]),
                         {"mae": 0.0, "rmse": 0.0, "r2": 1.0})

    def test_pipeline_with_missing_features(self):
        # T13's Ridge setup: imputation fitted inside each training split
        config = toy_config()
        frame = common.model_frame(toy_panel(), config)
        self.assertTrue(frame[config["features"]].isna().any().any())
        results, predictions = common.evaluate_with_predictions(
            lambda: make_pipeline(SimpleImputer(strategy="median"), Ridge()), frame, config)
        self.assertTrue(results[["mae", "rmse", "r2"]].notna().all().all())
        # One prediction per test row of every split, tagged with economy and year
        self.assertEqual(len(predictions), int(results["n_test"].sum()))
        self.assertEqual(list(predictions.columns), ["split", "iso3", "year", "actual", "predicted"])


class ScreeningTests(unittest.TestCase):
    """VIF is about 1 for unrelated columns and large for collinear ones."""

    def test_vif(self):
        generator = np.random.default_rng(0)
        x = generator.normal(size=500)
        frame = pd.DataFrame({"x": x, "near_x": x + generator.normal(scale=0.1, size=500),
                              "other": generator.normal(size=500)})
        inflation = prepare.vif(frame)
        self.assertGreater(inflation["x"], 50)
        self.assertLess(inflation["other"], 1.1)


class RealDataTests(unittest.TestCase):
    """The real model frame and screening table have the expected shape."""

    def test_frame_and_screening(self):
        config = common.load_model_config()
        frame = common.load_model_frame(config)
        self.assertEqual((len(frame), frame["iso3"].nunique()), (5157, 216))
        table = prepare.screening(frame, config)
        self.assertEqual(table["feature"].tolist(), config["features"])
        self.assertEqual(list(table.columns), ["feature", "spearman_with_target", "most_correlated_feature",
                                               "spearman_with_it", "vif"])


class ConfigTests(unittest.TestCase):
    """The real config has the plan's 8 features and validation settings."""

    def test_real_config(self):
        config = common.load_model_config()
        self.assertEqual(len(config["features"]), 8)
        self.assertNotIn("u5_mort", config["features"])  # target proxies stay out
        self.assertEqual(config["validation"], {"group_folds": 5, "holdout_start_year": 2018})

    def test_bad_configs_refused(self):
        # Each broken copy of the real config must fail at load time
        base = common.CONFIG_PATH.read_text(encoding="utf-8")
        broken = {
            "validation key": base.replace("  holdout_start_year: 2018", ""),
            "no features": base.replace("features:\n", "features: []\nunused:\n"),
            "unknown metric": base.replace("metrics: [mae, rmse, r2]", "metrics: [mae, mape]"),
        }
        with tempfile.TemporaryDirectory() as folder:
            # Write each broken copy and expect a clear error
            for name, text in broken.items():
                path = Path(folder) / "model.yaml"
                path.write_text(text, encoding="utf-8")
                with self.subTest(name), self.assertRaises((KeyError, ValueError)):
                    common.load_model_config(path)


if __name__ == "__main__":
    unittest.main()
