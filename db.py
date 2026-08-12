import os
import sqlite3
from datetime import datetime, timedelta

from department_routing import ISSUE_DEPARTMENT_OVERRIDES, get_department

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "cases.db")

os.makedirs(DATA_DIR, exist_ok=True)

PREDICTION_COLUMNS = [
    ("predicted_product", "TEXT"),
    ("predicted_product_confidence", "REAL"),
    ("predicted_product_2", "TEXT"),
    ("predicted_product_2_confidence", "REAL"),
    ("predicted_product_3", "TEXT"),
    ("predicted_product_3_confidence", "REAL"),
    ("predicted_issue", "TEXT"),
    ("predicted_issue_confidence", "REAL"),
    ("predicted_issue_2", "TEXT"),
    ("predicted_issue_2_confidence", "REAL"),
    ("predicted_issue_3", "TEXT"),
    ("predicted_issue_3_confidence", "REAL"),
    ("predicted_is_urgent", "INTEGER"),
    ("predicted_is_urgent_confidence", "REAL"),
    ("predicted_department", "TEXT"),
    ("predicted_department_confidence", "REAL"),
    ("predicted_is_escalated", "INTEGER"),
    ("predicted_is_escalated_confidence", "REAL"),
    ("predicted_low_signal", "INTEGER"),
]

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS cases (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              client_name TEXT NOT NULL,
              date_of_incident TEXT NOT NULL,
              product TEXT NOT NULL DEFAULT '',
              issue TEXT NOT NULL DEFAULT '',
              narrative_text TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'open',
              is_urgent INTEGER NOT NULL DEFAULT 0,
              is_escalated INTEGER NOT NULL DEFAULT 0,
              assigned_department TEXT,
              assigned_to TEXT,
              created_at TEXT NOT NULL DEFAULT (datetime('now')),
              updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS case_notes (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              case_id INTEGER NOT NULL,
              content TEXT NOT NULL,
              author_name TEXT NOT NULL,
              type TEXT NOT NULL DEFAULT 'staff',
              created_at TEXT NOT NULL DEFAULT (datetime('now')),
              FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE CASCADE
            );
            """
        )

        existing_cols = {row["name"] for row in conn.execute("PRAGMA table_info(cases)").fetchall()}
        for col, col_type in PREDICTION_COLUMNS:
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE cases ADD COLUMN {col} {col_type}")


def blank_prediction():
    """
    No-prediction result.
    """
    return {
        "predictedProduct": None,
        "predictedProductConfidence": None,
        "predictedProduct2": None,
        "predictedProduct2Confidence": None,
        "predictedProduct3": None,
        "predictedProduct3Confidence": None,
        "predictedIssue": None,
        "predictedIssueConfidence": None,
        "predictedIssue2": None,
        "predictedIssue2Confidence": None,
        "predictedIssue3": None,
        "predictedIssue3Confidence": None,
        "predictedIsUrgent": None,
        "predictedIsUrgentConfidence": None,
        "predictedDepartment": None,
        "predictedDepartmentConfidence": None,
        "predictedIsEscalated": None,
        "predictedIsEscalatedConfidence": None,
        "predictedLowSignal": None,
    }


def generate_prediction_from_model(pipeline, narrative_text, date_of_incident):
    """
    Real prediction path, using the trained CasePipeline.

    Product, Issue, and Escalated come directly from the model. Department
    is deterministic lookup off the
    predicted (top) product/issue via department_routing.get_department().
    
    Product and Issue each carry the top 3 (by confidence) for display in
    the System Intelligence card -- but Department and the Management
    Controls auto-fill only ever use the TOP prediction.

    If the narrative is too short/generic for the classifier to have real
    signal (pipeline flags "low_signal"), Product/Issue/Department are
    still returned for display (so staff can see what the model guessed),
    but create_case() will NOT auto-fill Management Controls from them --
    see predictedLowSignal below.
    """
    result = pipeline.run(narrative_text, date_of_incident)

    product_label = result["product_group"]["prediction"]
    product_conf = result["product_group"]["confidence"] * 100
    product_label_2 = result["product_group"]["prediction2"]
    product_conf_2 = result["product_group"]["confidence2"] * 100
    product_label_3 = result["product_group"]["prediction3"]
    product_conf_3 = result["product_group"]["confidence3"] * 100

    issue_label = result["issue_group"]["prediction"]
    issue_conf = result["issue_group"]["confidence"] * 100
    issue_label_2 = result["issue_group"]["prediction2"]
    issue_conf_2 = result["issue_group"]["confidence2"] * 100
    issue_label_3 = result["issue_group"]["prediction3"]
    issue_conf_3 = result["issue_group"]["confidence3"] * 100

    dispute_label = result["dispute"]["prediction"]
    dispute_conf = result["dispute"]["confidence"] * 100
    is_escalated = dispute_label == "Yes"

    # Department routing always uses the TOP product/issue
    department = get_department(product_label, issue_label)
    # Attribute department's displayed confidence to whichever signal
    # actually decided it: the issue confidence if an override fired,
    # otherwise the product confidence.
    department_conf = issue_conf if issue_label in ISSUE_DEPARTMENT_OVERRIDES else product_conf

    return {
        "predictedProduct": product_label,
        "predictedProductConfidence": round(product_conf, 1),
        "predictedProduct2": product_label_2,
        "predictedProduct2Confidence": round(product_conf_2, 1),
        "predictedProduct3": product_label_3,
        "predictedProduct3Confidence": round(product_conf_3, 1),
        "predictedIssue": issue_label,
        "predictedIssueConfidence": round(issue_conf, 1),
        "predictedIssue2": issue_label_2,
        "predictedIssue2Confidence": round(issue_conf_2, 1),
        "predictedIssue3": issue_label_3,
        "predictedIssue3Confidence": round(issue_conf_3, 1),
        "predictedIsUrgent": None,
        "predictedIsUrgentConfidence": None,
        "predictedDepartment": department,
        "predictedDepartmentConfidence": round(department_conf, 1),
        "predictedIsEscalated": is_escalated,
        "predictedIsEscalatedConfidence": round(dispute_conf, 1),
        "predictedLowSignal": bool(result.get("low_signal", False)),
    }


def format_case(row):
    if row is None:
        return None
    return {
        "id": row["id"],
        "clientName": row["client_name"],
        "dateOfIncident": row["date_of_incident"],
        "product": row["product"],
        "issue": row["issue"],
        "narrativeText": row["narrative_text"],
        "status": row["status"],
        "isUrgent": bool(row["is_urgent"]),
        "isEscalated": bool(row["is_escalated"]),
        "assignedDepartment": row["assigned_department"],
        "assignedTo": row["assigned_to"],
        "prediction": {
            "product": row["predicted_product"],
            "productConfidence": row["predicted_product_confidence"],
            "product2": row["predicted_product_2"],
            "product2Confidence": row["predicted_product_2_confidence"],
            "product3": row["predicted_product_3"],
            "product3Confidence": row["predicted_product_3_confidence"],
            "issue": row["predicted_issue"],
            "issueConfidence": row["predicted_issue_confidence"],
            "issue2": row["predicted_issue_2"],
            "issue2Confidence": row["predicted_issue_2_confidence"],
            "issue3": row["predicted_issue_3"],
            "issue3Confidence": row["predicted_issue_3_confidence"],
            "isUrgent": None if row["predicted_is_urgent"] is None else bool(row["predicted_is_urgent"]),
            "isUrgentConfidence": row["predicted_is_urgent_confidence"],
            "department": row["predicted_department"],
            "departmentConfidence": row["predicted_department_confidence"],
            "isEscalated": None if row["predicted_is_escalated"] is None else bool(row["predicted_is_escalated"]),
            "isEscalatedConfidence": row["predicted_is_escalated_confidence"],
            "lowSignal": None if row["predicted_low_signal"] is None else bool(row["predicted_low_signal"]),
        },
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }


def format_note(row):
    return {
        "id": row["id"],
        "caseId": row["case_id"],
        "content": row["content"],
        "authorName": row["author_name"],
        "type": row["type"],
        "createdAt": row["created_at"],
    }


def list_cases(filters=None):
    filters = filters or {}
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM cases ORDER BY id DESC").fetchall()

    cases = [format_case(row) for row in rows]

    if filters.get("status"):
        cases = [c for c in cases if c["status"] == filters["status"]]
    if filters.get("isUrgent") is not None:
        cases = [c for c in cases if c["isUrgent"] == filters["isUrgent"]]

    return cases


def get_case(case_id):
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    return format_case(row)


def create_case(data, pipeline=None):
    narrative_text = data["narrativeText"]
    date_of_incident = data["dateOfIncident"]

    if pipeline is not None:
        try:
            prediction = generate_prediction_from_model(pipeline, narrative_text, date_of_incident)
        except Exception as e:
            print(f"[warn] CFPB pipeline prediction failed ({e}); no prediction will be recorded for this case.")
            prediction = blank_prediction()
    else:
        prediction = blank_prediction()

    # Auto-fill the staff-facing Management Controls fields from the model's
    # predictions so the left panel isn't blank on a new case -- staff can
    # still review and correct any of these via Save Changes. Falls back to
    # "" / unescalated if there's no prediction to fill from.
    #
    # Exception: if the narrative was too short/generic for the classifier
    # to have real signal (predictedLowSignal), do NOT auto-fill Product/
    # Issue/Department -- a low-signal guess is closer to noise than a
    # useful default, and silently populating the fields makes a wrong
    # guess look authoritative. The raw prediction is still stored and
    # shown in the System Intelligence card so staff can see it (and its
    # low-confidence flag) and choose manually.
    is_low_signal = bool(prediction.get("predictedLowSignal"))
    product = data.get("product") or ("" if is_low_signal else (prediction["predictedProduct"] or ""))
    issue = data.get("issue") or ("" if is_low_signal else (prediction["predictedIssue"] or ""))
    assigned_department = data.get("assignedDepartment") or (None if is_low_signal else prediction["predictedDepartment"])
    is_escalated = 1 if prediction["predictedIsEscalated"] else 0

    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO cases (
              client_name, date_of_incident, product, issue, narrative_text,
              is_escalated, assigned_department,
              predicted_product, predicted_product_confidence,
              predicted_product_2, predicted_product_2_confidence,
              predicted_product_3, predicted_product_3_confidence,
              predicted_issue, predicted_issue_confidence,
              predicted_issue_2, predicted_issue_2_confidence,
              predicted_issue_3, predicted_issue_3_confidence,
              predicted_is_urgent, predicted_is_urgent_confidence,
              predicted_department, predicted_department_confidence,
              predicted_is_escalated, predicted_is_escalated_confidence,
              predicted_low_signal
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["clientName"],
                data["dateOfIncident"],
                product,
                issue,
                data["narrativeText"],
                is_escalated,
                assigned_department,
                prediction["predictedProduct"],
                prediction["predictedProductConfidence"],
                prediction["predictedProduct2"],
                prediction["predictedProduct2Confidence"],
                prediction["predictedProduct3"],
                prediction["predictedProduct3Confidence"],
                prediction["predictedIssue"],
                prediction["predictedIssueConfidence"],
                prediction["predictedIssue2"],
                prediction["predictedIssue2Confidence"],
                prediction["predictedIssue3"],
                prediction["predictedIssue3Confidence"],
                None if prediction["predictedIsUrgent"] is None else (1 if prediction["predictedIsUrgent"] else 0),
                prediction["predictedIsUrgentConfidence"],
                prediction["predictedDepartment"],
                prediction["predictedDepartmentConfidence"],
                None if prediction["predictedIsEscalated"] is None else (1 if prediction["predictedIsEscalated"] else 0),
                prediction["predictedIsEscalatedConfidence"],
                None if prediction.get("predictedLowSignal") is None else (1 if prediction["predictedLowSignal"] else 0),
            ),
        )
        case_id = cursor.lastrowid

    add_note(case_id, {"content": data["narrativeText"], "authorName": data["clientName"], "type": "client"})

    return get_case(case_id)


def update_case(case_id, patch):
    current = get_case(case_id)
    if not current:
        return None

    updated = {
        "status": patch.get("status", current["status"]),
        "is_urgent": 1 if patch.get("isUrgent", current["isUrgent"]) else 0,
        "is_escalated": 1 if patch.get("isEscalated", current["isEscalated"]) else 0,
        "assigned_department": patch.get("assignedDepartment", current["assignedDepartment"]),
        "assigned_to": patch.get("assignedTo", current["assignedTo"]),
        "product": patch.get("product", current["product"]),
        "issue": patch.get("issue", current["issue"]),
    }

    with get_connection() as conn:
        conn.execute(
            """
            UPDATE cases SET
              status = ?,
              is_urgent = ?,
              is_escalated = ?,
              assigned_department = ?,
              assigned_to = ?,
              product = ?,
              issue = ?,
              updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                updated["status"],
                updated["is_urgent"],
                updated["is_escalated"],
                updated["assigned_department"],
                updated["assigned_to"],
                updated["product"],
                updated["issue"],
                case_id,
            ),
        )

    return get_case(case_id)


