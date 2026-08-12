"""
Shared UI helpers for the Streamlit-only Case Manager app.

Every page (streamlit_app.py + pages/*.py) imports from here for:
  - constants (statuses/products/issues/departments/staff directory)
  - the cached CasePipeline loader (loaded once per server process)
  - formatting helpers (dates, badges, confidence bars)
  - the shared CSS theme (adapted from the original public/css/style.css,
    with every selector prefixed "tccu-" so nothing collides with
    Streamlit's own internal class names)
  - the optional login gate (mirrors app.py's DEMO_USERNAME/DEMO_PASSWORD
    Basic Auth gate from the old Flask app)

This is a pure-Streamlit rebuild: no Flask, no HTTP layer. Every page
calls into db.py / case_pipeline.py / department_routing.py directly,
in-process.
"""

import html
import os
from datetime import datetime, timedelta

import streamlit as st

import db
from case_pipeline import CasePipeline
from department_routing import ALL_DEPARTMENTS, ALL_ISSUE_LABELS, ALL_PRODUCT_LABELS

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL_DIR = os.path.join(BASE_DIR, "model_artifacts")

STATUSES = ["open", "in_progress", "pending_review", "resolved", "closed"]
PRODUCTS = [""] + ALL_PRODUCT_LABELS
ISSUES = [""] + ALL_ISSUE_LABELS
DEPARTMENTS = [""] + ALL_DEPARTMENTS

# Two staff members per department -- the "Assigned To" control only shows
# names belonging to whichever department is currently selected. Kept in
# sync with the original public/js/case_sync.js.
STAFF_BY_DEPARTMENT = {
    "Auto Loans": ["Damion Reid", "Kerry-Ann Fletcher"],
    "Collections": ["Marcus Reid", "Tanisha Brown"],
    "Consumer Loan Services": ["Aaliyah Grant", "Devon Campbell"],
    "Deposit Accounts": ["Shauna Williams", "Ricardo Gordon"],
    "Digital Banking": ["Jhevaughn Miller", "Alicia Thompson"],
    "Fraud Prevention": ["Sarah Jenkins", "Omar Bailey"],
    "Legal & Regulatory Compliance": ["Nadine Clarke", "Rohan Foster"],
    "Marketing": ["Kimberly Ellis", "Tyrone Barrett"],
    "Member Services Tier 1": ["Latoya Simpson", "Andre Palmer"],
    "Member Services Tier 2": ["Michelle Lawrence", "Kevin Anderson"],
    "Mortgage Services": ["Denise Morrison", "Christopher Wright"],
}


def staff_options_for(department):
    names = STAFF_BY_DEPARTMENT.get(department, [])
    return ["", *names, "Unassigned"]


# --------------------------------------------------------------------------- #
# Pipeline loading -- cached once per server process, same fallback behavior
# as the old app.py: if artifacts are missing/broken, db.create_case() just
# records blank predictions instead of crashing the app.
# --------------------------------------------------------------------------- #
@st.cache_resource(show_spinner="Loading prediction model...")
def get_pipeline():
    model_dir = os.environ.get("PIPELINE_MODEL_DIR", DEFAULT_MODEL_DIR)
    try:
        pipeline = CasePipeline(model_dir=model_dir)
        return pipeline, None
    except Exception as e:  # noqa: BLE001 -- mirrors app.py's broad catch
        return None, str(e)


def pipeline_status():
    """Returns (pipeline_or_None, error_message_or_None) without re-raising."""
    return get_pipeline()


# --------------------------------------------------------------------------- #
# Optional shared-password gate -- holds real client names/narratives, so
# this should be ON for any deploy reachable off your own machine. Set
# DEMO_USERNAME/DEMO_PASSWORD as env vars wherever you deploy; if either is
# unset (e.g. local dev), the gate is skipped entirely -- same behavior as
# the old Flask app.before_request hook.
# --------------------------------------------------------------------------- #
def require_login():
    demo_user = os.environ.get("DEMO_USERNAME")
    demo_pass = os.environ.get("DEMO_PASSWORD")
    if not demo_user or not demo_pass:
        return  # gate disabled -- no creds configured

    if st.session_state.get("_authed"):
        return

    st.markdown("### Login required")
    st.caption("TCCU Case Management")
    with st.form("login_form", clear_on_submit=False):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Sign in")
    if submitted:
        if u == demo_user and p == demo_pass:
            st.session_state["_authed"] = True
            st.rerun()
        else:
            st.error("Invalid username or password.")
    st.stop()


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def pad_case_id(case_id):
    return f"#{int(case_id):04d}"


