"""Single case detail -- recreates public/case.html + case_sync.js +
case_page.js: prediction card, Management Controls, notes timeline +
composer, delete confirmation. Reachable both via a case table's "Open"
link and via a direct/bookmarked URL (?id=<n>), same as the original."""

import streamlit as st

import components
import db

st.set_page_config(page_title="Case Detail — Trelawny Cooperative Credit Union", layout="wide")

components.require_login()
components.inject_css()

st.markdown('<a href="/Cases" target="_self">&larr; Back to Cases</a>', unsafe_allow_html=True)

# --- Resolve which case we're viewing -------------------------------------
raw_id = st.query_params.get("id")
case_id = None
if raw_id is not None:
    try:
        case_id = int(raw_id)
    except (TypeError, ValueError):
        case_id = None

if case_id is None:
    st.markdown('<div class="tccu-empty-state">Missing case ID. Go back to the dashboard.</div>', unsafe_allow_html=True)
    st.stop()

# --- Flash message from a previous rerun (Save Changes) --------------------
flash = st.session_state.pop("_case_flash", None)
if flash:
    st.success(flash)

case_row = db.get_case(case_id)
if not case_row:
    st.markdown('<div class="tccu-empty-state">Case not found.</div>', unsafe_allow_html=True)
    st.stop()

notes = db.list_notes(case_id)

st.write("")
left, right = st.columns([1, 2.4], gap="large")

# --------------------------------------------------------------------------- #
# Left: case identity + Management Controls
# --------------------------------------------------------------------------- #
with left:
    st.markdown(
        f"<div style='display:flex;justify-content:space-between;align-items:center'>"
        f"<h3 style='margin:0'>{components.pad_case_id(case_row['id'])}</h3>"
        f"{components.badge_html(case_row['status'])}</div>"
        f"<p style='font-weight:700;font-size:1.05rem;margin:.35rem 0 .1rem'>{components.esc(case_row['clientName'])}</p>"
        f"<p style='color:#6b7280;font-size:.85rem;margin-bottom:.6rem'>{components.esc(components.format_date(case_row['dateOfIncident']))}</p>"
        f"<span class=\"tccu-pill {'tccu-pill-red' if case_row['isEscalated'] else 'tccu-pill-gray'}\">"
        f"{'At Risk of Escalation' if case_row['isEscalated'] else 'Not At Risk'}</span>",
        unsafe_allow_html=True,
    )

    st.markdown('<p class="tccu-section-label">Management Controls</p>', unsafe_allow_html=True)

    status_val = st.selectbox(
        "Status",
        options=components.STATUSES,
        index=components.STATUSES.index(case_row["status"]) if case_row["status"] in components.STATUSES else 0,
        format_func=components.format_status,
        key=f"status_{case_id}",
    )
    product_val = st.selectbox(
        "Product",
        options=components.PRODUCTS,
        index=components.PRODUCTS.index(case_row["product"]) if case_row["product"] in components.PRODUCTS else 0,
        format_func=lambda v: v or "— Not set —",
        key=f"product_{case_id}",
    )
    issue_val = st.selectbox(
        "Issue",
        options=components.ISSUES,
        index=components.ISSUES.index(case_row["issue"]) if case_row["issue"] in components.ISSUES else 0,
        format_func=lambda v: v or "— Not set —",
        key=f"issue_{case_id}",
    )
    dept_current = case_row["assignedDepartment"] or ""
    department_val = st.selectbox(
        "Department",
        options=components.DEPARTMENTS,
        index=components.DEPARTMENTS.index(dept_current) if dept_current in components.DEPARTMENTS else 0,
        format_func=lambda v: v or "— Not set —",
        key=f"department_{case_id}",
    )

    # Assigned-To options re-scope live to whichever department is selected
    # above -- Streamlit reruns the script on every widget change, so this
    # recomputes fresh each time (same effect as the old refreshAssignedToOptions()).
    staff_options = components.staff_options_for(department_val)
    assigned_to_current = case_row["assignedTo"] or ""
    assigned_to_index = staff_options.index(assigned_to_current) if assigned_to_current in staff_options else 0
    assigned_to_val = st.selectbox(
        "Assigned To",
        options=staff_options,
        index=assigned_to_index,
        format_func=lambda v: v or "— Not set —",
        key=f"assignedto_{case_id}_{department_val}",
    )

    is_escalated_val = st.checkbox("At Risk of Escalation", value=case_row["isEscalated"], key=f"escalated_{case_id}")

    save_clicked = st.button("Save Changes", type="primary", use_container_width=True, key=f"save_{case_id}")
    delete_clicked = st.button("Delete Case", use_container_width=True, key=f"delete_{case_id}")

    st.markdown(
        f"<div style='margin-top:1rem;padding-top:1rem;border-top:1px solid #e5e7eb;"
        f"font-size:.8rem;color:#6b7280'>"
        f"Created {components.esc(components.format_datetime(case_row['createdAt']))}<br>"
        f"Updated {components.esc(components.format_datetime(case_row['updatedAt']))}</div>",
        unsafe_allow_html=True,
    )

    if save_clicked:
        db.update_case(
            case_id,
            {
                "status": status_val,
                "product": product_val,
                "issue": issue_val,
                "assignedDepartment": department_val or None,
                "assignedTo": assigned_to_val or None,
                "isEscalated": is_escalated_val,
            },
        )
        st.session_state["_case_flash"] = "Case updated successfully."
        st.rerun()

    if delete_clicked:
        st.session_state[f"_confirm_delete_{case_id}"] = True

    if st.session_state.get(f"_confirm_delete_{case_id}"):
        st.warning(
            "Delete this case permanently? This removes the case and all its notes "
            "from the database and cannot be undone."
        )
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Yes, delete", type="primary", use_container_width=True, key=f"confirm_delete_{case_id}"):
                db.delete_case(case_id)
                st.session_state.pop(f"_confirm_delete_{case_id}", None)
                st.query_params.clear()
                st.switch_page("pages/2_Cases.py")
        with c2:
            if st.button("Cancel", use_container_width=True, key=f"cancel_delete_{case_id}"):
                st.session_state.pop(f"_confirm_delete_{case_id}", None)
                st.rerun()

