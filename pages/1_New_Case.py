"""Client intake -- recreates the old public/intake.html + intake.js, but
submits straight to db.create_case() in-process (no fetch("/api/cases"))."""

import datetime as dt

import streamlit as st

import components
import db

st.set_page_config(page_title="Client Intake — Trelawny Cooperative Credit Union", layout="centered")

components.require_login()
components.inject_css()

if st.session_state.get("_last_created_case_id"):
    case_id = st.session_state.pop("_last_created_case_id")
    st.markdown(
        "<div style='text-align:center;padding:2rem 0'>"
        "<h2>Report Submitted Successfully</h2>"
        "<p style='color:#6b7280'>Thank you. A team member will follow up with you shortly.</p>"
        "<p style='color:#6b7280;margin-top:1rem'>Reference ID</p>"
        f"<p style='font-size:2rem;font-weight:700;font-family:ui-monospace,monospace'>{components.pad_case_id(case_id)}</p>"
        "</div>",
        unsafe_allow_html=True,
    )
    col1, col2 = st.columns(2)
    with col1:
        st.page_link("streamlit_app.py", label="⬅ Back to Dashboard")
    with col2:
        st.markdown(f'<a href="/Case_Detail?id={case_id}" target="_self">Open this case →</a>', unsafe_allow_html=True)
    st.stop()

st.markdown(
    "<h2 style='text-align:center;margin-bottom:0'>Submit a Report</h2>"
    "<p style='text-align:center;color:#6b7280;margin-top:.15rem'>"
    "Please provide the details below. Your information will be handled with full "
    "confidentiality by Trelawny Cooperative Credit Union.</p>",
    unsafe_allow_html=True,
)

st.info("🔒 Your privacy is our priority. Only authorized personnel will have access to this information.")

with st.form("intake_form"):
    client_name = st.text_input("Full Legal Name", placeholder="John Doe", help="As it appears on your official identification.")
    date_of_incident = st.date_input("Date", value=dt.date.today(), format="YYYY-MM-DD")
    narrative_text = st.text_area(
        "Full Description",
        placeholder="Please describe what happened in as much detail as possible...",
        height=180,
        help="Include any relevant dates, amounts, or people involved.",
    )
    submitted = st.form_submit_button("Submit Report →", type="primary")

if submitted:
    client_name = (client_name or "").strip()
    narrative_text = (narrative_text or "").strip()

    if not client_name or not date_of_incident or not narrative_text:
        st.error("Full Legal Name, Date, and Full Description are all required.")
    else:
        payload = {
            "clientName": client_name,
            "dateOfIncident": date_of_incident.isoformat(),
            "narrativeText": narrative_text,
            "product": "",
            "issue": "",
        }
        pipeline, pipeline_error = components.pipeline_status()
        created = db.create_case(payload, pipeline)
        st.session_state["_last_created_case_id"] = created["id"]
        st.rerun()