def format_date(value):
    """Portable across platforms -- avoids the non-standard %-d strftime flag
    (not supported by MSVCRT/Windows), so this works the same on Rico's
    machine as anywhere else."""
    if not value:
        return "—"
    try:
        raw = value if "T" in value else f"{value}T12:00:00"
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return f"{dt.strftime('%b')} {dt.day}, {dt.year}"
    except Exception:
        return value


def format_datetime(value):
    if not value:
        return "—"
    try:
        if " " in value and "T" not in value:
            raw = value.replace(" ", "T")
        else:
            raw = value if "T" in value else f"{value}T12:00:00"
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        hour_12 = dt.hour % 12 or 12
        ampm = "AM" if dt.hour < 12 else "PM"
        return f"{dt.strftime('%b')} {dt.day}, {dt.year}, {hour_12}:{dt.minute:02d} {ampm}"
    except Exception:
        return value


def format_status(status):
    return str(status or "open").replace("_", " ").title()


def confidence_tier(value):
    if value is None:
        return "tccu-conf-low"
    if value >= 80:
        return "tccu-conf-high"
    if value >= 60:
        return "tccu-conf-mid"
    return "tccu-conf-low"


def confidence_bar_html(value):
    pct = max(0, min(100, round(value or 0)))
    tier = confidence_tier(pct)
    return (
        f'<div class="{tier}">'
        f'<div class="tccu-conf-bar"><div class="tccu-conf-bar-fill" style="width:{pct}%"></div></div>'
        f"</div>"
    )


def badge_html(status):
    return f'<span class="tccu-badge tccu-badge-{status or "open"}">{html.escape(format_status(status))}</span>'


def esc(value):
    return html.escape(str(value)) if value is not None else ""


# --------------------------------------------------------------------------- #
# Case table (shared by Dashboard + Cases pages)
# --------------------------------------------------------------------------- #
def filter_cases(cases, search="", status="all"):
    term = (search or "").strip().lower()
    out = []
    for c in cases:
        if status and status != "all" and c["status"] != status:
            continue
        if term and term not in (c["clientName"] or "").lower():
            continue
        out.append(c)
    return out


def render_case_table_html(cases):
    if not cases:
        return '<div class="tccu-empty-state">No cases match your filters.</div>'

    rows = []
    for item in cases:
        flag_html = '<span class="tccu-flag-yes">Yes</span>' if item["isEscalated"] else '<span class="tccu-flag-no">No</span>'
        rows.append(
            "<tr>"
            f"<td>{esc(pad_case_id(item['id']))}</td>"
            f"<td><strong>{esc(item['clientName'])}</strong></td>"
            f"<td>{esc(item['product']) or '—'}</td>"
            f"<td>{esc(item['issue']) or '—'}</td>"
            f"<td>{badge_html(item['status'])}</td>"
            f"<td>{flag_html}</td>"
            f"<td>{esc(item['assignedDepartment']) or '—'}</td>"
            f"<td>{esc(format_date(item['dateOfIncident']))}</td>"
            f'<td><a href="/Case_Detail?id={item["id"]}" target="_self">Open</a></td>'
            "</tr>"
        )

    return (
        '<div class="tccu-table-wrap"><table class="tccu-table"><thead><tr>'
        "<th>Case ID</th><th>Client</th><th>Product</th><th>Issue</th><th>Status</th>"
        "<th>At Risk of Escalation</th><th>Department</th><th>Date</th><th>Action</th>"
        "</tr></thead><tbody>" + "".join(rows) + "</tbody></table></div>"
    )


