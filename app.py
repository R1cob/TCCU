import os
from functools import wraps

from flask import Flask, Response, jsonify, request, send_from_directory

import db
from case_pipeline import CasePipeline

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_DIR = os.path.join(BASE_DIR, "public")
DEFAULT_MODEL_DIR = os.path.join(BASE_DIR, "model_artifacts")

app = Flask(__name__, static_folder=PUBLIC_DIR, static_url_path="")

# Optional shared-password gate -- holds real client names/narratives, so
# this should be ON for any deploy reachable off your own machine. Set
# DEMO_USERNAME/DEMO_PASSWORD as env vars on whatever host you deploy to;
# if either is unset (e.g. local dev), auth is skipped entirely.
DEMO_USERNAME = os.environ.get("DEMO_USERNAME")
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD")


def _auth_required():
    return Response(
        "Login required.", 401,
        {"WWW-Authenticate": 'Basic realm="TCCU Case Management"'},
    )


@app.before_request
def require_login():
    if not DEMO_USERNAME or not DEMO_PASSWORD:
        return None  # gate disabled -- no creds configured
    auth = request.authorization
    if not auth or auth.username != DEMO_USERNAME or auth.password != DEMO_PASSWORD:
        return _auth_required()
    return None


pipeline = None
try:
    pipeline = CasePipeline(model_dir=os.environ.get("PIPELINE_MODEL_DIR", DEFAULT_MODEL_DIR))
    print(f"Loaded case pipeline from: {pipeline.model_dir}")
except Exception as e:
    print(f"[warn] Could not load case pipeline ({e}).")
    print("[warn] db.create_case() will record blank predictions until this is resolved.")
    pipeline = None


@app.get("/")
def index():
    return send_from_directory(PUBLIC_DIR, "index.html")


@app.get("/intake.html")
def intake_page():
    return send_from_directory(PUBLIC_DIR, "intake.html")


@app.get("/case.html")
def case_page():
    return send_from_directory(PUBLIC_DIR, "case.html")


@app.get("/cases.html")
def cases_page():
    return send_from_directory(PUBLIC_DIR, "cases.html")


@app.get("/metrics.html")
def metrics_page():
    return send_from_directory(PUBLIC_DIR, "metrics.html")


@app.get("/api/health")
def health():
    return jsonify({
        "ok": True,
        "pipelineLoaded": pipeline is not None,
        "modelDir": pipeline.model_dir if pipeline is not None else None,
    })


@app.get("/api/cases/summary")
def cases_summary():
    return jsonify(db.get_summary())


@app.get("/api/metrics")
def metrics():
    return jsonify(db.get_metrics())


@app.get("/api/cases")
def cases_list():
    filters = {}
    if request.args.get("status"):
        filters["status"] = request.args.get("status")
    if request.args.get("isUrgent") == "true":
        filters["isUrgent"] = True
    if request.args.get("isUrgent") == "false":
        filters["isUrgent"] = False
    return jsonify(db.list_cases(filters))


@app.post("/api/cases")
def cases_create():
    payload = request.get_json(silent=True) or {}
    client_name = payload.get("clientName")
    date_of_incident = payload.get("dateOfIncident")
    narrative_text = payload.get("narrativeText")

    if not client_name or not date_of_incident or not narrative_text:
        return jsonify({"error": "clientName, dateOfIncident, and narrativeText are required."}), 400

    created = db.create_case(payload, pipeline)
    return jsonify(created), 201


@app.get("/api/cases/<int:case_id>")
def cases_get(case_id):
    case_row = db.get_case(case_id)
    if not case_row:
        return jsonify({"error": "Case not found"}), 404
    return jsonify(case_row)


@app.patch("/api/cases/<int:case_id>")
def cases_update(case_id):
    if not db.get_case(case_id):
        return jsonify({"error": "Case not found"}), 404
    updated = db.update_case(case_id, request.get_json(silent=True) or {})
    return jsonify(updated)


@app.delete("/api/cases/<int:case_id>")
def cases_delete(case_id):
    if not db.get_case(case_id):
        return jsonify({"error": "Case not found"}), 404
    db.delete_case(case_id)
    return jsonify({"ok": True}), 200


@app.get("/api/cases/<int:case_id>/notes")
def notes_list(case_id):
    return jsonify(db.list_notes(case_id))


@app.post("/api/cases/<int:case_id>/notes")
def notes_create(case_id):
    if not db.get_case(case_id):
        return jsonify({"error": "Case not found"}), 404

    payload = request.get_json(silent=True) or {}
    content = payload.get("content")
    author_name = payload.get("authorName")

    if not content or not author_name:
        return jsonify({"error": "content and authorName are required."}), 400

    note = db.add_note(case_id, payload)
    return jsonify(note), 201


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 3000))
    print(f"Case Management running at http://localhost:{port}")
    print(f"Database file: {db.DB_PATH}")
    app.run(host="0.0.0.0", port=port, debug=False)
