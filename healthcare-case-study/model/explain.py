"""T13 (ITD105) part 2: explain the best model with SHAP and check it with
permutation importance.

The best model is the one with the lowest group-fold MAE in
model/results/model_summary.csv (written by model/train.py). It is tuned
again on all rows with the same grouped grid search, then explained:

    figures/model/shap_beeswarm.png             every feature's SHAP values
    figures/model/shap_dependence_spending.png  SHAP of health spending
                                                per capita against its value
    figures/model/shap_waterfall_philippines.png  the Philippines' latest
                                                prediction, feature by feature
    model/results/importance.csv   mean |SHAP| (final model, all rows) and
                                   permutation importance (MAE increase on
                                   each group fold's test economies, with
                                   that fold's tuned model), with ranks
    model/results/shap_philippines.csv  the Philippines' latest row: value
                                   and SHAP contribution of each feature
    model/results/shap_philippines_summary.csv  that row's year, actual
                                   value, average prediction and prediction

SHAP values are exact (TreeExplainer); rows are split across processes
because each row is independent.

Run from healthcare-case-study/:
    .venv/bin/python model/explain.py
"""

import os
import sys
from contextlib import contextmanager

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from joblib import Parallel, delayed
from matplotlib.patches import Patch
from sklearn.inspection import permutation_importance

from common import PROJECT_DIR, RESULTS_DIR, load_model_config, load_model_frame, splits, write_table
from train import MODEL_FIGURES_DIR, make_search

# Shared chart helpers (colours, size) from python/viz
sys.path.insert(0, str(PROJECT_DIR / "python" / "viz"))
from plot_spec import add_caption, apply_theme, load_spec, sequential_cmap  # noqa: E402

TREE_MODELS = {"random_forest", "hist_gradient_boosting"}
PLOT_SEED = 0  # fixed point order and jitter in the SHAP plots
MISSING_GREY = "#777777"  # the colour shap.plots.beeswarm uses for NaN values


def best_model_name(summary: pd.DataFrame) -> str:
    """The non-baseline model with the lowest group-fold mean MAE."""
    folds = summary[(summary["scheme"] == "group_kfold") & (summary["model"] != "baseline")]
    return folds.loc[folds["mae_mean"].idxmin(), "model"]


def feature_labels(features: list[str], spec: dict) -> list[str]:
    """Display names from the plot spec; log10 copies get " (log10)"."""
    labels = spec["indicator_labels"]
    # A *_log10 feature is named after its raw indicator
    return [labels[name.removesuffix("_log10")] + (" (log10)" if name.endswith("_log10") else "")
            for name in features]


def fit_final(name: str, frame: pd.DataFrame, config: dict):
    """The model tuned by the grouped grid search on all rows."""
    search = make_search(name, config)()
    search.fit(frame[config["features"]], frame[config["target"]], groups=frame[config["group_column"]])
    return search


def shap_values(estimator, features: pd.DataFrame, chunks: int | None = None) -> shap.Explanation:
    """Exact TreeExplainer SHAP values, computed in parallel row chunks
    (each row's values are independent of the others); one chunk per CPU
    core unless chunks is given."""
    chunks = chunks or os.cpu_count() or 1
    explainer = shap.TreeExplainer(estimator)
    parts = Parallel(n_jobs=chunks)(delayed(explainer)(part) for part in np.array_split(features, chunks))
    return shap.Explanation(values=np.vstack([part.values for part in parts]),
                            base_values=np.concatenate([part.base_values for part in parts]),
                            data=features.to_numpy(), feature_names=list(features.columns))


def permutation_table(name: str, frame: pd.DataFrame, config: dict) -> pd.Series:
    """Mean MAE increase when a feature is shuffled, on each group fold's
    test economies with that fold's own tuned model, averaged over folds."""
    features, target, group = config["features"], config["target"], config["group_column"]
    per_fold = []
    # Group folds only: importance measured on economies the model never saw
    for split_name, train, test in splits(frame, config):
        if split_name == "time_holdout":
            continue
        search = make_search(name, config)()
        search.fit(frame.loc[train, features], frame.loc[train, target], groups=frame.loc[train, group])
        result = permutation_importance(search, frame.loc[test, features], frame.loc[test, target],
                                        scoring="neg_mean_absolute_error", n_repeats=10,
                                        random_state=config["tuning"]["random_state"], n_jobs=-1)
        per_fold.append(result.importances_mean)
    return pd.Series(np.mean(per_fold, axis=0), index=features)


