from flask import Blueprint, g, jsonify, request
from pymongo import DESCENDING

from ..db import next_id, utcnow
from ..helpers import (
    get_blocked_ids,
    get_connection,
    is_blocked,
    next_rate_timestamp,
    pagination_params,
)
from ..security import display_name, is_admin_role

bp = Blueprint("connections", __name__, url_prefix="/api")


@bp.post("/connect/<int:user_id>")
def send_request(user_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    if user_id == me_id:
        return jsonify({"error": "Cannot connect to yourself."}), 400
    target = db.users.find_one({"id": user_id})
    if not target or target.get("banned") or is_admin_role(target.get("role")):
        return jsonify({"error": "User not found."}), 404
    if is_blocked(db, me_id, user_id):
        return jsonify({"error": "Cannot connect with this user."}), 403
    if not target.get("allow_requests", True):
        return jsonify({"error": "This user is not accepting connection requests."}), 403

    if get_connection(db, me_id, user_id):
        return jsonify({"error": "Connection or request already exists."}), 409

    ua, ub = (me_id, user_id) if me_id < user_id else (user_id, me_id)
    db.connections.insert_one(
        {
            "id": next_id(db, "connections"),
            "user_a": ua,
            "user_b": ub,
            "requester_id": me_id,
            "status": "pend",
            "created_at": utcnow(),
        }
    )
    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": user_id,
            "type": "conn_request",
            "payload": f"{me['name']} sent you a connection request",
            "read": False,
            "created_at": utcnow(),
        }
    )
    return jsonify({"ok": True}), 201


@bp.post("/connect/<int:user_id>/accept")
def accept_request(user_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    conn = get_connection(db, me_id, user_id)
    if not conn or conn.get("status") != "pend" or conn.get("requester_id") == me_id:
        return jsonify({"error": "Pending request not found."}), 404

    db.connections.update_one({"id": conn["id"]}, {"$set": {"status": "ok"}})
    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": user_id,
            "type": "conn_accepted",
            "payload": f"{me['name']} accepted your request",
            "read": False,
            "created_at": utcnow(),
        }
    )
    return jsonify({"ok": True})


@bp.post("/connect/<int:user_id>/decline")
def decline_request(user_id: int):
    db = g.db
    me = g.current_user
    conn = get_connection(db, me["id"], user_id)
    if not conn or conn.get("status") != "pend":
        return jsonify({"error": "Pending request not found."}), 404
    db.connections.delete_one({"id": conn["id"]})
    return jsonify({"ok": True})


@bp.delete("/connect/<int:user_id>")
def remove_connection(user_id: int):
    db = g.db
    me = g.current_user
    conn = get_connection(db, me["id"], user_id)
    if not conn:
        return jsonify({"error": "Connection not found."}), 404
    db.connections.delete_one({"id": conn["id"]})
    return jsonify({"ok": True})


@bp.get("/requests")
def list_requests():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    limit, offset = pagination_params(request)
    blocked = get_blocked_ids(db, me_id)

    rows = db.connections.find(
        {
            "status": "pend",
            "requester_id": {"$ne": me_id},
            "$or": [{"user_a": me_id}, {"user_b": me_id}],
        }
    ).sort("created_at", DESCENDING)

    items = []
    for c in rows:
        other_id = c["requester_id"]
        if other_id in blocked:
            continue
        u = db.users.find_one({"id": other_id})
        if not u or u.get("banned"):
            continue
        items.append(
            {
                "id": u["id"],
                "username": u["username"],
                "name": display_name(u, me_id, False, is_admin_role(me.get("role"))),
                "dept": u.get("dept", ""),
            }
        )
    return jsonify({"items": items[offset : offset + limit], "total": len(items)})


@bp.get("/connections")
def list_connections():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    limit, offset = pagination_params(request)
    blocked = get_blocked_ids(db, me_id)

    rows = db.connections.find(
        {
            "status": "ok",
            "$or": [{"user_a": me_id}, {"user_b": me_id}],
        }
    )

    items = []
    for c in rows:
        other_id = c["user_b"] if c["user_a"] == me_id else c["user_a"]
        if other_id in blocked:
            continue
        u = db.users.find_one({"id": other_id})
        if not u or u.get("banned"):
            continue
        items.append(
            {
                "id": u["id"],
                "username": u["username"],
                "name": u["name"],
                "dept": u.get("dept", ""),
                "can_rate": next_rate_timestamp(db, me_id, u["id"]) is None,
            }
        )
    return jsonify({"items": items[offset : offset + limit], "total": len(items)})


@bp.post("/block/<int:user_id>")
def block_user(user_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    if user_id == me_id:
        return jsonify({"error": "Cannot block yourself."}), 400
    target = db.users.find_one({"id": user_id}, {"id": 1})
    if not target:
        return jsonify({"error": "User not found."}), 404

    db.blocks.update_one(
        {"blocker_id": me_id, "blocked_id": user_id},
        {"$setOnInsert": {"blocker_id": me_id, "blocked_id": user_id}},
        upsert=True,
    )
    conn = get_connection(db, me_id, user_id)
    if conn:
        db.connections.delete_one({"id": conn["id"]})
    return jsonify({"ok": True})


@bp.delete("/block/<int:user_id>")
def unblock_user(user_id: int):
    db = g.db
    me = g.current_user
    db.blocks.delete_one({"blocker_id": me["id"], "blocked_id": user_id})
    return jsonify({"ok": True})


@bp.get("/blocks")
def list_blocks():
    db = g.db
    me = g.current_user
    limit, offset = pagination_params(request)
    rows = db.blocks.find({"blocker_id": me["id"]})
    items = []
    for b in rows:
        u = db.users.find_one({"id": b["blocked_id"]})
        if u:
            items.append({"id": u["id"], "username": u["username"], "name": u["name"]})
    return jsonify({"items": items[offset : offset + limit], "total": len(items)})


@bp.get("/safety")
def safety_check():
    me = g.current_user
    priv = me.get("privacy") or {}
    fv_conn = any(priv.get(k) == "conn" for k in ("bio_vis", "goals_vis", "skills_vis"))
    checks = [
        {"label": "Some details limited to connections", "ok": fv_conn},
        {"label": "Alias mode on", "ok": bool(me.get("alias_mode"))},
        {"label": "Messages from connections only", "ok": me.get("who_can_message", "conn") != "nobody"},
        {"label": "Profile visible to connections only", "ok": priv.get("profile_vis") == "conn"},
        {"label": "Hidden from search and recommendations", "ok": bool(me.get("hidden"))},
    ]
    score = sum(1 for c in checks if c["ok"])
    return jsonify({"score": score, "max": 5, "checks": checks})