def delete_case(case_id):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM cases WHERE id = ?", (case_id,))
        conn.execute("DELETE FROM case_notes WHERE case_id = ?", (case_id,))
    return cursor.rowcount > 0


def get_summary():
    cases = list_cases()
    one_week_ago = datetime.utcnow() - timedelta(days=7)

    by_status = {}
    urgent_count = 0
    escalated_count = 0
    new_this_week = 0
    needs_triage_count = 0

    for case in cases:
        by_status[case["status"]] = by_status.get(case["status"], 0) + 1
        if case["isUrgent"]:
            urgent_count += 1
        if case["isEscalated"]:
            escalated_count += 1
        if not case["assignedDepartment"]:
            needs_triage_count += 1
        created_raw = case["createdAt"]
        created = datetime.fromisoformat(created_raw.replace("Z", "+00:00") if "T" in created_raw else created_raw)
        if created >= one_week_ago:
            new_this_week += 1

    return {
        "total": len(cases),
        "byStatus": by_status,
        "urgentCount": urgent_count,
        "escalatedCount": escalated_count,
        "newThisWeek": new_this_week,
        "openInProgress": by_status.get("open", 0) + by_status.get("in_progress", 0),
        "needsTriageCount": needs_triage_count,
    }


def list_notes(case_id):
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM case_notes WHERE case_id = ? ORDER BY datetime(created_at) ASC, id ASC",
            (case_id,),
        ).fetchall()
    return [format_note(row) for row in rows]


