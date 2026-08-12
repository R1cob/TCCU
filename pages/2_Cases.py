"""Full case directory -- recreates public/cases.html + case_table.js."""

import streamlit as st

import components
import db

st.set_page_config(page_title="Cases — Trelawny Cooperative Credit Union", layout="wide")

components.require_login()
components.inject_css()

col_title, col_btn = st.columns([6, 1])
with col_title:
    st.markdown(
        "<h2 style='margin-bottom:0'>Cases</h2>"
        "<p style='color:#6b7280;margin-top:.15rem'>Full directory of submitted cases.</p>",
        unsafe_allow_html=True,
    )
with col_btn:
    st.page_link("pages/1_New_Case.py", label="➕ Create Case")

st.markdown("### Case Directory")
st.caption("Manage and review submitted cases")

col_search, col_status = st.columns([3, 1])
with col_search:
    search = st.text_input("Search clients...", key="cases_search", label_visibility="collapsed", placeholder="Search clients...")
with col_status:
    status = st.selectbox(
        "Filter by status",
        options=["all"] + components.STATUSES,
        format_func=lambda s: "All Status" if s == "all" else components.format_status(s),
        key="cases_status",
        label_visibility="collapsed",
    )

all_cases = db.list_cases()
filtered = components.filter_cases(all_cases, search=search, status=status)
st.markdown(components.render_case_table_html(filtered), unsafe_allow_html=True)
