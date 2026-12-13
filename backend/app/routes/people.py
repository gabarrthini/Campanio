from flask import Blueprint, g, jsonify, request
from pymongo import DESCENDING

from ..helpers import (
    get_blocked_ids,
    get_connection,
    get_rating_summary,
    get_user_profile_dict,
    get_user_tags,
    is_blocked,
    is_connected,
    next_rate_timestamp,
    pagination_params,
)
from ..matching import compute_match
from ..security import display_name, is_admin_role

bp = Blueprint("people", __name__, url_prefix="/api/people")


def _field_visible(priv: dict | None, field: str, is_self: bool, connected: bool, is_admin: bool) -> bool:
    if is_self or connected or is_admin:
        return True
    if not priv:
        return True
    return priv.get(field, "all") == "all"


@bp.get("")
def list_people():
    db = g.db
    me = g.current_user
    me_id = me["id"]
    is_admin = is_admin_role(me.get("role"))
    limit, offset = pagination_params(request)

    q = (request.args.get("q") or "").strip().lower()
    interest = (request.args.get("interest") or "").strip().lower()
    year = (request.args.get("year") or "").strip()
    level = (request.args.get("level") or "").strip()
    looking_for = (request.args.get("looking_for") or "").strip().lower()

    blocked = get_blocked_ids(db, me_id)
    me_profile = get_user_profile_dict(db, me)

    users = list(db.users.find({"id": {"$ne": me_id}, "role": "user", "banned": False}))

    results = []
    for u in users:
        uid = u["id"]
        if uid in blocked:
            continue
        conn = get_connection(db, me_id, uid)
        connected = conn is not None and conn.get("status") == "ok"
        if u.get("hidden") and not connected and not is_admin:
            continue
        if year and u.get("year") != year:
            continue
        if level and u.get("level") != level:
            continue

        tags = get_user_tags(db, u)
        dname = display_name(u, me_id, connected, is_admin)

        if q:
            haystack = " ".join([dname, u.get("dept", ""), *tags["interests"], *tags["skills"]]).lower()
            if q not in haystack:
                continue
        if interest:
            if not any(interest in x.lower() for x in tags["interests"] + tags["goals"]):
                continue
        if looking_for:
            if not any(looking_for in x.lower() for x in tags["looking_for"]):
                continue

        target_profile = {
            "id": uid,
            "dept": u.get("dept", ""),
            "year": u.get("year", ""),
            "level": u.get("level", ""),
            **tags,
        }
        m = compute_match(me_profile, target_profile)
        rat = get_rating_summary(db, uid)

        if conn is None:
            conn_status = "none"
        elif conn.get("status") == "ok":
            conn_status = "ok"
        elif conn.get("requester_id") == me_id:
            conn_status = "pend_sent"
        else:
            conn_status = "pend_recv"

        results.append(
            {
                "id": uid,
                "username": u["username"],
                "name": dname,
                "dept": u.get("dept", ""),
                "year": u.get("year", ""),
                "level": u.get("level", ""),
                "interests": tags["interests"],
                "allow_requests": bool(u.get("allow_requests", True)),
                "conn_status": conn_status,
                "match": m,
                "rating": rat,
                "can_rate": connected and next_rate_timestamp(db, me_id, uid) is None,
            }
        )

    results.sort(key=lambda x: x["match"]["pct"], reverse=True)
    return jsonify({"items": results[offset : offset + limit], "total": len(results)})


@bp.get("/by-username/<string:username>")
def get_person_by_username(username: str):
    u = g.db.users.find_one({"username": username.strip().lower()}, {"id": 1})
    if not u:
        return jsonify({"error": "User not found."}), 404
    return get_person(u["id"])


@bp.get("/<int:user_id>")
def get_person(user_id: int):
    db = g.db
    me = g.current_user
    me_id = me["id"]
    is_admin = is_admin_role(me.get("role"))

    u = db.users.find_one({"id": user_id})
    if not u or (u.get("banned") and not is_admin):
        return jsonify({"error": "User not found."}), 404
    if u["id"] != me_id and is_blocked(db, me_id, u["id"]):
        return jsonify({"error": "User not found."}), 404

    connected = is_connected(db, me_id, u["id"])
    is_self = u["id"] == me_id
    if u.get("hidden") and not is_self and not connected and not is_admin:
        return jsonify({"error": "User not found."}), 404

    dname = display_name(u, me_id, connected, is_admin)
    priv = u.get("privacy") or {}

    if priv.get("profile_vis") == "conn" and not is_self and not connected and not is_admin:
        return jsonify({"id": u["id"], "username": u["username"], "name": dname, "restricted": True})

    tags = get_user_tags(db, u)
    me_profile = get_user_profile_dict(db, me)
    target_profile = {
        "id": u["id"],
        "dept": u.get("dept", ""),
        "year": u.get("year", ""),
        "level": u.get("level", ""),
        **tags,
    }
    m = compute_match(me_profile, target_profile) if not is_self else {"pct": 0, "common": []}

    hls = list(db.highlights.find({"author_id": u["id"]}).sort("created_at", DESCENDING).limit(20))
    visible_hls = [
        {
            "id": h["id"],
            "body": h["body"],
            "audience": h["audience"],
            "created_at": h["created_at"].isoformat(),
        }
        for h in hls
        if is_self or is_admin or h.get("audience") == "all" or connected
    ]

    bio_ok = _field_visible(priv, "bio_vis", is_self, connected, is_admin)
    goals_ok = _field_visible(priv, "goals_vis", is_self, connected, is_admin)
    skills_ok = _field_visible(priv, "skills_vis", is_self, connected, is_admin)

    return jsonify(
        {
            "id": u["id"],
            "username": u["username"],
            "name": dname,
            "dept": u.get("dept", ""),
            "year": u.get("year", ""),
            "level": u.get("level", ""),
            "restricted": False,
            "bio": u.get("bio", "") if bio_ok else None,
            "bio_private": not bio_ok,
            "goals": tags["goals"] if goals_ok else None,
            "goals_private": not goals_ok,
            "skills": tags["skills"] if skills_ok else None,
            "skills_private": not skills_ok,
            "interests": tags["interests"],
            "looking_for": tags["looking_for"],
            "rating": get_rating_summary(db, u["id"]),
            "match": m,
            "connected": connected,
            "highlights": visible_hls,
        }
    )