# --------------------------------------------------------------------------- #
# Right: prediction card + notes timeline + composer
# --------------------------------------------------------------------------- #
with right:
    st.markdown(components.render_timeline_html(case_row, notes), unsafe_allow_html=True)

    st.markdown("<div style='margin-top:1.25rem'></div>", unsafe_allow_html=True)
    mode_key = f"composer_mode_{case_id}"
    if mode_key not in st.session_state:
        st.session_state[mode_key] = "staff"

    tab1, tab2 = st.columns(2)
    with tab1:
        if st.button(
            "🧑‍💼 Staff Note",
            type="primary" if st.session_state[mode_key] == "staff" else "secondary",
            use_container_width=True,
            key=f"tab_staff_{case_id}",
        ):
            st.session_state[mode_key] = "staff"
            st.rerun()
    with tab2:
        if st.button(
            "💬 Reply to Client",
            type="primary" if st.session_state[mode_key] == "reply" else "secondary",
            use_container_width=True,
            key=f"tab_reply_{case_id}",
        ):
            st.session_state[mode_key] = "reply"
            st.rerun()

    composer_mode = st.session_state[mode_key]
    placeholder = (
        "Type an internal note (only visible to staff)..."
        if composer_mode == "staff"
        else "Type a reply to the client..."
    )
    author_name = st.text_input("Your name", value="Rico Blake", key=f"author_{case_id}")

    # A nonce-suffixed widget key, bumped after a successful send, gives us a
    # fresh (empty) text_area next rerun without ever writing directly into
    # an already-instantiated widget's session_state key (Streamlit disallows
    # that in the same run).
    nonce_key = f"note_nonce_{case_id}"
    nonce = st.session_state.get(nonce_key, 0)
    note_content = st.text_area(
        "Note", placeholder=placeholder, key=f"note_{case_id}_{nonce}", label_visibility="collapsed"
    )

    if st.button("Send", type="primary", key=f"send_{case_id}"):
        content = (note_content or "").strip()
        author = (author_name or "").strip()
        if content and author:
            db.add_note(
                case_id,
                {
                    "content": content,
                    "authorName": author,
                    "type": "staff" if composer_mode == "staff" else "reply",
                },
            )
            st.session_state[nonce_key] = nonce + 1
            st.rerun()
        else:
            st.error("A note needs both your name and some content.")
