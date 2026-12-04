"""T13 (ITD105) part 1: train and compare the models against the baseline.

Each model is a GridSearchCV over a pipeline. The grid comes from
config/model.yaml, and an inner GroupKFold runs on each outer training
split only (nested cross-validation). The outer splits from
model/common.py (5 group folds plus the 2018 time holdout) give the
reported scores, so no economy is tuned or scored on its own data.

Writes to model/results/:

    model_scores.csv    every model (and the mean baseline) on every split,
                        with the parameters each search chose
    model_summary.csv   mean and sd over the group folds, and the holdout
    predictions.csv     out-of-split predictions of every model
and figures/model/model_comparison.png.

Run from healthcare-case-study/:
    .venv/bin/python model/train.py
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from common import (PROJECT_DIR, evaluate_with_predictions, load_model_config, load_model_frame, model_first,
                    summarize, write_table)

# Shared chart helpers (colours, size, save) from python/viz
sys.path.insert(0, str(PROJECT_DIR / "python" / "viz"))
from plot_spec import add_caption, apply_theme, load_spec, marker_area, new_figure  # noqa: E402

MODEL_FIGURES_DIR = PROJECT_DIR / "figures" / "model"
LABELS = {"baseline": "Mean baseline", "ridge": "Ridge regression", "random_forest": "Random forest",
          "hist_gradient_boosting": "Histogram gradient boosting"}


def pipeline(name: str, random_state: int) -> Pipeline:
    """The untuned pipeline for a model name; its last step is named after
    the model, so the config's grid keys (<name>__<param>) address it."""
    # Ridge needs complete, scaled inputs: impute inside the fold, keep
    # a missing-value indicator per feature, then standardize
    if name == "ridge":
        return Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)),
                         ("scale", StandardScaler()), ("ridge", Ridge())])
    # The tree models take NaN as they are
    if name == "random_forest":
        return Pipeline([("random_forest", RandomForestRegressor(n_estimators=300, random_state=random_state))])
    if name == "hist_gradient_boosting":
        return Pipeline([("hist_gradient_boosting",
                          HistGradientBoostingRegressor(max_iter=300, early_stopping=False,
                                                        random_state=random_state))])
    raise ValueError(f"No pipeline for model {name!r}")


def make_search(name: str, config: dict):
    """A factory for the model's grid search with a grouped inner CV, so
    evaluate() can build a fresh, unfitted search for every outer split."""
    tuning = config["tuning"]
    grid = config["models"][name]

    def build() -> GridSearchCV:
        """One unfitted search (the inner folds need fit(groups=...))."""
        return GridSearchCV(pipeline(name, tuning["random_state"]), grid,
                            cv=GroupKFold(n_splits=tuning["inner_group_folds"]),
                            scoring="neg_mean_absolute_error", n_jobs=-1)
    return build


def run_all(frame: pd.DataFrame, config: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Scores and predictions of the baseline and every configured model."""
    scores, predictions = [], []
    runs = [("baseline", lambda: DummyRegressor(strategy="mean"), False)]
    runs += [(name, make_search(name, config), True) for name in config["models"]]
    # Same outer splits for every model, so the scores are comparable
    for name, factory, grouped in runs:
        model_scores, model_predictions = evaluate_with_predictions(factory, frame, config, pass_groups=grouped)
        scores.append(model_scores.assign(model=name))
        predictions.append(model_predictions.assign(model=name))
        print(f"{name}: group-fold MAE {model_scores[model_scores['split'] != 'time_holdout']['mae'].mean():.3f}")
    return pd.concat(scores, ignore_index=True), pd.concat(predictions, ignore_index=True)


def summary_table(scores: pd.DataFrame, metrics: list[str]) -> pd.DataFrame:
    """Each model's group-fold mean and sd, and its holdout score."""
    tables = [summarize(group, metrics).assign(model=name) for name, group in scores.groupby("model", sort=False)]
    return model_first(pd.concat(tables, ignore_index=True))


def comparison_figure(summary: pd.DataFrame, frame: pd.DataFrame, config: dict, spec: dict, path: Path) -> None:
    """Dot plot of MAE per model: group-fold mean with a +-1 sd bar, and
    the time holdout, offset slightly so neither hides the other; the
    best model is at the top. Legend text comes from the config and data."""
    colors, validation = spec["colors"], config["validation"]
    folds = summary[summary["scheme"] == "group_kfold"].sort_values("mae_mean", ascending=False)
    holdout = summary[summary["scheme"] == "time_holdout"].set_index("model").loc[folds["model"]]
    positions = np.arange(len(folds))
    offset = 0.12  # rows apart, so close fold and holdout scores both show
    fig, ax = new_figure(spec)
    ax.errorbar(folds["mae_mean"], positions + offset, xerr=folds["mae_sd"], fmt="o", color=colors["focus"],
                markersize=spec["figure"]["point_size_pt"], capsize=4,
                label=f"{validation['group_folds']} group folds by economy (mean, ±1 sd)")
    ax.scatter(holdout["mae_mean"], positions - offset, marker="D", s=marker_area(spec), color=colors["comparison"],
               zorder=3, label=f"Time holdout ({validation['holdout_start_year']} to {frame['year'].max()})")
    ax.set_yticks(list(positions), [LABELS[name] for name in folds["model"]])
    ax.set_xlim(left=0)
    ax.set_ylim(-0.6, len(folds) - 0.4)  # half a row of padding at each end
    ax.set(xlabel="Mean absolute error of predicted life expectancy (years)", ylabel=None)
    ax.set_title("Model Comparison: Prediction Error for Life Expectancy", loc="left")
    # Legend below the plot, as in the other charts, clear of the points
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False)
    add_caption(fig, "Lower is better. Hyperparameters tuned by a grouped inner cross-validation on each training "
                     f"split only. {len(frame):,} country-years from {frame['iso3'].nunique()} economies, "
                     f"{frame['year'].min()} to {frame['year'].max()}.", spec)
    fig.get_layout_engine().set(rect=(0.01, 0.06, 0.98, 0.92))  # small side and top margins
    MODEL_FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=spec["figure"]["dpi"])
    plt.close(fig)


def main() -> int:
    """Train, score and compare every model, then write the outputs."""
    # Rows, splits and settings shared with T12
    config = load_model_config()
    frame = load_model_frame(config)
    scores, predictions = run_all(frame, config)
    summary = summary_table(scores, config["metrics"])

    # Tables, then the comparison figure in the shared chart style
    write_table(model_first(scores), "model_scores.csv")
    write_table(summary, "model_summary.csv")
    write_table(model_first(predictions), "predictions.csv")
    spec = load_spec()
    apply_theme(spec)
    comparison_figure(summary, frame, config, spec, MODEL_FIGURES_DIR / "model_comparison.png")
    print("Wrote figures/model/model_comparison.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
