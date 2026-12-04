"""Streamlit entry point and router. On Streamlit Community Cloud set the
main file path to healthcare-case-study/app/Home.py.

The pages and their sidebar sections are listed in navigation.py; this
file only builds the navigation, runs the chosen page and adds the shared
footer. The theme is in app/.streamlit/config.toml, which Streamlit reads
both locally and on Community Cloud (script-level config file)."""

import streamlit as st

from navigation import SECTIONS

st.set_page_config(page_title="Healthcare System Indicators", page_icon=":material/monitor_heart:", layout="wide")

# One st.Page per entry (paths relative to this file), grouped by section in the sidebar
pages = {section: [st.Page(file, title=title, icon=icon) for file, title, icon in entries]
         for section, entries in SECTIONS.items()}
st.navigation(pages).run()

# Shared footer under every page
st.divider()
st.caption("Group 2, Healthcare and Public Health Data. ITD112 Data Visualization Techniques and ITD105 group final "
           "project. Data: World Bank World Development Indicators (WDI), CC BY 4.0.")
