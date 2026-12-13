from datetime import timedelta
from flask import Blueprint, g, jsonify, request
from pydantic import ValidationError
from pymongo import ASCENDING, DESCENDING

from ..db import naive_utc, next_id, utcnow
from ..helpers import get_blocked_ids, get_connected_ids, pagination_params
from ..schemas import CreateGroupSchema, GroupRequestSchema, PostBodySchema
from ..security import display_name, has_permission, is_admin_role, sanitize_text, unsafe, write_audit_log

bp = Blueprint("groups", __name__, url_prefix="/api")

POST_RATE_LIMIT = timedelta(seconds=3)


@bp.get("/groups")
def list_groups():
    db = g.db
    me = g.current_user
    limit, offset = pagination_params(request)
    groups = list(db.groups.find().sort("id", ASCENDING).skip(offset).limit(limit))
    my_gids = {m["group_id"] for m in db.group_members.find({"user_id": me["id"]}, {"group_id": 1})}
    items = []
    for grp in groups:
        cnt = db.group_members.count_documents({"group_id": grp["id"]})
        items.append(
            {
                "id": grp["id"],
                "name": grp["name"],
                "description": grp.get("description", ""),
                "official": bool(grp.get("official", False)),
                "member_count": cnt,
                "is_member": grp["id"] in my_gids,
            }
        )
    return jsonify({"items": items})


@bp.post("/groups")
def create_group():
    db = g.db
    me = g.current_user
    if not has_permission(me.get("role"), "decide_group_requests"):
        return jsonify({"error": "Admin privileges required."}), 403
    try:
        data = CreateGroupSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    name = sanitize_text(data.name, 60)
    desc = sanitize_text(data.description, 200)
    if unsafe(f"{name} {desc}"):
        return jsonify({"error": "Enter a clean name and description."}), 400
    display_grp_name = (
        name
        if name.startswith(("🏛", "💻", "📚", "🚀", "⚽", "🎵", "🎨", "🎓", "🏆", "💼", "👥"))
        else f"👥 {name}"
    )
    if db.groups.find_one({"name": display_grp_name}, {"_id": 1}):
        return jsonify({"error": "Group name already exists."}), 409

    grp_doc = {
        "id": next_id(db, "groups"),
        "name": display_grp_name,
        "description": desc,
        "official": data.official,
        "created_by": me["id"],
    }
    db.groups.insert_one(grp_doc)
    write_audit_log(db, me["id"], "create_group", f"group:{grp_doc['id']}", display_grp_name)
    return jsonify({"id": grp_doc["id"], "name": grp_doc["name"], "official": grp_doc["official"]}), 201


@bp.post("/groups/<int:group_id>/join")
def join_group(group_id: int):
    db = g.db
    me = g.current_user
    grp = db.groups.find_one({"id": group_id})
    if not grp:
        return jsonify({"error": "Group not found."}), 404
    if grp.get("official"):
        return jsonify({"error": "Official group does not require joining."}), 400
    db.group_members.update_one(
        {"group_id": group_id, "user_id": me["id"]},
        {"$setOnInsert": {"group_id": group_id, "user_id": me["id"]}},
        upsert=True,
    )
    return jsonify({"ok": True})


@bp.post("/groups/<int:group_id>/leave")
def leave_group(group_id: int):
    db = g.db
    me = g.current_user
    db.group_members.delete_one({"group_id": group_id, "user_id": me["id"]})
    return jsonify({"ok": True})


@bp.get("/groups/<int:group_id>/posts")
def list_group_posts(group_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    grp = db.groups.find_one({"id": group_id}, {"id": 1})
    if not grp:
        return jsonify({"error": "Group not found."}), 404

    limit, offset = pagination_params(request)
    blocked = get_blocked_ids(db, me_id)
    connected = get_connected_ids(db, me_id)
    is_admin = is_admin_role(me.get("role"))

    rows = (
        db.posts.find({"kind": "group", "parent_id": group_id})
        .sort([("created_at", DESCENDING), ("id", DESCENDING)])
        .skip(offset)
        .limit(limit)
    )

    items = []
    for p in rows:
        if p["author_id"] in blocked:
            continue
        author = db.users.find_one({"id": p["author_id"]})
        if not author or author.get("banned"):
            continue
        items.append(
            {
                "id": p["id"],
                "author_id": author["id"],
                "author_name": display_name(author, me_id, author["id"] in connected, is_admin),
                "author_role": author.get("role", "user"),
                "body": p["body"],
                "created_at": p["created_at"].isoformat(),
            }
        )
    return jsonify({"items": items})


@bp.post("/groups/<int:group_id>/posts")
def create_group_post(group_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    grp = db.groups.find_one({"id": group_id})
    if not grp:
        return jsonify({"error": "Group not found."}), 404

    if grp.get("official"):
        if not has_permission(me.get("role"), "manage_official_group"):
            return jsonify({"error": "Only college authorities can post here."}), 403
    else:
        if not db.group_members.find_one({"group_id": group_id, "user_id": me_id}, {"_id": 1}):
            return jsonify({"error": "Join this group to post."}), 403

    try:
        data = PostBodySchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    body = sanitize_text(data.body, 500)
    if not body:
        return jsonify({"error": "Post cannot be empty."}), 400
    err = unsafe(body)
    if err:
        return jsonify({"error": err}), 400

    last_post = db.posts.find_one(
        {"author_id": me_id},
        sort=[("created_at", DESCENDING), ("id", DESCENDING)],
    )
    if last_post:
        last_dt = naive_utc(last_post["created_at"])
        if utcnow() - last_dt < POST_RATE_LIMIT:
            return jsonify({"error": "Slow down a little."}), 429

    now = utcnow()
    p_doc = {
        "id": next_id(db, "posts"),
        "kind": "group",
        "parent_id": group_id,
        "author_id": me_id,
        "body": body,
        "created_at": now,
    }
    db.posts.insert_one(p_doc)
    return jsonify({"id": p_doc["id"], "body": p_doc["body"], "created_at": now.isoformat()}), 201


@bp.post("/group-requests")
def create_group_request():
    db = g.db
    me = g.current_user
    try:
        data = GroupRequestSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    name = sanitize_text(data.name, 60)
    desc = sanitize_text(data.description, 200)
    why = sanitize_text(data.why, 200)
    if unsafe(f"{name} {desc} {why}"):
        return jsonify({"error": "Enter a clean name, description, and purpose."}), 400

    gr_doc = {
        "id": next_id(db, "group_requests"),
        "requester_id": me["id"],
        "name": name,
        "description": desc,
        "why": why,
        "status": "pend",
        "decided_by": None,
    }
    db.group_requests.insert_one(gr_doc)
    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": me["id"],
            "type": "group_request_submitted",
            "payload": f"Group request submitted for admin approval: {name}",
            "read": False,
            "created_at": utcnow(),
        }
    )
    return jsonify({"id": gr_doc["id"], "status": gr_doc["status"]}), 201
