from flask import Blueprint, g, jsonify, request
from pydantic import ValidationError
from pymongo import ASCENDING, DESCENDING

from ..db import next_id, utcnow
from ..helpers import (
    get_blocked_ids,
    get_connected_ids,
    get_user_profile_dict,
    get_user_tags,
    next_rate_timestamp,
    pagination_params,
)
from ..matching import compute_match
from ..schemas import CircleProgressSchema, CreateCircleSchema, CreateHighlightSchema, PostBodySchema
from ..security import display_name, is_admin_role, sanitize_text, unsafe

bp = Blueprint("circles", __name__, url_prefix="/api")


@bp.get("/circles")
def list_circles():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    limit, offset = pagination_params(request)
    circles = list(db.goal_circles.find().sort("id", ASCENDING).skip(offset).limit(limit))
    items = []
    for c in circles:
        members = list(db.circle_members.find({"circle_id": c["id"]}))
        mine = next((m for m in members if m["user_id"] == me_id), None)
        avg = round(sum(m.get("progress", 0) for m in members) / len(members)) if members else 0
        items.append(
            {
                "id": c["id"],
                "title": c["title"],
                "target_date": c.get("target_date", ""),
                "member_count": len(members),
                "avg_progress": avg,
                "is_member": mine is not None,
                "my_progress": mine.get("progress", 0) if mine else 0,
            }
        )
    return jsonify({"items": items})


@bp.post("/circles")
def create_circle():
    db = g.db
    me = g.current_user
    try:
        data = CreateCircleSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    title = sanitize_text(data.title, 80)
    if len(title) < 3 or unsafe(title):
        return jsonify({"error": "Enter a clean goal (3+ chars)."}), 400

    circle_doc = {
        "id": next_id(db, "goal_circles"),
        "title": title,
        "target_date": sanitize_text(data.target_date, 20),
        "creator_id": me["id"],
    }
    db.goal_circles.insert_one(circle_doc)
    db.circle_members.insert_one({"circle_id": circle_doc["id"], "user_id": me["id"], "progress": 0})
    return jsonify({"id": circle_doc["id"], "title": circle_doc["title"], "target_date": circle_doc["target_date"]}), 201


@bp.post("/circles/<int:circle_id>/join")
def join_circle(circle_id: int):
    db = g.db
    me = g.current_user
    circle = db.goal_circles.find_one({"id": circle_id}, {"id": 1})
    if not circle:
        return jsonify({"error": "Circle not found."}), 404
    if db.circle_members.find_one({"circle_id": circle_id, "user_id": me["id"]}, {"_id": 1}):
        return jsonify({"error": "Already a member."}), 409
    db.circle_members.insert_one({"circle_id": circle_id, "user_id": me["id"], "progress": 0})
    return jsonify({"ok": True})


@bp.patch("/circles/<int:circle_id>/progress")
def update_circle_progress(circle_id: int):
    db = g.db
    me = g.current_user
    mem = db.circle_members.find_one({"circle_id": circle_id, "user_id": me["id"]})
    if not mem:
        return jsonify({"error": "Join this circle first."}), 403
    try:
        data = CircleProgressSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400
    db.circle_members.update_one(
        {"circle_id": circle_id, "user_id": me["id"]},
        {"$set": {"progress": data.progress}},
    )
    return jsonify({"ok": True, "progress": data.progress})


@bp.get("/circles/<int:circle_id>/posts")
def list_circle_posts(circle_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    if not db.circle_members.find_one({"circle_id": circle_id, "user_id": me_id}, {"_id": 1}):
        return jsonify({"error": "Circle posts are for members only."}), 403

    limit, offset = pagination_params(request)
    blocked = get_blocked_ids(db, me_id)
    connected = get_connected_ids(db, me_id)
    is_admin = is_admin_role(me.get("role"))

    rows = (
        db.posts.find({"kind": "circle", "parent_id": circle_id})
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
                "body": p["body"],
                "created_at": p["created_at"].isoformat(),
            }
        )
    return jsonify({"items": items})


@bp.post("/circles/<int:circle_id>/posts")
def create_circle_post(circle_id: int):
    db = g.db
    me = g.current_user
    if not db.circle_members.find_one({"circle_id": circle_id, "user_id": me["id"]}, {"_id": 1}):
        return jsonify({"error": "Circle posts are for members only."}), 403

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

    now = utcnow()
    p_doc = {
        "id": next_id(db, "posts"),
        "kind": "circle",
        "parent_id": circle_id,
        "author_id": me["id"],
        "body": body,
        "created_at": now,
    }
    db.posts.insert_one(p_doc)
    return jsonify({"id": p_doc["id"], "body": p_doc["body"], "created_at": now.isoformat()}), 201


