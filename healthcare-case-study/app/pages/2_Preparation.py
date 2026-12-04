"""Preparation: the cleaning steps actually performed (rendered from
docs/cleaning_log.md, the single record) and a missing-data summary."""

import streamlit as st

from dataset_tables import cleaning_log, missing_by_economy, project_config, required_files
from eda_tables import study_scope
from figure_compare import stop_if_missing

st.title("Preparation")
stop_if_missing(required_files(project_config()))
st.write(
    "The R script `R/02_clean.R` and the Python script `python/clean.py` apply the same rules to the raw "
    "snapshot and write byte-identical files. The cleaning steps below are the project's written record of what "
    "was actually done, kept in `docs/cleaning_log.md`."
)

# Missing data: which economies lack which indicators, and for how long
st.subheader("Missing data by economy and indicator")
missing = missing_by_economy()
scope = study_scope()
years = scope["last_year"] - scope["first_year"] + 1
st.caption(f"Years without a value, out of {years} ({scope['first_year']} to {scope['last_year']}), in the East "
           "Asia and Pacific panel. No value was imputed in the data files.")
bar = st.column_config.ProgressColumn(min_value=0, max_value=years, format="%d")
st.dataframe(missing, width="stretch", column_config={column: bar for column in missing.columns})
# Economies with no gap in any indicator or year
complete = missing.index[(missing == 0).all(axis=1)]
st.caption(f"{len(complete)} of {len(missing)} economies have every indicator in every year.")

# The full log, rendered as written (its sections nested under this subheader)
st.subheader("Cleaning steps performed")
st.write("The written record of every cleaning step, in order, from the raw download to the four processed "
         "files (`docs/cleaning_log.md`).")
st.markdown(cleaning_log())
