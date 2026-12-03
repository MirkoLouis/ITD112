"""Chart 1: scatterplot, R vs Python. Interpretation text from app/content/04_scatterplot.md."""

import streamlit as st

from figure_compare import show_interpretation, show_r_vs_python

st.title("Scatterplot")
st.write("Health spending per capita against life expectancy, latest value 2019 to 2023 per economy.")
show_r_vs_python("01_scatter")
show_interpretation("04_scatterplot")
