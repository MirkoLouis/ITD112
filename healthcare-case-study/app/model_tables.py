"""Tables for dashboard page 9 (Predictive Model), read from the committed
outputs in model/results/. The app never imports model/ (scikit-learn and
SHAP are not app dependencies on Community Cloud); it only reads results."""

import pandas as pd

from figure_compare import PROJECT_DIR

RESULTS_DIR = PROJECT_DIR / "model" / "results"
# Display names; a test checks they equal model/train.py's LABELS
MODEL_LABELS = {"baseline": "Mean baseline", "ridge": "Ridge regression", "random_forest": "Random forest",
                "hist_gradient_boosting": "Histogram gradient boosting"}
RESULT_FILES = ["model_data_summary.csv", "model_summary.csv", "importance.csv", "shap_philippines.csv"]


def data_facts() -> dict:
    """Rows, economies, years and complete rows of the model data."""
    summary = pd.read_csv(RESULTS_DIR / "model_data_summary.csv").set_index("item")["value"]
    return {item: int(float(summary[item])) for item in ("rows", "economies", "first_year", "last_year",
                                                         "complete_rows")}


def score_table() -> pd.DataFrame:
    """One row per model: group-fold MAE (mean and sd), RMSE and R squared,
    and the time-holdout MAE and R squared, best group-fold MAE first."""
    summary = pd.read_csv(RESULTS_DIR / "model_summary.csv")
    folds = summary[summary["scheme"] == "group_kfold"].set_index("model")
    holdout = summary[summary["scheme"] == "time_holdout"].set_index("model")
    table = pd.DataFrame({
        "model": [MODEL_LABELS[name] for name in folds.index],
        "MAE, group folds": folds["mae_mean"].to_numpy(), "MAE sd": folds["mae_sd"].to_numpy(),
        "RMSE, group folds": folds["rmse_mean"].to_numpy(), "R², group folds": folds["r2_mean"].to_numpy(),
        "MAE, 2018+ holdout": holdout.loc[folds.index, "mae_mean"].to_numpy(),
        "R², 2018+ holdout": holdout.loc[folds.index, "r2_mean"].to_numpy()})
    return table.sort_values("MAE, group folds", ignore_index=True)


def best_model() -> str:
    """Display name of the model with the lowest group-fold MAE (the one
    SHAP explains), excluding the baseline."""
    table = score_table()
    return table.loc[table["model"] != MODEL_LABELS["baseline"], "model"].iloc[0]


def importance() -> pd.DataFrame:
    """Mean |SHAP| and permutation importance per feature, with ranks."""
    table = pd.read_csv(RESULTS_DIR / "importance.csv")
    return table[["shap_rank", "label", "mean_abs_shap", "permutation_mae_increase", "permutation_rank"]]


def philippines() -> pd.DataFrame:
    """The Philippines' latest row: each feature's value and its SHAP
    contribution, largest effect first."""
    table = pd.read_csv(RESULTS_DIR / "shap_philippines.csv")
    return table.reindex(table["shap"].abs().sort_values(ascending=False).index)[["label", "value", "shap"]]


def result_paths() -> list:
    """Every results file page 9 reads, for the missing-file guard."""
    return [RESULTS_DIR / name for name in RESULT_FILES]
