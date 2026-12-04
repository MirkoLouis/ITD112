"""Overview: the study's question, scope and research questions, each
linked to the page that answers it."""

import streamlit as st

from eda_tables import study_scope
from navigation import page_title

scope = study_scope()
st.title("Healthcare System Indicators and Health Outcomes")
st.subheader("The Philippines in Comparison with East Asia and Pacific Economies, "
             f"{scope['first_year']} to {scope['last_year']}")

# The problem in two sentences, from the concept paper
st.write(
    "How do healthcare system indicators (spending, financing, workforce, basic services) relate to health "
    "outcomes across East Asia and the Pacific, and where does the Philippines stand among its neighbours? "
    "Every chart is built twice, with ggplot2 in R and Seaborn in Python, from the same frozen World Bank "
    "snapshot, and a machine learning model (ITD105) predicts life expectancy from the same indicators."
)

# Scope at a glance, computed from the processed data
left, middle, right = st.columns(3)
left.metric("Economies (charts)", scope["economies"],
            help=f"East Asia and Pacific economies above 1 million people; {scope['cluster_economies']} in the "
                 "cluster map, where Hong Kong SAR and North Korea lack data")
middle.metric("Years", f"{scope['first_year']} to {scope['last_year']}")
right.metric("Indicators", scope["indicators"], help="Nurses and midwives was dropped for coverage below 80%")

# Research questions, each with a link to its answer
st.subheader("Research questions")
QUESTIONS = [
    ("How does health expenditure per capita relate to life expectancy and under-5 mortality across the region?",
     "pages/4_Scatterplot.py"),
    ("How have the Philippines' key health outcomes and its out-of-pocket spending share changed since 2000 "
     "compared with the regional median?", "pages/5_Line_Plot.py"),
    ("Which health system inputs and outcomes are most strongly correlated?", "pages/6_Heatmap.py"),
    ("Which countries share similar health profiles, and which group does the Philippines belong to?",
     "pages/7_Cluster_Map.py"),
    ("How well do health system indicators predict life expectancy, and which indicators drive the prediction "
     "for the Philippines?", "pages/9_Predictive_Model.py"),
]
# One numbered question per row, linked to its page by the sidebar title
for number, (question, page) in enumerate(QUESTIONS, start=1):
    st.markdown(f"**{number}.** {question}")
    st.page_link(page, label=f"Answer: {page_title(page)}", icon=":material/arrow_forward:")

# How the sidebar is organised
st.subheader("How to read this dashboard")
st.markdown(
    "- **Data:** where the numbers come from, how they were cleaned, and what they look like.\n"
    "- **Charts:** each chart in R (left) and Python (right) with its interpretation, then the comparison of "
    "the two tools.\n"
    "- **Model:** the ITD105 predictive model and its SHAP explanation.\n"
    "- **Conclusions:** findings by research question, and the references."
)
