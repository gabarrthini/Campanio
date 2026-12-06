from datetime import datetime, timedelta
from pymongo import ASCENDING, DESCENDING
from .db import naive_utc, utcnow

RATING_COOLDOWN = timedelta(days=14)


def pagination_params(request) -> tuple[int, int]:
    try:
        limit = int(request.args.get("limit", 50))
    except (TypeError, ValueError):
        limit = 50
    try:
        offset = int(request.args.get("offset", 0))
    except (TypeError, ValueError):
        offset = 0
    return max(1, min(50, limit)), max(0, offset)


def get_blocked_ids(db, user_id: int) -> set[int]:
    rows = db.blocks.find(
        {"$or": [{"blocker_id": user_id}, {"blocked_id": user_id}]},
        {"blocker_id": 1, "blocked_id": 1},
    )
    blocked = set()
    for row in rows:
        b1, b2 = row["blocker_id"], row["blocked_id"]
        blocked.add(b2 if b1 == user_id else b1)
    return blocked


def is_blocked(db, a: int, b: int) -> bool:
    doc = db.blocks.find_one(
        {
            "$or": [
                {"blocker_id": a, "blocked_id": b},
                {"blocker_id": b, "blocked_id": a},
            ]
        },
        {"_id": 1},
    )
    return doc is not None


def get_connection(db, a: int, b: int) -> dict | None:
    ua, ub = (a, b) if a < b else (b, a)
    return db.connections.find_one({"user_a": ua, "user_b": ub})


def is_connected(db, a: int, b: int) -> bool:
    c = get_connection(db, a, b)
    return c is not None and c.get("status") == "ok"


def get_connected_ids(db, user_id: int) -> set[int]:
    rows = db.connections.find(
        {
            "status": "ok",
            "$or": [{"user_a": user_id}, {"user_b": user_id}],
        },
        {"user_a": 1, "user_b": 1},
    )
    return {r["user_b"] if r["user_a"] == user_id else r["user_a"] for r in rows}


def get_user_tags(db, user_or_id: int | dict) -> dict[str, list[str]]:
    if isinstance(user_or_id, dict):
        tags = user_or_id.get("tags") or {}
    else:
        doc = db.users.find_one({"id": user_or_id}, {"tags": 1})
        tags = (doc or {}).get("tags") or {}
    return {
        "interests": list(tags.get("interests") or []),
        "goals": list(tags.get("goals") or []),
        "skills": list(tags.get("skills") or []),
        "looking_for": list(tags.get("looking_for") or []),
    }


def get_user_profile_dict(db, user: dict) -> dict:
    tags = get_user_tags(db, user)
    return {
        "id": user["id"],
        "dept": user.get("dept", ""),
        "year": user.get("year", ""),
        "level": user.get("level", ""),
        **tags,
    }


def get_rating_summary(db, ratee_id: int) -> dict:
    rows = db.ratings.find({"ratee_id": ratee_id}).sort("created_at", ASCENDING)
    latest_by_rater: dict[int, int] = {}
    for r in rows:
        latest_by_rater[r["rater_id"]] = r["stars"]
    n = len(latest_by_rater)
    avg = round(sum(latest_by_rater.values()) / n, 2) if n else 0.0
    return {"count": n, "avg": avg}


def next_rate_timestamp(db, rater_id: int, ratee_id: int) -> datetime | None:
    latest = db.ratings.find_one(
        {"rater_id": rater_id, "ratee_id": ratee_id},
        sort=[("created_at", DESCENDING)],
    )
    if not latest:
        return None
    created = naive_utc(latest["created_at"])
    now = utcnow()
    unlock_at = created + RATING_COOLDOWN
    return unlock_at if unlock_at > now else None
