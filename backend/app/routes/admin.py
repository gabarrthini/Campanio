from functools import wraps
from flask import Blueprint, g, jsonify, request
from pydantic import ValidationError
from pymongo import ASCENDING, DESCENDING

from ..db import next_id, utcnow
from ..helpers import get_rating_summary, pagination_params
from ..models import delete_group_cascade, delete_user_cascade
from ..schemas import AdminDecisionSchema, AdminReportActionSchema, AdminWarnSchema
from ..security import PERMISSIONS, is_admin_role, sanitize_text, write_audit_log

bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def require_permission(perm: str):
    def decorator(fn):
        @wraps(fn)
        def wrapped(*a, **kw):
            user = getattr(g, "current_user", None)
            role = (user or {}).get("role", "")
            if not is_admin_role(role):
                return jsonify({"error": "Admin privileges required."}), 403
            allowed = PERMISSIONS.get(role, set())
            if "*" not in allowed and perm not in allowed:
                return jsonify({"error": "Not allowed for your admin role."}), 403
            return fn(*a, **kw)

        return wrapped

    return decorator


@bp.before_request
def _require_admin():
    user = getattr(g, "current_user", None)
    if not user or not is_admin_role(user.get("role")):
        return jsonify({"error": "Admin privileges required."}), 403


@bp.get("/summary")
def summary():
    db = g.db
    students = db.users.count_documents({"role": "user"})
    plans_total = db.subscription_plans.count_documents({})
    plans_pend = db.subscription_plans.count_documents({"status": "pend"})
    plans_ok = db.subscription_plans.count_documents({"status": "ok"})
    plans_no = db.subscription_plans.count_documents({"status": "no"})
    content_pend = db.shared_content.count_documents({"status": "pend"})
    greq_pend = db.group_requests.count_documents({"status": "pend"})
    reports_open = db.reports.count_documents({"status": "open"})
    return jsonify(
        {
            "students": students,
            "plans_total": plans_total,
            "plans_pend": plans_pend,
            "plans_ok": plans_ok,
            "plans_no": plans_no,
            "content_pend": content_pend,
            "greq_pend": greq_pend,
            "reports_open": reports_open,
            "total_pending": plans_pend + content_pend + greq_pend + reports_open,
        }
    )


@bp.get("/queue")
@require_permission("view_queue")
def queue():
    db = g.db
    plans = list(db.subscription_plans.find({"status": "pend"}).limit(50))
    contents = list(db.shared_content.find({"status": "pend"}).limit(50))
    greqs = list(db.group_requests.find({"status": "pend"}).limit(50))
    reports = list(db.reports.find({"status": "open"}).limit(50))

    def _uname(uid):
        u = db.users.find_one({"id": uid}, {"name": 1})
        return u["name"] if u else "Unknown"

    rep_items = []
    for r in reports:
        tu = db.users.find_one({"id": r["target_user_id"]}, {"role": 1}) if r.get("target_user_id") else None
        rep_items.append(
            {
                "id": r["id"],
                "target_type": r["target_type"],
                "target_id": r["target_id"],
                "target_user_id": r.get("target_user_id"),
                "target_is_admin": bool(tu and is_admin_role(tu.get("role"))),
                "text_snapshot": r.get("text_snapshot", ""),
                "reason": r["reason"],
                "reporter_name": _uname(r["reporter_id"]),
            }
        )

    return jsonify(
        {
            "plans": [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "description": p["description"],
                    "price": p["price"],
                    "author_name": _uname(p["author_id"]),
                }
                for p in plans
            ],
            "content": [
                {
                    "id": c["id"],
                    "type": c["type"],
                    "title": c["title"],
                    "description": c["description"],
                    "https_link": c.get("https_link", ""),
                    "author_name": _uname(c["author_id"]),
                }
                for c in contents
            ],
            "group_requests": [
                {
                    "id": gr["id"],
                    "name": gr["name"],
                    "description": gr["description"],
                    "why": gr.get("why", ""),
                    "requester_name": _uname(gr["requester_id"]),
                }
                for gr in greqs
            ],
            "reports": rep_items,
        }
    )


