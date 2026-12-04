"""Unit tests for model/explain.py (T13 part 2, ITD105).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import RandomForestRegressor

# Make model/ importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model"))

import explain  # noqa: E402
from plot_spec import load_spec  # noqa: E402  (explain puts python/viz on the path)


class SelectionTests(unittest.TestCase):
    """The explained model is the best non-baseline one by group-fold MAE."""

    def test_best_model_name(self):
        summary = pd.DataFrame({
            "model": ["baseline", "ridge", "random_forest", "random_forest"],
            "scheme": ["group_kfold", "group_kfold", "group_kfold", "time_holdout"],
            "mae_mean": [1.0, 3.0, 2.5, 0.5]})
        # The baseline's 1.0 and the holdout's 0.5 must not win
        self.assertEqual(explain.best_model_name(summary), "random_forest")

    def test_feature_labels(self):
        spec = load_spec()
        self.assertEqual(explain.feature_labels(["che_pc_log10", "dpt3"], spec),
                         ["Health spending per capita (log10)", "DPT3 immunization"])


class ShapTests(unittest.TestCase):
    """Parallel chunks give the same exact values as one call, and add up."""

    def setUp(self):
        generator = np.random.default_rng(0)
        features = pd.DataFrame(generator.normal(size=(120, 3)), columns=["a", "b", "c"])
        features.loc[generator.random(120) < 0.2, "b"] = np.nan  # gaps, as in the real data
        target = 2 * features["a"] + features["c"].fillna(0)
        self.features = features
        self.model = RandomForestRegressor(n_estimators=20, random_state=0).fit(features, target)

    def test_parallel_equals_serial(self):
        parallel = explain.shap_values(self.model, self.features, chunks=4)
        serial = shap.TreeExplainer(self.model)(self.features)
        np.testing.assert_allclose(parallel.values, serial.values)
        np.testing.assert_allclose(parallel.base_values, serial.base_values)

    def test_additivity(self):
        explanation = explain.shap_values(self.model, self.features, chunks=3)
        total = explanation.values.sum(axis=1) + explanation.base_values
        np.testing.assert_allclose(total, self.model.predict(self.features), atol=1e-8)


class PermutationLeakageTests(unittest.TestCase):
    """Each fold's importance is scored only on economies its model never
    trained on, and every row is scored exactly once."""

    def test_scored_rows_are_unseen_economies(self):
        generator = np.random.default_rng(2)
        frame = pd.DataFrame({"iso3": np.repeat([f"E{i}" for i in range(9)], 3),
                              "year": np.tile([2016, 2017, 2018], 9)})
        frame["a"], frame["y"] = generator.normal(size=27), generator.normal(size=27)
        config = {"target": "y", "group_column": "iso3", "features": ["a"],
                  "validation": {"group_folds": 3, "holdout_start_year": 2018}, "tuning": {"random_state": 0}}
        fitted, scored = [], []

        class Spy:
            """Stands in for the tuned search: records its training rows."""

            def fit(self, features, target, groups=None):
                fitted.append(set(features.index))
                return self

        def spy_importance(model, features, target, **_):
            """Records the scored rows instead of permuting."""
            scored.append(set(features.index))
            return type("Result", (), {"importances_mean": np.zeros(features.shape[1])})()

        originals = explain.make_search, explain.permutation_importance
        explain.make_search = lambda name, cfg: Spy
        explain.permutation_importance = spy_importance
        try:
            explain.permutation_table("random_forest", frame, config)
        finally:
            explain.make_search, explain.permutation_importance = originals
        self.assertEqual(len(fitted), 3)  # the 3 group folds; the time holdout is skipped
        # No economy is both trained on and scored within a fold
        for train_rows, test_rows in zip(fitted, scored):
            self.assertFalse(set(frame.loc[list(train_rows), "iso3"]) & set(frame.loc[list(test_rows), "iso3"]))
        self.assertEqual(sorted(set().union(*scored)), list(range(len(frame))))


class SeededRngTests(unittest.TestCase):
    """Plots get a fixed seed, and the global generator is restored after."""

    def test_seed_and_restore(self):
        np.random.seed(123)
        expected_after = np.random.random()
        np.random.seed(123)
        with explain.seeded_global_rng(0):
            inside = np.random.random()
        self.assertEqual(np.random.random(), expected_after)  # state restored, not reseeded
        with explain.seeded_global_rng(0):
            self.assertEqual(np.random.random(), inside)  # same draws every time


class ImportanceTests(unittest.TestCase):
    """Both importances are ranked, 1 = most important."""

    def test_ranks(self):
        explanation = shap.Explanation(values=np.array([[1.0, -3.0, 0.5], [-1.0, 3.0, 0.5]]),
                                       feature_names=["a", "b", "c"])
        permutation = pd.Series([0.2, 0.9, 0.1], index=["a", "b", "c"])
        table = explain.importance_table(explanation, permutation, ["a", "b", "c"], ["A", "B", "C"])
        self.assertEqual(table["feature"].tolist(), ["b", "a", "c"])
        self.assertEqual(table["shap_rank"].tolist(), [1, 2, 3])
        self.assertEqual(table["permutation_rank"].tolist(), [1, 2, 3])


class StyleTests(unittest.TestCase):
    """SHAP's private style hook still exists (a SHAP upgrade could drop it)."""

    def test_spec_colors_applied(self):
        from shap.plots._style import get_style, load_default_style, set_style
        spec = load_spec()
        try:
            explain.use_spec_colors(spec)
            self.assertEqual(get_style().primary_color_positive, spec["colors"]["diverging"]["high"])
        finally:
            set_style(load_default_style())  # leave SHAP's defaults for other tests


if __name__ == "__main__":
    unittest.main()
