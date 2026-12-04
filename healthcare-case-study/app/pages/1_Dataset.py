"""Dataset: source, the files used, the economies, the indicators with
their coverage, and downloads of the raw and processed data."""

import streamlit as st

from dataset_tables import (coverage_decisions, data_dictionary, dataset_description, download_files,
                            economies, manifest, processed_summary, project_config, required_files)
from figure_compare import file_bytes, stop_if_missing

st.title("Dataset")
config = project_config()
stop_if_missing(required_files(config))
snapshot = manifest(config)
window = f"{config['latest_window'][0]} to {config['latest_window'][1]}"

# Why a frozen snapshot, then the dataset at a glance
st.write(
    "All figures, tables and the model use one dated download of the World Bank **World Development "
    "Indicators** (WDI). WDI values are revised over time, so the analysis is frozen on the snapshot named in "
    "`config/indicators.yaml`, the same one the cleaning scripts read."
)
st.subheader("Dataset description")
st.dataframe(dataset_description(config), hide_index=True, width="stretch")

# The processed files and what each one feeds
st.subheader("Processed files")
st.dataframe(processed_summary(), hide_index=True, width="stretch")

# The economies the charts compare
st.subheader("East Asia and Pacific economies")
st.caption(f"Economies in the World Bank region \"{config['region_name']}\" whose latest population is above "
           f"{config['population_threshold']:,}, plus the Philippines.")
st.dataframe(economies(), hide_index=True, width="stretch")

# The indicators and how complete they are
st.subheader("Data dictionary")
st.caption(f"Coverage: share of the {len(economies())} economies with a value in {window}.")
st.dataframe(data_dictionary(), hide_index=True, width="stretch",
             column_config={"coverage_pct": st.column_config.NumberColumn("coverage (%)", format="%.1f")})
st.subheader("Indicator selection")
st.caption(f"An indicator was kept only if at least {config['coverage_threshold_pct']}% of the {len(economies())} "
           f"economies have a value in {window}.")
st.dataframe(coverage_decisions(), hide_index=True, width="stretch",
             column_config={"coverage_pct": st.column_config.NumberColumn("coverage (%)", format="%.1f")})

# Downloads of every data file the project uses
st.subheader("Downloads")
st.caption("The raw snapshot (never edited), its country list and manifest with checksums, and the four "
           "processed files.")
columns = st.columns(2)
# Alternate the buttons between two columns
for index, (label, path) in enumerate(download_files(config)):
    # The manifest is JSON; every other file is CSV
    mime = "application/json" if path.suffix == ".json" else "text/csv"
    columns[index % 2].download_button(label, file_bytes(str(path)), file_name=path.name, mime=mime,
                                       icon=":material/download:", key=f"download_{path.name}")
