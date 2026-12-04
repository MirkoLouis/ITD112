"""Shared model data, validation splits and scoring (ITD105, T12).

Reads config/model.yaml and data/processed/panel_all.csv. T12's
prepare.py and T13's model scripts both use these functions, so every
model is scored on exactly the same rows, folds and metrics.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold

PROJECT_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_DIR / "config" / "model.yaml"
PROCESSED_DIR = PROJECT_DIR / "data" / "processed"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
# Metric name in config/model.yaml -> function(actual, predicted)
METRICS = {
    "mae": mean_absolute_error,
    "rmse": lambda actual, predicted: float(np.sqrt(mean_squared_error(actual, predicted))),
    "r2": r2_score,
}


def load_model_config(path: Path = CONFIG_PATH) -> dict:
    """Read the model settings and check the keys the scripts rely on."""
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    required = {"data", "target", "group_column", "features", "min_features_present", "validation", "metrics"}
    missing = required - config.keys()
    # Fail early with a clear message instead of a KeyError later
    if missing:
        raise KeyError(f"config/model.yaml is missing: {', '.join(sorted(missing))}")
    missing_validation = {"group_folds", "holdout_start_year"} - config["validation"].keys()
    # Nested validation settings are checked the same way
    if missing_validation:
        raise KeyError(f"config/model.yaml validation is missing: {', '.join(sorted(missing_validation))}")
    # An empty feature list would only fail deep inside scikit-learn
    if not config["features"]:
        raise ValueError("config/model.yaml lists no features")
    unknown = set(config["metrics"]) - METRICS.keys()
    # Only metrics this module can compute are allowed
    if unknown:
        raise ValueError(f"config/model.yaml has unknown metrics: {', '.join(sorted(unknown))}")
    return config


def model_frame(panel: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Rows with the target and at least min_features_present features,
    sorted by economy and year; other columns are dropped."""
    features, target = config["features"], config["target"]
    has_target = panel[target].notna()
    enough = panel[features].notna().sum(axis=1) >= config["min_features_present"]
    keep = [config["group_column"], "year", target, *features]
    return panel.loc[has_target & enough, keep].sort_values([config["group_column"], "year"], ignore_index=True)


def load_model_frame(config: dict) -> pd.DataFrame:
    """The model frame built from the processed file named in the config."""
    return model_frame(pd.read_csv(PROCESSED_DIR / f"{config['data']}.csv"), config)


def group_fold_ids(frame: pd.DataFrame, config: dict) -> pd.Series:
    """Fold number (0 to k-1) of each economy under GroupKFold, so no
    economy is in both the training and the test rows of a fold."""
    folds = GroupKFold(n_splits=config["validation"]["group_folds"])
    groups = frame[config["group_column"]]
    fold_of_row = np.empty(len(frame), dtype=int)
    # Each split's test rows get that split's number
    for number, (_, test_rows) in enumerate(folds.split(frame, groups=groups)):
        fold_of_row[test_rows] = number
    return pd.Series(fold_of_row, index=frame.index, name="fold")


def splits(frame: pd.DataFrame, config: dict) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """Every evaluation split as (name, train rows, test rows): the k group
    folds, then the time holdout (train before holdout_start_year, test
    from it onward)."""
    fold = group_fold_ids(frame, config)
    result = []
    # Group folds: test on one fold's economies, train on the rest
    for number in sorted(fold.unique()):
        result.append((f"group_fold_{number + 1}", np.flatnonzero(fold != number), np.flatnonzero(fold == number)))
    start = config["validation"]["holdout_start_year"]
    result.append(("time_holdout", np.flatnonzero(frame["year"] < start), np.flatnonzero(frame["year"] >= start)))
    return result


def score(actual, predicted, metrics: list[str]) -> dict:
    """The configured metrics (names in METRICS) of the predictions."""
    return {name: METRICS[name](actual, predicted) for name in metrics}


def evaluate_with_predictions(make_model, frame: pd.DataFrame, config: dict,
                              pass_groups: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit a fresh model from make_model() on each split's training rows
    and score it on the test rows. Returns one score row per split (with
    the tuned parameters when the model is a search), and every test
    row's prediction (split, economy, year, actual, predicted) for
    residual plots. pass_groups gives fit() the training rows' economies,
    which a grouped inner search (GridSearchCV + GroupKFold) needs."""
    features, target, group = config["features"], config["target"], config["group_column"]
    rows, predictions = [], []
    # A new model per split, so nothing learned on one split leaks into another
    for name, train, test in splits(frame, config):
        fit_arguments = {"groups": frame.loc[train, group].to_numpy()} if pass_groups else {}
        model = make_model().fit(frame.loc[train, features], frame.loc[train, target], **fit_arguments)
        predicted = model.predict(frame.loc[test, features])
        # A search reports the parameters it chose on this split's training rows
        params = {"params": str(model.best_params_)} if hasattr(model, "best_params_") else {}
        rows.append({"split": name, "n_train": len(train), "n_test": len(test),
                     **score(frame.loc[test, target], predicted, config["metrics"]), **params})
        predictions.append(pd.DataFrame({"split": name, group: frame.loc[test, group].to_numpy(),
                                         "year": frame.loc[test, "year"].to_numpy(),
                                         "actual": frame.loc[test, target].to_numpy(), "predicted": predicted}))
    return pd.DataFrame(rows), pd.concat(predictions, ignore_index=True)


def evaluate(make_model, frame: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Score rows only (see evaluate_with_predictions)."""
    return evaluate_with_predictions(make_model, frame, config)[0]


def summarize(results: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    """Mean and standard deviation of each metric over the group folds,
    plus the time holdout as its own row."""
    folds = results[results["split"].str.startswith("group_fold_")]
    summary = [{"scheme": "group_kfold", **{f"{m}_mean": folds[m].mean() for m in metrics},
                **{f"{m}_sd": folds[m].std(ddof=1) for m in metrics}}]
    holdout = results[results["split"] == "time_holdout"].iloc[0]
    summary.append({"scheme": "time_holdout", **{f"{m}_mean": holdout[m] for m in metrics},
                    **{f"{m}_sd": np.nan for m in metrics}})
    return pd.DataFrame(summary)


def write_table(frame: pd.DataFrame, name: str) -> None:
    """Write a results table to model/results/ with 6-decimal numbers and
    LF line endings, and report its size."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(RESULTS_DIR / name, index=False, float_format="%.6f", lineterminator="\n")
    print(f"Wrote model/results/{name}: {len(frame)} rows")


def model_first(frame: pd.DataFrame) -> pd.DataFrame:
    """The frame with its "model" column moved to the front."""
    return frame[["model", *[column for column in frame.columns if column != "model"]]]