@bp.post("/plans/<int:plan_id>")
@require_permission("decide_plans")
def decide_plan(plan_id: int):
    db = g.db
    me = g.current_user
    plan = db.subscription_plans.find_one({"id": plan_id})
    if not plan:
        return jsonify({"error": "Plan not found."}), 404
    try:
        data = AdminDecisionSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    approved = data.action == "approve"
    new_status = "ok" if approved else "no"
    db.subscription_plans.update_one({"id": plan_id}, {"$set": {"status": new_status}})
    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": plan["author_id"],
            "type": "plan_approved" if approved else "plan_rejected",
            "payload": f'Your plan "{plan["title"]}" was {"approved" if approved else "rejected"}.',
            "read": False,
            "created_at": utcnow(),
        }
    )
    write_audit_log(db, me["id"], f"plan_{data.action}", f"plan:{plan_id}")
    return jsonify({"ok": True, "status": new_status})


@bp.post("/content/<int:content_id>")
@require_permission("decide_content")
def decide_content(content_id: int):
    db = g.db
    me = g.current_user
    c = db.shared_content.find_one({"id": content_id})
    if not c:
        return jsonify({"error": "Content not found."}), 404
    try:
        data = AdminDecisionSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    approved = data.action == "approve"
    new_status = "ok" if approved else "no"
    db.shared_content.update_one({"id": content_id}, {"$set": {"status": new_status}})
    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": c["author_id"],
            "type": "content_approved" if approved else "content_rejected",
            "payload": f'Your shared work "{c["title"]}" was {"approved" if approved else "rejected"}.',
            "read": False,
            "created_at": utcnow(),
        }
    )
    write_audit_log(db, me["id"], f"content_{data.action}", f"content:{content_id}")
    return jsonify({"ok": True, "status": new_status})


@bp.post("/group-requests/<int:req_id>")
@require_permission("decide_group_requests")
def decide_group_request(req_id: int):
    db = g.db
    me = g.current_user
    gr = db.group_requests.find_one({"id": req_id})
    if not gr:
        return jsonify({"error": "Group request not found."}), 404
    try:
        data = AdminDecisionSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    approved = data.action == "approve"
    new_status = "ok" if approved else "no"
    db.group_requests.update_one(
        {"id": req_id},
        {"$set": {"status": new_status, "decided_by": me["id"]}},
    )

    if approved:
        grp_name = f"👥 {gr['name']}"
        if not db.groups.find_one({"name": grp_name}, {"_id": 1}):
            grp_id = next_id(db, "groups")
            db.groups.insert_one(
                {
                    "id": grp_id,
                    "name": grp_name,
                    "description": gr["description"],
                    "official": False,
                    "created_by": me["id"],
                }
            )
            db.group_members.insert_one({"group_id": grp_id, "user_id": gr["requester_id"]})
        db.notifications.insert_one(
            {
                "id": next_id(db, "notifications"),
                "user_id": gr["requester_id"],
                "type": "group_request_approved",
                "payload": f'Your group "{gr["name"]}" was approved!',
                "read": False,
                "created_at": utcnow(),
            }
        )
    else:
        db.notifications.insert_one(
            {
                "id": next_id(db, "notifications"),
                "user_id": gr["requester_id"],
                "type": "group_request_rejected",
                "payload": f'Your group request "{gr["name"]}" was not approved.',
                "read": False,
                "created_at": utcnow(),
            }
        )

    write_audit_log(db, me["id"], f"group_request_{data.action}", f"group_request:{req_id}")
    return jsonify({"ok": True, "status": new_status})


