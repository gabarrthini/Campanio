from flask import Blueprint, g, jsonify, request
from pydantic import ValidationError

from ..db import next_id
from ..schemas import CreateReportSchema
from ..security import sanitize_text

bp = Blueprint("reports", __name__, url_prefix="/api")


@bp.post("/reports")
def create_report():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    try:
        data = CreateReportSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    ttype = data.target_type
    tid = data.target_id
    target_user_id = None
    snapshot = ""

    if ttype == "user":
        obj = db.users.find_one({"id": tid})
        if not obj:
            return jsonify({"error": "Target not found."}), 404
        target_user_id = obj["id"]
        snapshot = f"{obj['name']} (@{obj['username']}): {obj.get('bio', '')}"
    elif ttype == "post":
        obj = db.posts.find_one({"id": tid})
        if not obj:
            return jsonify({"error": "Target not found."}), 404
        target_user_id = obj["author_id"]
        snapshot = obj["body"]
    elif ttype == "highlight":
        obj = db.highlights.find_one({"id": tid})
        if not obj:
            return jsonify({"error": "Target not found."}), 404
        target_user_id = obj["author_id"]
        snapshot = obj["body"]
    elif ttype == "message":
        obj = db.messages.find_one({"id": tid})
        if not obj or (obj["sender_id"] != me_id and obj["recipient_id"] != me_id):
            return jsonify({"error": "Target not found."}), 404
        target_user_id = obj["sender_id"]
        snapshot = obj["body"]
    elif ttype == "content":
        obj = db.shared_content.find_one({"id": tid})
        if not obj:
            return jsonify({"error": "Target not found."}), 404
        target_user_id = obj["author_id"]
        snapshot = f"{obj['title']} — {obj['description']}"
    elif ttype == "plan":
        obj = db.subscription_plans.find_one({"id": tid})
        if not obj:
            return jsonify({"error": "Target not found."}), 404
        target_user_id = obj["author_id"]
        snapshot = f"{obj['title']} — {obj['description']}"

    rep_doc = {
        "id": next_id(db, "reports"),
        "reporter_id": me_id,
        "target_user_id": target_user_id,
        "target_type": ttype,
        "target_id": tid,
        "text_snapshot": snapshot[:500],
        "reason": sanitize_text(data.reason, 120),
        "status": "open",
    }
    db.reports.insert_one(rep_doc)
    return jsonify({"id": rep_doc["id"], "status": rep_doc["status"]}), 201