def render_stats_html(summary):
    cards = [
        ("Total Cases", summary["total"], f"+{summary['newThisWeek']} this week", "positive"),
        ("Open &amp; In Progress", summary["openInProgress"], "Needs attention", ""),
        ("At Risk of Escalation", summary["escalatedCount"], "Supervisor review needed", ""),
        ("Needs Triage", summary["needsTriageCount"], "No department assigned yet", ""),
    ]
    parts = ['<div class="tccu-stats-grid">']
    for label, value, foot, foot_cls in cards:
        parts.append(
            '<article class="tccu-stat-card">'
            f'<div class="tccu-stat-card-top">{label}</div>'
            f'<div class="tccu-stat-value">{value}</div>'
            f'<div class="tccu-stat-foot {foot_cls}">{foot}</div>'
            "</article>"
        )
    parts.append("</div>")
    return "".join(parts)


# --------------------------------------------------------------------------- #
# Prediction card + notes timeline (Case Detail page)
# --------------------------------------------------------------------------- #
def _prediction_field(label, value, confidence):
    if value is None or confidence is None:
        return ""
    display_value = ("Yes" if value else "No") if isinstance(value, bool) else value
    tier = confidence_tier(confidence)
    return (
        '<div class="tccu-prediction-field">'
        f"{esc(label)}"
        f'<span class="tccu-val">{esc(display_value)}</span>'
        f'<span class="tccu-conf {tier}">{round(confidence)}%</span>'
        f"{confidence_bar_html(confidence)}"
        "</div>"
    )


def render_prediction_card_html(case_row):
    p = case_row.get("prediction") or {}

    product_row = "".join(
        f
        for f in [
            _prediction_field("Product", p.get("product"), p.get("productConfidence")),
            _prediction_field("Product (2nd)", p.get("product2"), p.get("product2Confidence")),
            _prediction_field("Product (3rd)", p.get("product3"), p.get("product3Confidence")),
        ]
        if f
    )
    issue_row = "".join(
        f
        for f in [
            _prediction_field("Issue", p.get("issue"), p.get("issueConfidence")),
            _prediction_field("Issue (2nd)", p.get("issue2"), p.get("issue2Confidence")),
            _prediction_field("Issue (3rd)", p.get("issue3"), p.get("issue3Confidence")),
        ]
        if f
    )
    escalation_field = _prediction_field(
        "At Risk of Escalation", p.get("isEscalated"), p.get("isEscalatedConfidence")
    )

    if not product_row and not issue_row and not escalation_field:
        return ""

    low_signal_warning = ""
    if p.get("lowSignal"):
        low_signal_warning = (
            '<div class="tccu-prediction-warning">Low confidence: narrative is too short for '
            "reliable Product/Issue classification. These were not auto-filled — please set "
            "them manually.</div>"
        )

    product_block = f'<div class="tccu-prediction-row-3">{product_row}</div>' if product_row else ""
    issue_block = f'<div class="tccu-prediction-row-3">{issue_row}</div>' if issue_row else ""
    escalation_block = (
        f'<div class="tccu-prediction-grid">{escalation_field}</div>' if escalation_field else ""
    )

    return (
        '<div class="tccu-timeline-item">'
        '<div class="tccu-timeline-icon tccu-icon-system">🤖</div>'
        '<div class="tccu-timeline-card tccu-card-prediction">'
        '<div class="tccu-timeline-head">'
        '<span class="tccu-author">System Intelligence</span>'
        '<span class="tccu-role tccu-role-prediction">Prediction</span>'
        f'<span class="tccu-time">{esc(format_datetime(case_row["createdAt"]))}</span>'
        "</div>"
        f"{low_signal_warning}"
        f"{product_block}"
        f"{issue_block}"
        f"{escalation_block}"
        "</div></div>"
    )


def _note_icon(note_type):
    return "🧑‍💼" if note_type == "staff" else "👤"


def _note_role(note_type):
    if note_type == "staff":
        return '<span class="tccu-role">Staff Note</span>'
    if note_type == "reply":
        return '<span class="tccu-role tccu-role-client">Staff Reply</span>'
    return '<span class="tccu-role tccu-role-client">Client</span>'


