"""Chart 2: line plot, R vs Python. Interpretation text from app/content/05_line_plot.md."""

import streamlit as st

from figure_compare import show_interpretation, show_r_vs_python

st.title("Line Plot")
st.write(
    "Life expectancy, under-5 mortality and the out-of-pocket share, the Philippines against "
    "the other East Asia and Pacific economies, 2000 to 2023."
)
show_r_vs_python("02_line")
show_interpretation("05_line_plot")