@bp.post("/highlights")
def create_highlight():
    db = g.db
    me = g.current_user
    try:
        data = CreateHighlightSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    body = sanitize_text(data.body, 300)
    if not body:
        return jsonify({"error": "Highlight cannot be empty."}), 400
    err = unsafe(body)
    if err:
        return jsonify({"error": err}), 400

    hl_doc = {
        "id": next_id(db, "highlights"),
        "author_id": me["id"],
        "body": body,
        "audience": data.audience,
        "created_at": utcnow(),
    }
    db.highlights.insert_one(hl_doc)
    return jsonify({"id": hl_doc["id"], "body": hl_doc["body"], "audience": hl_doc["audience"]}), 201


@bp.delete("/highlights/<int:hl_id>")
def delete_highlight(hl_id: int):
    db = g.db
    me = g.current_user
    hl = db.highlights.find_one({"id": hl_id})
    if not hl:
        return jsonify({"error": "Highlight not found."}), 404
    if hl["author_id"] != me["id"] and not is_admin_role(me.get("role")):
        return jsonify({"error": "Not allowed."}), 403
    db.highlights.delete_one({"id": hl_id})
    return jsonify({"ok": True})


@bp.get("/feed")
def get_feed():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    is_admin = is_admin_role(me.get("role"))
    blocked = get_blocked_ids(db, me_id)
    connected = get_connected_ids(db, me_id)

    groups_count = db.group_members.count_documents({"user_id": me_id})
    pending_count = db.connections.count_documents(
        {
            "status": "pend",
            "requester_id": {"$ne": me_id},
            "$or": [{"user_a": me_id}, {"user_b": me_id}],
        }
    )

    official_groups = [g_doc["id"] for g_doc in db.groups.find({"official": True}, {"id": 1})]
    announcements = []
    if official_groups:
        ann_posts = (
            db.posts.find({"kind": "group", "parent_id": {"$in": official_groups}})
            .sort([("created_at", DESCENDING), ("id", DESCENDING)])
            .limit(3)
        )
        for p in ann_posts:
            author = db.users.find_one({"id": p["author_id"]})
            if author and not author.get("banned"):
                announcements.append(
                    {
                        "id": p["id"],
                        "author_name": display_name(author, me_id, author["id"] in connected, is_admin),
                        "body": p["body"],
                        "created_at": p["created_at"].isoformat(),
                    }
                )

    all_hls = db.highlights.find().sort([("created_at", DESCENDING), ("id", DESCENDING)]).limit(40)
    highlights = []
    for h in all_hls:
        if h["author_id"] in blocked:
            continue
        author = db.users.find_one({"id": h["author_id"]})
        if not author or author.get("banned"):
            continue
        is_conn = author["id"] in connected
        if author["id"] == me_id or is_admin or h.get("audience") == "all" or is_conn:
            highlights.append(
                {
                    "id": h["id"],
                    "author_id": author["id"],
                    "author_name": display_name(author, me_id, is_conn, is_admin),
                    "body": h["body"],
                    "audience": h["audience"],
                    "created_at": h["created_at"].isoformat(),
                }
            )
            if len(highlights) >= 8:
                break

    rate_suggestions = []
    for cid in connected:
        if cid in blocked:
            continue
        u = db.users.find_one({"id": cid})
        if u and not u.get("banned") and next_rate_timestamp(db, me_id, u["id"]) is None:
            rate_suggestions.append({"id": u["id"], "name": u["name"]})
            if len(rate_suggestions) >= 3:
                break

    me_profile = get_user_profile_dict(db, me)
    candidates = db.users.find({"id": {"$ne": me_id}, "role": "user", "banned": False})
    recs = []
    for u in candidates:
        uid = u["id"]
        if uid in blocked:
            continue
        is_conn = uid in connected
        if u.get("hidden") and not is_conn and not is_admin:
            continue
        tags = get_user_tags(db, u)
        m = compute_match(
            me_profile,
            {
                "id": uid,
                "dept": u.get("dept", ""),
                "year": u.get("year", ""),
                "level": u.get("level", ""),
                **tags,
            },
        )
        recs.append(
            {
                "id": uid,
                "name": display_name(u, me_id, is_conn, is_admin),
                "match": m,
            }
        )
    recs.sort(key=lambda x: x["match"]["pct"], reverse=True)

    return jsonify(
        {
            "stats": {
                "connections": len([c for c in connected if c not in blocked]),
                "groups": groups_count,
                "pending_requests": pending_count,
            },
            "rate_suggestions": rate_suggestions,
            "recommended": recs[:3],
            "announcements": announcements,
            "highlights": highlights,
        }
    )