def importance_table(explanation: shap.Explanation, permutation: pd.Series, features: list[str],
                     labels: list[str]) -> pd.DataFrame:
    """Both importances side by side, with their ranks (1 = most important).
    Mean |SHAP| is in-sample (the final model on all rows); the permutation
    MAE increase is out-of-sample (unseen economies), so compare ranks, not
    values."""
    table = pd.DataFrame({"feature": features, "label": labels,
                          "mean_abs_shap": np.abs(explanation.values).mean(axis=0),
                          "permutation_mae_increase": permutation.to_numpy()})
    table["shap_rank"] = table["mean_abs_shap"].rank(ascending=False, method="min").astype(int)
    table["permutation_rank"] = table["permutation_mae_increase"].rank(ascending=False, method="min").astype(int)
    return table.sort_values("shap_rank", ignore_index=True)


def use_spec_colors(spec: dict) -> None:
    """Draw SHAP's waterfall bars in the spec's diverging pair (positive
    red, negative blue) instead of SHAP's own. set_style is only exported
    from shap.plots._style; a test fails if a SHAP upgrade removes it."""
    from shap.plots._style import set_style
    diverging = spec["colors"]["diverging"]
    set_style(primary_color_positive=diverging["high"], primary_color_negative=diverging["low"],
              secondary_color_positive=diverging["high"], secondary_color_negative=diverging["low"])


def save(fig, file_name: str, spec: dict, caption: str, left: float = 0.36) -> None:
    """Resize a SHAP figure to the spec, reset its margins so the feature
    names on the left aren't clipped (SHAP lays out for its own size), add
    the caption, then save at the spec's dpi and close it."""
    MODEL_FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.set_size_inches(spec["figure"]["width_in"], spec["figure"]["height_in"])
    # Plot axes and their twins (waterfall, histogram) move together
    fig.subplots_adjust(left=left, right=0.86, top=0.88, bottom=0.21)  # room for a 3-line caption
    # Only true colour bars (beeswarm, dependence) go to the right edge
    for axes in fig.axes:
        if hasattr(axes, "_colorbar"):
            axes.set_position((0.89, 0.21, 0.012, 0.67))
    add_caption(fig, caption, spec)
    fig.savefig(MODEL_FIGURES_DIR / file_name, dpi=spec["figure"]["dpi"], facecolor=spec["colors"]["surface"])
    plt.close(fig)
    print(f"Wrote figures/model/{file_name}")


@contextmanager
def seeded_global_rng(seed: int):
    """Seed numpy's global generator for the duration of a SHAP plot, then
    restore its previous state. shap.plots.beeswarm and .scatter (0.54)
    shuffle and jitter points with it and take no generator argument."""
    state = np.random.get_state()
    np.random.seed(seed)
    try:
        yield
    finally:
        np.random.set_state(state)


def beeswarm(explanation: shap.Explanation, title: str, spec: dict) -> None:
    """Every row's SHAP value per feature, coloured by the feature value."""
    # Same point order and jitter on every run
    with seeded_global_rng(PLOT_SEED):
        shap.plots.beeswarm(explanation, max_display=len(explanation.feature_names), color=sequential_cmap(spec),
                            show=False, plot_size=None)
    fig = plt.gcf()
    fig.suptitle(title, x=0.01, ha="left")  # figure title, clear of the colour bar
    fig.axes[0].set_xlabel("SHAP value: change in predicted life expectancy (years)")
    # SHAP draws missing feature values in this grey; give it a legend entry
    fig.legend(handles=[Patch(color=MISSING_GREY, label="Missing value")], loc="lower right",
               bbox_to_anchor=(0.995, 0.12), frameon=False)
    save(fig, "shap_beeswarm.png", spec,
         f"One dot per country-year ({len(explanation.values):,}), coloured by the feature's value; grey dots are "
         "missing values (mostly physicians). Features ordered by mean absolute SHAP value. Random forest, "
         "exact TreeSHAP. " + "Association, not causation: GDP per capita confounds the features, and country-years of one economy are correlated.")


def dependence(explanation: shap.Explanation, feature: str, title: str, spec: dict) -> None:
    """SHAP value of one feature against its value, coloured by the
    feature it interacts with most (SHAP's automatic choice)."""
    column = explanation[:, feature]
    missing = np.isnan(column.data.astype(float))
    missing_shap = column.values[missing].mean() if missing.any() else np.nan
    # Same drawing order on every run
    with seeded_global_rng(PLOT_SEED):
        shap.plots.scatter(explanation[:, feature], color=explanation, cmap=sequential_cmap(spec), show=False)
    fig = plt.gcf()
    fig.suptitle(title, x=0.01, ha="left")  # figure title, clear of the colour bar
    fig.axes[0].set_ylabel("SHAP value (years)")
    save(fig, "shap_dependence_spending.png", spec,
         "One dot per country-year. Colour: the feature SHAP finds interacts most with health spending. The grey "
         "histogram shows how spending values are distributed. The mark at the left edge stacks the "
         f"{missing.sum():,} rows ({missing.mean():.0%}) without a spending value, at {missing_shap:+.2f} years: "
         "the model's handling of the gap, not an effect of spending. " + "Association, not causation: GDP per capita confounds the features, and country-years of one economy are correlated.",
         left=0.12)  # no long feature names on this plot