def add_note(case_id, data):
    with get_connection() as conn:
        cursor = conn.execute(
            """
            INSERT INTO case_notes (case_id, content, author_name, type)
            VALUES (?, ?, ?, ?)
            """,
            (case_id, data["content"], data["authorName"], data.get("type", "staff")),
        )
        note_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM case_notes WHERE id = ?", (note_id,)).fetchone()
    return format_note(row)


def get_metrics():
    cases = list_cases()

    fields = [
        ("product", "product", "productConfidence", "Product"),
        ("issue", "issue", "issueConfidence", "Issue"),
        ("assignedDepartment", "department", "departmentConfidence", "Department"),
        ("isEscalated", "isEscalated", "isEscalatedConfidence", "At Risk of Escalation"),
    ]

    log = []
    correct = 0
    total = 0
    confidence_sum = 0

    for case in cases:
        for actual_key, pred_key, conf_key, label in fields:
            predicted_value = case["prediction"].get(pred_key)
            confidence = case["prediction"].get(conf_key)
            if predicted_value is None or confidence is None:
                continue

            actual_value = case[actual_key]
            if isinstance(predicted_value, bool):
                is_match = predicted_value == bool(actual_value)
            else:
                is_match = str(predicted_value).lower() == str(actual_value or "").lower()

            if is_match:
                correct += 1
            total += 1
            confidence_sum += confidence

            log.append(
                {
                    "caseId": case["id"],
                    "clientName": case["clientName"],
                    "field": label,
                    "predicted": ("Yes" if predicted_value else "No") if isinstance(predicted_value, bool) else predicted_value,
                    "confidence": round(confidence),
                    "correct": is_match,
                }
            )

    return {
        "overallAccuracy": round((correct / total) * 100) if total else 0,
        "correct": correct,
        "total": total,
        "avgConfidence": round(confidence_sum / total) if total else 0,
        "casesEvaluated": len(cases),
        "log": log,
    }


init_db()
