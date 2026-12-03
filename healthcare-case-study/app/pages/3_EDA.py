"""EDA: descriptive statistics, missing data and the Philippines' position
(tables written by python/eda.py)."""

import streamlit as st

from eda_tables import focus_extremes, least_complete, load_tables, panel_size, widest_spread

st.title("Exploratory Data Analysis")
tables = load_tables()

# Tables not generated yet: say which command writes them
if tables is None:
    st.info("EDA tables not generated yet. Run `python python/eda.py` from healthcare-case-study/.")
    st.stop()

descriptive, missing, philippines = tables["descriptive"], tables["missing"], tables["philippines"]
number = st.column_config.NumberColumn(format="%.2f")
economies, years, cells = panel_size(descriptive, missing)

# Data-driven observations first, so the slide and paper can quote them
st.subheader("Initial observations")
observations = (widest_spread(descriptive) + [least_complete(missing, descriptive)]
                + focus_extremes(philippines, descriptive))
st.markdown("\n".join(f"- {line}" for line in observations))

# Descriptive statistics over the economies' latest values
st.subheader("Descriptive statistics")
st.caption(f"{economies} East Asia and Pacific economies, latest value 2019 to 2023 per economy. Raw values "
           "(health spending and GDP per capita in dollars, not log10); quartiles by linear interpolation.")
st.dataframe(descriptive, hide_index=True, width="stretch",
             column_config={column: number for column in ["mean", "sd", "min", "q1", "median", "q3", "max"]})

# Missing data over the whole panel
st.subheader("Missing data, 2000 to 2023")
st.caption(f"Country-years without a value in the panel of {economies} economies by {years} years "
           f"({cells} cells per indicator).")
st.dataframe(missing, hide_index=True, width="stretch",
             column_config={"missing_pct": st.column_config.NumberColumn("missing (%)", format="%.1f")})

# The Philippines against the other economies
st.subheader("The Philippines against the other economies")
st.caption("Latest Philippine value and year, the median of the other economies, and the Philippines' rank "
           "by value (1 = highest; ties share a rank) among the economies with data.")
st.dataframe(philippines, hide_index=True, width="stretch",
             column_config={"value": number, "others_median": number,
                            "year": st.column_config.NumberColumn(format="%d")})
