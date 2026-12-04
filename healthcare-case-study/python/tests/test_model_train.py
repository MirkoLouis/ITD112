"""Unit tests for model/train.py (T13 part 1, ITD105).

Run from healthcare-case-study/:
    .venv/bin/python -m unittest discover -s python/tests
"""

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.model_selection import GridSearchCV, GroupKFold

# Make model/ importable without turning it into a package
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model"))

import common  # noqa: E402
import train  # noqa: E402


def toy_frame() -> tuple[pd.DataFrame, dict]:
    """12 economies x 4 years, y = 50 + 5a + noise, b has gaps; a config
    with tiny grids so the nested search runs in seconds."""
    generator = np.random.default_rng(1)
    rows = []
    # Each economy gets its own level of a
    for index in range(12):
        for year in range(2016, 2020):
            a = index + generator.normal(scale=0.1)
            rows.append({"iso3": f"E{index:02d}", "year": year, "y": 50 + 5 * a + generator.normal(scale=0.5),
                         "a": a, "b": np.nan if (index + year) % 3 == 0 else float(year - 2016)})
    config = {"target": "y", "group_column": "iso3", "features": ["a", "b"], "min_features_present": 1,
              "validation": {"group_folds": 3, "holdout_start_year": 2019}, "metrics": ["mae", "rmse", "r2"],
              "tuning": {"inner_group_folds": 2, "random_state": 0},
              "models": {"ridge": {"ridge__alpha": [0.1, 10.0]},
                         "random_forest": {"random_forest__min_samples_leaf": [1, 3]},
                         "hist_gradient_boosting": {"hist_gradient_boosting__max_leaf_nodes": [7]}}}
    return pd.DataFrame(rows), config


class SpyRegressor(BaseEstimator, RegressorMixin):
    """Predicts the training mean and records the row labels of every fit."""

    fits: list = []

    def __init__(self, unused: int = 0):
        self.unused = unused

    def fit(self, features, target):
        """Remember which rows this fit saw."""
        SpyRegressor.fits.append(set(features.index))
        self.mean_ = float(np.mean(target))
        return self

    def predict(self, features):
        """The training mean for every row."""
        return np.full(len(features), self.mean_)


class LeakageTests(unittest.TestCase):
    """The inner search never sees an outer test row, and refits on exactly
    the outer training rows (nested CV)."""

    def test_inner_fits_stay_in_outer_training_rows(self):
        frame, config = toy_frame()
        SpyRegressor.fits = []
        factory = lambda: GridSearchCV(SpyRegressor(), {"unused": [0, 1]}, cv=GroupKFold(n_splits=2), n_jobs=1)
        common.evaluate_with_predictions(factory, frame, config, pass_groups=True)
        outer = common.splits(frame, config)
        fits_per_split = 2 * 2 + 1  # 2 candidates x 2 inner folds, then the refit
        self.assertEqual(len(SpyRegressor.fits), fits_per_split * len(outer))
        # Check each outer split's block of fits
        for number, (name, train, test) in enumerate(outer):
            block = SpyRegressor.fits[number * fits_per_split:(number + 1) * fits_per_split]
            train_rows, test_rows = set(frame.index[train]), set(frame.index[test])
            for rows in block:
                self.assertFalse(rows & test_rows, name)
                self.assertTrue(rows <= train_rows, name)
            self.assertEqual(block[-1], train_rows, name)  # the refit uses all outer training rows
            # Inner fits leave out whole economies of the outer training rows
            for rows in block[:-1]:
                left_out = train_rows - rows
                kept = set(frame.loc[list(rows), "iso3"])
                self.assertFalse(kept & set(frame.loc[list(left_out), "iso3"]), name)


class SearchTests(unittest.TestCase):
    """Every configured grid addresses its pipeline, with a grouped inner CV."""

    def test_real_grids_match_pipelines(self):
        config = common.load_model_config()
        # set_params fails on a grid key the pipeline doesn't have
        for name, grid in config["models"].items():
            model = train.pipeline(name, 0)
            model.set_params(**{key: values[0] for key, values in grid.items()})

    def test_inner_cv_is_grouped(self):
        config = common.load_model_config()
        search = train.make_search("ridge", config)()
        self.assertIsInstance(search.cv, GroupKFold)
        self.assertEqual(search.cv.n_splits, config["tuning"]["inner_group_folds"])

    def test_unknown_model_refused(self):
        with self.assertRaises(ValueError):
            train.pipeline("svm", 0)


class RunTests(unittest.TestCase):
    """The nested run beats the baseline on learnable toy data."""

    def test_run_all_and_summary(self):
        frame, config = toy_frame()
        scores, predictions = train.run_all(frame, config)
        self.assertEqual(sorted(scores["model"].unique()),
                         ["baseline", "hist_gradient_boosting", "random_forest", "ridge"])
        # 3 group folds + holdout per model, and the searches report their choice
        self.assertEqual(len(scores), 4 * 4)
        self.assertTrue(scores.loc[scores["model"] == "ridge", "params"].str.contains("ridge__alpha").all())
        self.assertEqual(len(predictions), int(scores["n_test"].sum()))
        summary = train.summary_table(scores, config["metrics"]).set_index(["model", "scheme"])
        # y depends on a almost linearly, so Ridge must be far better than the mean
        self.assertLess(summary.loc[("ridge", "group_kfold"), "mae_mean"],
                        summary.loc[("baseline", "group_kfold"), "mae_mean"] / 3)


if __name__ == "__main__":
    unittest.main()