def render_note_item_html(note):
    card_class = "tccu-card-staff" if note["type"] == "staff" else "tccu-card-client"
    icon_class = "tccu-icon-staff" if note["type"] == "staff" else "tccu-icon-client"
    return (
        '<div class="tccu-timeline-item">'
        f'<div class="tccu-timeline-icon {icon_class}">{_note_icon(note["type"])}</div>'
        f'<div class="tccu-timeline-card {card_class}">'
        '<div class="tccu-timeline-head">'
        f'<span class="tccu-author">{esc(note["authorName"])}</span>'
        f"{_note_role(note['type'])}"
        f'<span class="tccu-time">{esc(format_datetime(note["createdAt"]))}</span>'
        "</div>"
        f'<div class="tccu-timeline-body">{esc(note["content"])}</div>'
        "</div></div>"
    )


def render_timeline_html(case_row, notes):
    items = [render_prediction_card_html(case_row)] + [render_note_item_html(n) for n in notes]
    return '<div class="tccu-timeline">' + "".join(items) + "</div>"


# --------------------------------------------------------------------------- #
# Theme
# --------------------------------------------------------------------------- #
CSS = """
<style>
:root {
  --tccu-navy-900: #16213b;
  --tccu-navy-800: #29375a;
  --tccu-ink: #111827;
  --tccu-muted: #6b7280;
  --tccu-muted-light: #94a3b8;
  --tccu-border: #e5e7eb;
  --tccu-blue-50: #eff6ff;
  --tccu-blue-100: #dbeafe;
  --tccu-blue-600: #2563eb;
  --tccu-blue-700: #1d4ed8;
  --tccu-slate-600: #475569;
  --tccu-slate-100: #e2e8f0;
  --tccu-amber-100: #fef3c7;
  --tccu-amber-700: #b45309;
  --tccu-red-600: #dc2626;
  --tccu-red-100: #fee2e2;
  --tccu-green-600: #16a34a;
  --tccu-green-100: #dcfce7;
  --tccu-radius: 10px;
}

.tccu-stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 1rem;
  margin: 0.5rem 0 1.25rem;
}
.tccu-stat-card {
  background: #fff;
  border: 1px solid var(--tccu-border);
  border-radius: var(--tccu-radius);
  padding: 1.05rem 1.2rem;
  box-shadow: 0 1px 2px rgba(15,23,42,.05);
}
.tccu-stat-card-top { color: var(--tccu-muted); font-size: .85rem; font-weight: 500; }
.tccu-stat-value { font-size: 1.8rem; font-weight: 700; margin-top: .3rem; }
.tccu-stat-foot { margin-top: .2rem; font-size: .8rem; color: var(--tccu-muted); }
.tccu-stat-foot.positive { color: var(--tccu-green-600); font-weight: 600; }

.tccu-table-wrap { overflow-x: auto; }
table.tccu-table { width: 100%; border-collapse: collapse; font-size: .9rem; }
table.tccu-table th, table.tccu-table td {
  padding: .7rem .9rem; text-align: left; border-bottom: 1px solid var(--tccu-border); white-space: nowrap;
}
table.tccu-table th {
  background: #fafbfc; color: var(--tccu-muted); font-weight: 600; font-size: .74rem;
  text-transform: uppercase; letter-spacing: .03em;
}
table.tccu-table tr:last-child td { border-bottom: none; }

.tccu-badge { display: inline-block; padding: .25rem .65rem; border-radius: 999px; font-size: .76rem; font-weight: 700; white-space: nowrap; }
.tccu-badge-open { background: var(--tccu-blue-100); color: var(--tccu-blue-700); }
.tccu-badge-in_progress { background: var(--tccu-slate-600); color: #fff; }
.tccu-badge-pending_review { background: var(--tccu-amber-100); color: var(--tccu-amber-700); }
.tccu-badge-resolved { background: var(--tccu-green-100); color: #15803d; }
.tccu-badge-closed { background: #e5e7eb; color: #374151; }

.tccu-flag-yes { color: var(--tccu-red-600); font-weight: 700; font-size: .85rem; }
.tccu-flag-no { color: var(--tccu-muted); font-size: .85rem; }

.tccu-empty-state { text-align: center; padding: 2rem 1rem; color: var(--tccu-muted); }

.tccu-pill { display: inline-flex; align-items: center; gap: .3rem; padding: .2rem .6rem; border-radius: 999px; font-size: .75rem; font-weight: 700; }
.tccu-pill-red { background: var(--tccu-red-100); color: var(--tccu-red-600); }
.tccu-pill-gray { background: var(--tccu-slate-100); color: var(--tccu-slate-600); }

.tccu-section-label { font-size: .72rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--tccu-muted); margin: .9rem 0 .5rem; }

.tccu-timeline { position: relative; padding-left: 2.2rem; }
.tccu-timeline::before { content: ""; position: absolute; left: 14px; top: 6px; bottom: 6px; width: 2px; background: var(--tccu-border); }
.tccu-timeline-item { position: relative; margin-bottom: 1rem; }
.tccu-timeline-icon {
  position: absolute; left: -2.2rem; top: 0; width: 30px; height: 30px; border-radius: 50%;
  background: #fff; border: 1px solid var(--tccu-border); display: flex; align-items: center;
  justify-content: center; font-size: .95rem; z-index: 1;
}
.tccu-icon-system { border-color: var(--tccu-blue-100); background: var(--tccu-blue-50); }
.tccu-icon-staff { background: var(--tccu-navy-900); border-color: var(--tccu-navy-900); }
.tccu-timeline-card { background: #fff; border: 1px solid var(--tccu-border); border-radius: 10px; padding: .9rem 1.05rem; box-shadow: 0 1px 2px rgba(15,23,42,.05); }
.tccu-timeline-card.tccu-card-prediction { background: var(--tccu-blue-50); border-color: #bfdbfe; }
.tccu-timeline-card.tccu-card-staff { border-left: 3px solid var(--tccu-slate-600); background: #fafbfc; }
.tccu-timeline-card.tccu-card-client { border-left: 3px solid var(--tccu-blue-600); }
.tccu-timeline-head { display: flex; align-items: center; gap: .5rem; margin-bottom: .45rem; font-size: .86rem; }
.tccu-timeline-head .tccu-author { font-weight: 700; }
.tccu-timeline-head .tccu-role { font-size: .66rem; font-weight: 700; letter-spacing: .03em; text-transform: uppercase; padding: .08rem .4rem; border-radius: 999px; background: var(--tccu-slate-100); color: var(--tccu-slate-600); }
.tccu-timeline-head .tccu-role-client, .tccu-timeline-head .tccu-role-prediction { background: var(--tccu-blue-100); color: var(--tccu-blue-700); }
.tccu-timeline-head .tccu-time { margin-left: auto; color: var(--tccu-muted-light); font-size: .76rem; }
.tccu-timeline-body { white-space: pre-wrap; font-size: .9rem; }

.tccu-prediction-warning { font-size: .78rem; font-weight: 600; color: #92400e; background: #fef3c7; border: 1px solid #fde68a; border-radius: 8px; padding: .45rem .65rem; margin-bottom: .65rem; }
.tccu-prediction-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 1rem; }
.tccu-prediction-row-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: .65rem; }
.tccu-prediction-field { font-size: .76rem; color: var(--tccu-muted); }
.tccu-prediction-field .tccu-conf { font-weight: 700; font-size: .92rem; display: block; margin: .12rem 0 .18rem; }
.tccu-prediction-field .tccu-val { font-weight: 700; color: var(--tccu-ink); display: block; margin-bottom: .3rem; }

.tccu-conf-bar { height: 5px; border-radius: 999px; background: var(--tccu-slate-100); overflow: hidden; }
.tccu-conf-bar-fill { height: 100%; border-radius: 999px; }
.tccu-conf-high { color: var(--tccu-green-600); }
.tccu-conf-high .tccu-conf-bar-fill { background: var(--tccu-green-600); }
.tccu-conf-mid { color: var(--tccu-amber-700); }
.tccu-conf-mid .tccu-conf-bar-fill { background: #f59e0b; }
.tccu-conf-low { color: var(--tccu-red-600); }
.tccu-conf-low .tccu-conf-bar-fill { background: var(--tccu-red-600); }

.tccu-metric-conf-cell { display: flex; align-items: center; gap: .6rem; min-width: 140px; }
.tccu-metric-conf-cell .tccu-conf-bar { width: 80px; }
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)
