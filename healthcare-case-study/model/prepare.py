"""T12 (ITD105): model data, feature screening, validation splits and the
mean baseline.

Writes to model/results/:

    model_data_summary.csv  rows, economies and missing share per feature
    screening.csv           per feature: Spearman correlation with the target,
                            the strongest Spearman correlation with another
                            feature (both on pairwise-complete rows), and the
                            VIF (on the rows with all features)
    cv_folds.csv            the GroupKFold fold of each economy
    baseline_scores.csv     the mean predictor on every split
    baseline_summary.csv    its mean and sd over the group folds, and the
                            time holdout

Run from healthcare-case-study/:
    .venv/bin/python model/prepare.py
"""

import sys

import numpy as np
import pandas as pd
from sklearn.dummy import DummyRegressor

from common import RESULTS_DIR, evaluate, group_fold_ids, load_model_config, load_model_frame, summarize


def data_summary(frame: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Rows, economies, years and the missing share of each feature.
    Counts are written as whole numbers, percentages with decimals."""
    rows = [{"item": "rows", "value": len(frame)},
            {"item": "economies", "value": frame[config["group_column"]].nunique()},
            {"item": "first_year", "value": int(frame["year"].min())},
            {"item": "last_year", "value": int(frame["year"].max())},
            {"item": "complete_rows", "value": int(frame[config["features"]].notna().all(axis=1).sum())}]
    # One line per feature with its missing percentage
    for feature in config["features"]:
        rows.append({"item": f"missing_pct_{feature}", "value": f"{100 * frame[feature].isna().mean():.6f}"})
    return pd.DataFrame(rows)


def vif(complete: pd.DataFrame) -> pd.Series:
    """Variance inflation factor of each column: 1 / (1 - R squared) of a
    least-squares fit of that column on all the others plus an intercept."""
    values = {}
    # Regress each column on the rest
    for column in complete.columns:
        others = np.column_stack([np.ones(len(complete)), complete.drop(columns=column).to_numpy()])
        target = complete[column].to_numpy()
        coefficients, *_ = np.linalg.lstsq(others, target, rcond=None)
        residual = target - others @ coefficients
        r_squared = 1 - residual @ residual / ((target - target.mean()) @ (target - target.mean()))
        values[column] = 1 / (1 - r_squared)
    return pd.Series(values)


def screening(frame: pd.DataFrame, config: dict) -> pd.DataFrame:
    """Per feature: Spearman with the target (pairwise rows), the most
    correlated other feature, and the VIF on complete cases."""
    features, target = config["features"], config["target"]
    # Spearman on pairwise-complete rows; the diagonal is masked out
    correlation = frame[[target, *features]].corr(method="spearman")
    between = correlation.loc[features, features].where(~np.eye(len(features), dtype=bool))
    # VIF needs every feature, so it uses the complete rows only
    inflation = vif(frame[features].dropna())
    rows = []
    # Each feature's row: target link, strongest feature link, VIF
    for feature in features:
        partner = between[feature].abs().idxmax()
        rows.append({"feature": feature, "spearman_with_target": correlation.loc[feature, target],
                     "most_correlated_feature": partner, "spearman_with_it": between.loc[feature, partner],
                     "vif": inflation[feature]})
    return pd.DataFrame(rows)


def write(frame: pd.DataFrame, name: str) -> None:
    """Write a results table with 6-decimal numbers and LF line endings."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(RESULTS_DIR / name, index=False, float_format="%.6f", lineterminator="\n")
    print(f"Wrote model/results/{name}: {len(frame)} rows")


def main() -> int:
    """Build the model frame and write the T12 tables."""
    # Model rows and settings
    config = load_model_config()
    frame = load_model_frame(config)

    # Folds per economy (one fold each), screening and the mean baseline
    folds = (frame.assign(fold=group_fold_ids(frame, config) + 1)
             .groupby(config["group_column"], as_index=False)["fold"].first())
    baseline = evaluate(lambda: DummyRegressor(strategy="mean"), frame, config)

    write(data_summary(frame, config), "model_data_summary.csv")
    write(screening(frame, config), "screening.csv")
    write(folds, "cv_folds.csv")
    write(baseline, "baseline_scores.csv")
    write(summarize(baseline, config["metrics"]), "baseline_summary.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
