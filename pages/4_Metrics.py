"""Model accuracy / prediction log -- recreates public/metrics.html + metrics.js."""

import streamlit as st

import components
import db

st.set_page_config(page_title="Model Metrics — Trelawny Cooperative Credit Union", layout="wide")

components.require_login()
components.inject_css()

st.markdown(
    "<h2 style='margin-bottom:0'>Model Metrics</h2>"
    "<p style='color:#6b7280;margin-top:.15rem'>A log of every prediction the model has made, with its confidence score.</p>",
    unsafe_allow_html=True,
)

metrics = db.get_metrics()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Overall Accuracy", f"{metrics['overallAccuracy']}%")
c2.metric("Correct / Total", f"{metrics['correct']} / {metrics['total']}")
c3.metric("Avg. Confidence", f"{metrics['avgConfidence']}%")
c4.metric("Cases Evaluated", metrics["casesEvaluated"])

st.markdown("### Prediction Log")
st.caption("Model predictions and confidence scores for each evaluated case")

log = metrics["log"]
if not log:
    st.markdown('<div class="tccu-empty-state">No predictions recorded yet.</div>', unsafe_allow_html=True)
else:
    rows = []
    for row in log:
        rows.append(
            "<tr>"
            f"<td>{components.esc(components.pad_case_id(row['caseId']))}</td>"
            f"<td><strong>{components.esc(row['clientName'])}</strong></td>"
            f"<td>{components.esc(row['field'])}</td>"
            f"<td>{components.esc(row['predicted'])}</td>"
            f"<td><div class=\"tccu-metric-conf-cell\">{components.confidence_bar_html(row['confidence'])}"
            f"<span class=\"{components.confidence_tier(row['confidence'])}\">{row['confidence']}%</span></div></td>"
            "</tr>"
        )
    table_html = (
        '<div class="tccu-table-wrap"><table class="tccu-table"><thead><tr>'
        "<th>Case</th><th>Client</th><th>Field</th><th>Predicted</th><th>Confidence</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)
