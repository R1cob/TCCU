"""
Case Manager -- Streamlit-only entry point (Dashboard).

Pure Streamlit: no Flask process, no HTTP API, no bootstrap thread. This
page (and every page under pages/) imports db.py / case_pipeline.py /
department_routing.py directly and calls them in-process.

Run with:  streamlit run streamlit_app.py
"""

import streamlit as st

import components
import db

st.set_page_config(page_title="Dashboard — Trelawny Cooperative Credit Union", layout="wide")

components.require_login()
components.inject_css()

st.markdown(
    "<h2 style='margin-bottom:0'>Dashboard</h2>"
    "<p style='color:#6b7280;margin-top:.15rem'>Overview of active cases in the system.</p>",
    unsafe_allow_html=True,
)

col_spacer, col_btn = st.columns([6, 1])
with col_btn:
    st.page_link("pages/1_New_Case.py", label="➕ Create Case")

summary = db.get_summary()
st.markdown(components.render_stats_html(summary), unsafe_allow_html=True)

st.markdown("### Case Directory")
st.caption("Manage and review submitted cases")

col_search, col_status = st.columns([3, 1])
with col_search:
    search = st.text_input("Search clients...", key="dash_search", label_visibility="collapsed", placeholder="Search clients...")
with col_status:
    status = st.selectbox(
        "Filter by status",
        options=["all"] + components.STATUSES,
        format_func=lambda s: "All Status" if s == "all" else components.format_status(s),
        key="dash_status",
        label_visibility="collapsed",
    )

all_cases = db.list_cases()
filtered = components.filter_cases(all_cases, search=search, status=status)
st.markdown(components.render_case_table_html(filtered), unsafe_allow_html=True)