def waterfall(explanation: shap.Explanation, row: int, actual: float, title: str, spec: dict) -> None:
    """How each feature moves one row's prediction away from the average."""
    use_spec_colors(spec)
    shap.plots.waterfall(explanation[row], max_display=len(explanation.feature_names), show=False)
    fig = plt.gcf()
    fig.suptitle(title, x=0.01, ha="left")
    # Bar colours: legend entries for raising and lowering the prediction
    diverging = spec["colors"]["diverging"]
    fig.legend(handles=[Patch(color=diverging["high"], label="Raises the prediction"),
                        Patch(color=diverging["low"], label="Lowers the prediction")],
               loc="upper right", bbox_to_anchor=(0.995, 0.995), ncol=2, frameon=False)
    predicted = explanation.base_values[row] + explanation.values[row].sum()
    save(fig, "shap_waterfall_philippines.png", spec,
         f"Starts from the model's average prediction E[f(X)] = {explanation.base_values[row]:.2f} years and adds "
         f"each feature's contribution to reach f(x) = {predicted:.2f} (actual {actual:.2f}). \"nan\" marks a "
         "missing value: the 2023 physicians figure is not reported, and the model's handling of the gap "
         "still moves the prediction. Association, not causation.", left=0.44)  # value = name labels are wider


def main() -> int:
    """Explain the best model and write the figures and tables."""
    # Best model from part 1, tuned again on all rows
    config = load_model_config()
    frame = load_model_frame(config)
    name = best_model_name(pd.read_csv(RESULTS_DIR / "model_summary.csv"))
    # TreeExplainer covers the tree models; Ridge would need another explainer
    if name not in TREE_MODELS:
        raise ValueError(f"Best model {name!r} is not a tree model; explain.py only handles {sorted(TREE_MODELS)}")
    final = fit_final(name, frame, config)
    print(f"Best model: {name}; tuned on all rows: {final.best_params_}")

    # SHAP values for every row, with readable feature names
    spec = load_spec()
    apply_theme(spec)
    labels = feature_labels(config["features"], spec)
    explanation = shap_values(final.best_estimator_[-1], frame[config["features"]])
    explanation.feature_names = labels  # display names on the figures
    additivity = np.abs(explanation.values.sum(axis=1) + explanation.base_values
                        - final.predict(frame[config["features"]])).max()
    print(f"SHAP additivity check: max |sum of SHAP + base - prediction| = {additivity:.2e}")

    # Importance table: SHAP against the permutation cross-check
    importance = importance_table(explanation, permutation_table(name, frame, config), config["features"], labels)
    write_table(importance, "importance.csv")

    # The Philippines' latest row, feature by feature
    # Row labels double as positions in the SHAP arrays, so they must be 0..n-1
    if not frame.index.equals(pd.RangeIndex(len(frame))):
        raise ValueError("model frame must have a 0..n-1 index to match the SHAP rows")
    philippines = frame.loc[frame[config["group_column"]] == "PHL", "year"].idxmax()  # latest year
    year = int(frame.loc[philippines, "year"])
    write_table(pd.DataFrame({"feature": config["features"], "label": labels,
                              "value": frame.loc[philippines, config["features"]].to_numpy(dtype=float),
                              "shap": explanation.values[philippines]}), "shap_philippines.csv")
    # The same row's year, actual value, the model's average and its prediction
    write_table(pd.DataFrame([{"iso3": "PHL", "year": year, "actual": frame.loc[philippines, config["target"]],
                               "base_value": explanation.base_values[philippines],
                               "prediction": explanation.base_values[philippines]
                               + explanation.values[philippines].sum()}]), "shap_philippines_summary.csv")

    # The three SHAP figures
    beeswarm(explanation, "SHAP Summary: Feature Contributions to Predicted Life Expectancy", spec)
    dependence(explanation, labels[config["features"].index("che_pc_log10")],
               "SHAP Dependence: Health Spending per Capita", spec)
    waterfall(explanation, philippines, float(frame.loc[philippines, config["target"]]),
              f"Philippines, {year}: Predicted Life Expectancy Explained", spec)
    return 0


if __name__ == "__main__":
    sys.exit(main())