@bp.post("/reports/<int:rep_id>")
@require_permission("handle_reports")
def handle_report(rep_id: int):
    db = g.db
    me = g.current_user
    rep = db.reports.find_one({"id": rep_id})
    if not rep:
        return jsonify({"error": "Report not found."}), 404
    try:
        data = AdminReportActionSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    if data.action == "remove_content":
        coll_map = {
            "post": db.posts,
            "highlight": db.highlights,
            "message": db.messages,
            "content": db.shared_content,
            "plan": db.subscription_plans,
        }
        coll = coll_map.get(rep["target_type"])
        if coll is not None:
            coll.delete_one({"id": rep["target_id"]})
            if rep["target_type"] == "plan":
                db.subscriptions.delete_many({"plan_id": rep["target_id"]})
    elif data.action == "suspend":
        if rep.get("target_user_id"):
            tu = db.users.find_one({"id": rep["target_user_id"]})
            if tu and not is_admin_role(tu.get("role")):
                db.users.update_one({"id": tu["id"]}, {"$set": {"banned": True}})

    db.reports.update_one({"id": rep_id}, {"$set": {"status": "done"}})
    write_audit_log(db, me["id"], f"report_{data.action}", f"report:{rep_id}")
    return jsonify({"ok": True})


@bp.get("/users")
@require_permission("owner_only")
def list_users():
    db = g.db
    limit, offset = pagination_params(request)
    q = (request.args.get("q") or "").strip().lower()
    all_users = list(db.users.find({"role": "user"}).sort("id", ASCENDING))
    admins = [
        {"id": a["id"], "username": a["username"], "name": a["name"], "role": a["role"]}
        for a in db.users.find({"role": {"$regex": "^admin_"}}).sort("id", ASCENDING)
    ]
    if q:
        all_users = [
            u
            for u in all_users
            if q in u["name"].lower() or q in u["username"].lower() or q in (u.get("dept") or "").lower()
        ]
    page = all_users[offset : offset + limit]
    items = []
    for u in page:
        warn_count = db.warnings.count_documents({"user_id": u["id"]})
        items.append(
            {
                "id": u["id"],
                "username": u["username"],
                "name": u["name"],
                "dept": u.get("dept", ""),
                "banned": bool(u.get("banned", False)),
                "warning_count": warn_count,
                "rating": get_rating_summary(db, u["id"]),
            }
        )
    return jsonify({"items": items, "total": len(all_users), "admins": admins})


@bp.get("/users/<int:user_id>/warnings")
@require_permission("view_user_warnings")
def user_warnings(user_id: int):
    db = g.db
    target = db.users.find_one({"id": user_id})
    if not target or is_admin_role(target.get("role")):
        return jsonify({"error": "User not found."}), 404
    rows = db.warnings.find({"user_id": user_id}).sort("created_at", DESCENDING)
    return jsonify(
        {
            "items": [
                {
                    "id": w["id"],
                    "reason": w["reason"],
                    "admin_id": w.get("admin_id"),
                    "created_at": w["created_at"].isoformat(),
                }
                for w in rows
            ]
        }
    )


@bp.get("/users/<int:user_id>/ratings")
@require_permission("view_user_ratings")
def user_ratings(user_id: int):
    db = g.db
    target = db.users.find_one({"id": user_id})
    if not target or is_admin_role(target.get("role")):
        return jsonify({"error": "User not found."}), 404
    rows = db.ratings.find({"ratee_id": user_id}).sort("created_at", DESCENDING).limit(50)
    items = []
    for r in rows:
        rater = db.users.find_one({"id": r["rater_id"]}, {"username": 1})
        items.append(
            {
                "id": r["id"],
                "rater_id": r["rater_id"],
                "rater_username": rater["username"] if rater else "unknown",
                "stars": r["stars"],
                "created_at": r["created_at"].isoformat(),
            }
        )
    return jsonify({"items": items})


