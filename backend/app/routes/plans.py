from flask import Blueprint, g, jsonify, request
from pydantic import ValidationError
from pymongo import DESCENDING

from ..db import next_id
from ..helpers import get_blocked_ids, get_connected_ids, pagination_params
from ..schemas import CreateContentSchema, CreatePlanSchema
from ..security import display_name, is_admin_role, is_valid_https_link, sanitize_text, unsafe

bp = Blueprint("plans", __name__, url_prefix="/api")


@bp.get("/plans")
def list_plans():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    limit, offset = pagination_params(request)
    blocked = get_blocked_ids(db, me_id)
    connected = get_connected_ids(db, me_id)
    is_admin = is_admin_role(me.get("role"))

    my_sub_ids = {s["plan_id"] for s in db.subscriptions.find({"user_id": me_id}, {"plan_id": 1})}

    approved_rows = (
        db.subscription_plans.find({"status": "ok", "author_id": {"$ne": me_id}})
        .sort("id", DESCENDING)
        .skip(offset)
        .limit(limit)
    )

    explore = []
    for p in approved_rows:
        if p["author_id"] in blocked:
            continue
        author = db.users.find_one({"id": p["author_id"]})
        if not author or author.get("banned"):
            continue
        explore.append(
            {
                "id": p["id"],
                "author_id": author["id"],
                "author_name": display_name(author, me_id, author["id"] in connected, is_admin),
                "title": p["title"],
                "description": p["description"],
                "price": p["price"],
                "subscribed": p["id"] in my_sub_ids,
            }
        )

    my_rows = db.subscription_plans.find({"author_id": me_id}).sort("id", DESCENDING).limit(50)
    mine = [
        {
            "id": p["id"],
            "title": p["title"],
            "description": p["description"],
            "price": p["price"],
            "status": p["status"],
        }
        for p in my_rows
    ]
    return jsonify({"explore": explore, "mine": mine})


@bp.post("/plans")
def create_plan():
    db = g.db
    me = g.current_user
    try:
        data = CreatePlanSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    title = sanitize_text(data.title, 80)
    desc = sanitize_text(data.description, 300)
    err = unsafe(f"{title} {desc}")
    if err:
        return jsonify({"error": err}), 400

    plan_doc = {
        "id": next_id(db, "subscription_plans"),
        "author_id": me["id"],
        "title": title,
        "description": desc,
        "price": data.price,
        "status": "pend",
    }
    db.subscription_plans.insert_one(plan_doc)
    return jsonify({"id": plan_doc["id"], "status": plan_doc["status"]}), 201


@bp.post("/plans/<int:plan_id>/subscribe")
def subscribe_plan(plan_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    plan = db.subscription_plans.find_one({"id": plan_id})
    if not plan or plan.get("status") != "ok":
        return jsonify({"error": "Approved plan not found."}), 404
    if plan["author_id"] == me_id:
        return jsonify({"error": "Cannot subscribe to your own plan."}), 400
    if db.subscriptions.find_one({"user_id": me_id, "plan_id": plan_id}, {"_id": 1}):
        return jsonify({"error": "Already subscribed."}), 409

    db.subscriptions.insert_one(
        {
            "id": next_id(db, "subscriptions"),
            "user_id": me_id,
            "plan_id": plan_id,
        }
    )
    return jsonify({"ok": True}), 201


@bp.get("/content")
def list_content():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    limit, offset = pagination_params(request)
    blocked = get_blocked_ids(db, me_id)
    connected = get_connected_ids(db, me_id)
    is_admin = is_admin_role(me.get("role"))

    approved_rows = (
        db.shared_content.find({"status": "ok"})
        .sort("id", DESCENDING)
        .skip(offset)
        .limit(limit)
    )

    items = []
    for c in approved_rows:
        if c["author_id"] in blocked:
            continue
        author = db.users.find_one({"id": c["author_id"]})
        if not author or author.get("banned"):
            continue
        items.append(
            {
                "id": c["id"],
                "author_id": author["id"],
                "author_name": display_name(author, me_id, author["id"] in connected, is_admin),
                "type": c["type"],
                "title": c["title"],
                "description": c["description"],
                "https_link": c.get("https_link", ""),
            }
        )

    my_rows = db.shared_content.find({"author_id": me_id}).sort("id", DESCENDING).limit(50)
    mine = [
        {
            "id": c["id"],
            "type": c["type"],
            "title": c["title"],
            "description": c["description"],
            "https_link": c.get("https_link", ""),
            "status": c["status"],
        }
        for c in my_rows
    ]
    return jsonify({"items": items, "mine": mine})


@bp.post("/content")
def create_content():
    db = g.db
    me = g.current_user
    try:
        data = CreateContentSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    title = sanitize_text(data.title, 80)
    desc = sanitize_text(data.description, 300)
    link = data.https_link.strip()

    err = unsafe(f"{title} {desc}")
    if err:
        return jsonify({"error": err}), 400
    if not is_valid_https_link(link):
        return jsonify({"error": "The link must start with https://"}), 400

    c_doc = {
        "id": next_id(db, "shared_content"),
        "author_id": me["id"],
        "type": data.type,
        "title": title,
        "description": desc,
        "https_link": link,
        "status": "pend",
    }
    db.shared_content.insert_one(c_doc)
    return jsonify({"id": c_doc["id"], "status": c_doc["status"]}), 201
