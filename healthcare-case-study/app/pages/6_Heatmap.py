"""Chart 3: correlation heatmap, R vs Python. Interpretation text from app/content/06_heatmap.md."""

import streamlit as st

from figure_compare import show_interpretation, show_r_vs_python

st.title("Heatmap")
st.write("Spearman correlation of the 13 indicators across the East Asia and Pacific economies.")
show_r_vs_python("03_heatmap")
show_interpretation("06_heatmap")
