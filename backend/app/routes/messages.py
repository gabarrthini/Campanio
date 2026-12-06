from datetime import timedelta
from flask import Blueprint, g, jsonify, request
from pydantic import ValidationError
from pymongo import ASCENDING, DESCENDING

from ..db import naive_utc, next_id, utcnow
from ..helpers import (
    is_blocked,
    is_connected,
    next_rate_timestamp,
    pagination_params,
)
from ..schemas import RatingSchema, SendMessageSchema
from ..security import has_pii, sanitize_text, unsafe

bp = Blueprint("messages", __name__, url_prefix="/api")

MSG_RATE_LIMIT = timedelta(seconds=1.5)


@bp.get("/messages/<int:peer_id>")
def get_messages(peer_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    if is_blocked(db, me_id, peer_id) or not is_connected(db, me_id, peer_id):
        return jsonify({"error": "You can only message accepted connections."}), 403

    limit, offset = pagination_params(request)
    db.messages.update_many(
        {"sender_id": peer_id, "recipient_id": me_id, "read": False},
        {"$set": {"read": True}},
    )

    rows = (
        db.messages.find(
            {
                "$or": [
                    {"sender_id": me_id, "recipient_id": peer_id},
                    {"sender_id": peer_id, "recipient_id": me_id},
                ]
            }
        )
        .sort([("created_at", ASCENDING), ("id", ASCENDING)])
        .skip(offset)
        .limit(limit)
    )

    return jsonify(
        {
            "items": [
                {
                    "id": m["id"],
                    "sender_id": m["sender_id"],
                    "recipient_id": m["recipient_id"],
                    "body": m["body"],
                    "created_at": m["created_at"].isoformat(),
                    "read": bool(m.get("read", False)),
                }
                for m in rows
            ]
        }
    )


@bp.post("/messages/<int:peer_id>")
def send_message(peer_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    if is_blocked(db, me_id, peer_id) or not is_connected(db, me_id, peer_id):
        return jsonify({"error": "You can only message accepted connections."}), 403

    peer = db.users.find_one({"id": peer_id})
    if not peer or peer.get("banned"):
        return jsonify({"error": "User not found."}), 404
    if peer.get("who_can_message", "conn") == "nobody":
        return jsonify({"error": "This person has paused messages."}), 403

    try:
        data = SendMessageSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    body = sanitize_text(data.body, 500)
    if not body:
        return jsonify({"error": "Message cannot be empty."}), 400

    err = unsafe(body)
    if err:
        return jsonify({"error": err}), 400

    if has_pii(body) and not data.confirm:
        return (
            jsonify(
                {
                    "needs_confirm": True,
                    "error": "This looks like personal info (phone, email, password or OTP). Only share these with people you trust.",
                }
            ),
            409,
        )

    last_msg = db.messages.find_one(
        {"sender_id": me_id},
        sort=[("created_at", DESCENDING), ("id", DESCENDING)],
    )
    if last_msg:
        last_dt = naive_utc(last_msg["created_at"])
        if utcnow() - last_dt < MSG_RATE_LIMIT:
            return jsonify({"error": "Slow down a little."}), 429

    now = utcnow()
    msg_doc = {
        "id": next_id(db, "messages"),
        "sender_id": me_id,
        "recipient_id": peer_id,
        "body": body,
        "created_at": now,
        "read": False,
    }
    db.messages.insert_one(msg_doc)
    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": peer_id,
            "type": "message",
            "payload": f"New message from {me['name']}",
            "read": False,
            "created_at": now,
        }
    )
    return jsonify({"id": msg_doc["id"], "body": msg_doc["body"], "created_at": now.isoformat()}), 201


@bp.get("/notifications")
def list_notifications():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    limit, offset = pagination_params(request)
    rows = (
        db.notifications.find({"user_id": me_id})
        .sort([("created_at", DESCENDING), ("id", DESCENDING)])
        .skip(offset)
        .limit(limit)
    )
    unread = db.notifications.count_documents({"user_id": me_id, "read": False})
    return jsonify(
        {
            "items": [
                {
                    "id": n["id"],
                    "type": n["type"],
                    "payload": n["payload"],
                    "read": bool(n.get("read", False)),
                    "created_at": n["created_at"].isoformat(),
                }
                for n in rows
            ],
            "unread": unread,
        }
    )


@bp.post("/notifications/read")
def mark_notifications_read():
    db = g.db
    me = g.current_user
    db.notifications.update_many(
        {"user_id": me["id"], "read": False},
        {"$set": {"read": True}},
    )
    return jsonify({"ok": True})


@bp.post("/ratings/<int:ratee_id>")
def rate_user(ratee_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    if ratee_id == me_id:
        return jsonify({"error": "Cannot rate yourself."}), 400
    if is_blocked(db, me_id, ratee_id) or not is_connected(db, me_id, ratee_id):
        return jsonify({"error": "You can only rate accepted connections."}), 403

    try:
        data = RatingSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    unlock_at = next_rate_timestamp(db, me_id, ratee_id)
    if unlock_at is not None:
        return (
            jsonify(
                {
                    "error": "You can rate each connection once every 14 days.",
                    "next_rate_at": unlock_at.isoformat(),
                }
            ),
            429,
        )

    now = utcnow()
    db.ratings.insert_one(
        {
            "id": next_id(db, "ratings"),
            "rater_id": me_id,
            "ratee_id": ratee_id,
            "stars": data.stars,
            "created_at": now,
        }
    )
    db.notifications.insert_one(
        {
            "id": next_id(db, "notifications"),
            "user_id": ratee_id,
            "type": "rating",
            "payload": f"{me['name']} rated you {data.stars} ★",
            "read": False,
            "created_at": now,
        }
    )
    return jsonify({"ok": True}), 201
