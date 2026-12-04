"""Findings: the answer to each research question and the conclusion,
from app/content/10_findings.md (every number there comes from a
fact-tested interpretation file)."""

import streamlit as st

from figure_compare import show_interpretation

st.title("Findings")
show_interpretation("10_findings")