@bp.get("/audit-log")
@require_permission("owner_only")
def list_audit_log():
    db = g.db
    limit, offset = pagination_params(request)
    rows = (
        db.audit_log.find()
        .sort([("at", DESCENDING), ("id", DESCENDING)])
        .skip(offset)
        .limit(limit)
    )
    total = db.audit_log.count_documents({})
    return jsonify(
        {
            "items": [
                {
                    "id": a["id"],
                    "actor_id": a.get("actor_id"),
                    "action": a["action"],
                    "target": a.get("target", ""),
                    "meta": a.get("meta", ""),
                    "at": a["at"].isoformat(),
                }
                for a in rows
            ],
            "total": total,
        }
    )


@bp.post("/users/<int:user_id>/warn")
@require_permission("warn_user")
def warn_user(user_id: int):
    db = g.db
    me = g.current_user
    target = db.users.find_one({"id": user_id})
    if not target or is_admin_role(target.get("role")):
        return jsonify({"error": "User not found."}), 404
    try:
        data = AdminWarnSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    reason = sanitize_text(data.reason, 200)
    now = utcnow()
    db.warnings.insert_one(
        {
            "id": next_id(db, "warnings"),
            "user_id": target["id"],
            "reason": reason,
            "admin_id": me["id"],
            "created_at": now,
        }
    )
    warn_count = db.warnings.count_documents({"user_id": target["id"]})
    suspended_msg = ""
    banned = bool(target.get("banned", False))
    if warn_count >= 3:
        db.users.update_one({"id": target["id"]}, {"$set": {"banned": True}})
        banned = True
        suspended_msg = " Your account has been suspended."

    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": target["id"],
            "type": "warning",
            "payload": f"⚠ Warning from admin ({warn_count}/3): {reason}{suspended_msg}",
            "read": False,
            "created_at": now,
        }
    )
    write_audit_log(db, me["id"], "warn_user", f"user:{target['id']}", f"count={warn_count}")
    return jsonify({"ok": True, "warning_count": warn_count, "banned": banned})


@bp.post("/users/<int:user_id>/ban")
@require_permission("ban_user")
def ban_user(user_id: int):
    db = g.db
    me = g.current_user
    target = db.users.find_one({"id": user_id})
    if not target or is_admin_role(target.get("role")):
        return jsonify({"error": "User not found."}), 404
    db.users.update_one({"id": target["id"]}, {"$set": {"banned": True}})
    write_audit_log(db, me["id"], "ban_user", f"user:{target['id']}")
    return jsonify({"ok": True})


@bp.post("/users/<int:user_id>/restore")
@require_permission("restore_user")
def restore_user(user_id: int):
    db = g.db
    me = g.current_user
    target = db.users.find_one({"id": user_id})
    if not target or is_admin_role(target.get("role")):
        return jsonify({"error": "User not found."}), 404
    db.users.update_one({"id": target["id"]}, {"$set": {"banned": False}})
    write_audit_log(db, me["id"], "restore_user", f"user:{target['id']}")
    return jsonify({"ok": True})


@bp.delete("/users/<int:user_id>")
@require_permission("owner_only")
def remove_user(user_id: int):
    db = g.db
    me = g.current_user
    target = db.users.find_one({"id": user_id})
    if not target or is_admin_role(target.get("role")):
        return jsonify({"error": "User not found."}), 404
    delete_user_cascade(db, user_id)
    write_audit_log(db, me["id"], "remove_user", f"user:{user_id}")
    return jsonify({"ok": True})


@bp.delete("/groups/<int:group_id>")
@require_permission("owner_only")
def delete_group(group_id: int):
    db = g.db
    me = g.current_user
    grp = db.groups.find_one({"id": group_id})
    if not grp:
        return jsonify({"error": "Group not found."}), 404
    if grp.get("official"):
        return jsonify({"error": "Cannot delete official group."}), 400
    delete_group_cascade(db, group_id)
    write_audit_log(db, me["id"], "delete_group", f"group:{group_id}")
    return jsonify({"ok": True})
