"""Predictive Model (ITD105): scores against the baseline, the SHAP
explanation and the Philippines' prediction, from model/results/ and
figures/model/ (the app never runs the model)."""

import streamlit as st

from figure_compare import figure_path, show_figure, show_interpretation, stop_if_missing
from model_tables import best_model, data_facts, importance, philippines, result_paths, score_table

st.title("Predictive Model")
stop_if_missing(result_paths())
facts = data_facts()

# What is predicted, from what, and how it is tested
st.write(
    f"A model predicts **life expectancy at birth** from eight health system indicators (health spending per "
    f"capita and as a share of GDP, the out-of-pocket share, physicians, DPT3 immunization, basic water, basic "
    f"sanitation and GDP per capita) across {facts['rows']:,} country-years from {facts['economies']} economies, "
    f"{facts['first_year']} to {facts['last_year']}. Under-5 and maternal mortality are left out as near-copies "
    f"of the target. Only {facts['complete_rows']:,} rows have every feature, so gaps are handled inside the "
    "model rather than by dropping rows."
)
st.write(
    "Each model is scored on economies it never saw (5 folds grouped by economy) and on later years (trained up "
    "to 2017, tested on 2018 to 2023). Hyperparameters are tuned inside each training fold only (nested "
    "cross-validation), so the scores are not inflated by tuning."
)

# Scores against the baseline, table then figure
st.subheader("Model comparison")
number = st.column_config.NumberColumn(format="%.2f")
scores = score_table()
st.dataframe(scores, hide_index=True, width="stretch",
             column_config={column: number for column in scores.columns if column != "model"})
show_figure("Mean absolute error by model", figure_path("model", "model_comparison"))

# What the best model relies on
st.subheader(f"What drives the predictions ({best_model().lower()}, SHAP)")
left, right = st.columns(2)
# Left: every row's SHAP values; right: health spending's effect
with left:
    show_figure("Feature contributions", figure_path("model", "shap_beeswarm"))
with right:
    show_figure("Health spending per capita", figure_path("model", "shap_dependence_spending"))
st.dataframe(importance(), hide_index=True, width="stretch",
             column_config={"mean_abs_shap": number, "permutation_mae_increase": number})

# The Philippines' latest prediction, feature by feature
st.subheader("The Philippines' prediction explained")
left, right = st.columns([3, 2])
# Left: the waterfall figure; right: the same numbers as a table
with left:
    show_figure("Waterfall, latest year", figure_path("model", "shap_waterfall_philippines"))
with right:
    st.dataframe(philippines(), hide_index=True, width="stretch",
                 column_config={"value": number, "shap": st.column_config.NumberColumn("SHAP (years)", format="%+.2f")})

# Interpretation and caveats (also the source for paper section 4.8)
show_interpretation("09_predictive_model")
