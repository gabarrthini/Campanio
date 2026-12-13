from .db import next_id, utcnow


def default_privacy() -> dict:
    return {
        "profile_vis": "all",
        "bio_vis": "all",
        "goals_vis": "all",
        "skills_vis": "all",
    }


def default_tags() -> dict:
    return {
        "interests": [],
        "goals": [],
        "skills": [],
        "looking_for": [],
    }


def ensure_admin_user(db, username: str, pw_hash: str) -> None:
    """Ensure the designated admin account exists with role='admin'."""
    uname = (username or "").strip().lower()
    if not uname:
        return
    existing = db.users.find_one({"username": uname}, {"_id": 1, "role": 1})
    if existing:
        if existing.get("role") != "admin":
            db.users.update_one({"username": uname}, {"$set": {"role": "admin"}})
        return
    user = build_user_doc(
        db,
        username=uname,
        name="College Admin",
        dept="Administration",
        role="admin",
        bio="Official college administrator",
        pw_hash=pw_hash,
    )
    db.users.insert_one(user)


def build_user_doc(
    db,
    *,
    username: str,
    name: str,
    pw_hash: str,
    dept: str = "",
    year: str = "",
    level: str = "",
    role: str = "user",
    bio: str = "",
    tags: dict | None = None,
) -> dict:
    merged_tags = default_tags()
    if tags:
        for k in merged_tags:
            if k in tags and tags[k] is not None:
                merged_tags[k] = list(tags[k])
    return {
        "id": next_id(db, "users"),
        "username": username,
        "name": name,
        "dept": dept,
        "year": year,
        "level": level,
        "role": role,
        "bio": bio,
        "pw_hash": pw_hash,
        "banned": False,
        "hidden": False,
        "hide_online": False,
        "alias_mode": False,
        "who_can_message": "conn",
        "allow_requests": True,
        "failed_attempts": 0,
        "locked_until": None,
        "created_at": utcnow(),
        "privacy": default_privacy(),
        "tags": merged_tags,
    }


def delete_group_cascade(db, group_id: int) -> None:
    db.posts.delete_many({"kind": "group", "parent_id": group_id})
    db.group_members.delete_many({"group_id": group_id})
    db.groups.delete_one({"id": group_id})


def delete_user_cascade(db, user_id: int) -> None:
    """Remove a user and clean up owned or referencing documents across collections."""
    db.connections.delete_many({"$or": [{"user_a": user_id}, {"user_b": user_id}]})
    db.blocks.delete_many({"$or": [{"blocker_id": user_id}, {"blocked_id": user_id}]})
    db.messages.delete_many({"$or": [{"sender_id": user_id}, {"recipient_id": user_id}]})
    db.ratings.delete_many({"$or": [{"rater_id": user_id}, {"ratee_id": user_id}]})
    db.group_members.delete_many({"user_id": user_id})
    db.group_requests.delete_many({"requester_id": user_id})
    db.group_requests.update_many({"decided_by": user_id}, {"$set": {"decided_by": None}})
    db.groups.update_many({"created_by": user_id}, {"$set": {"created_by": None}})
    db.posts.delete_many({"author_id": user_id})

    circle_ids = [c["id"] for c in db.goal_circles.find({"creator_id": user_id}, {"id": 1})]
    if circle_ids:
        db.circle_members.delete_many({"circle_id": {"$in": circle_ids}})
        db.posts.delete_many({"kind": "circle", "parent_id": {"$in": circle_ids}})
        db.goal_circles.delete_many({"id": {"$in": circle_ids}})
    db.circle_members.delete_many({"user_id": user_id})

    db.highlights.delete_many({"author_id": user_id})

    plan_ids = [p["id"] for p in db.subscription_plans.find({"author_id": user_id}, {"id": 1})]
    if plan_ids:
        db.subscriptions.delete_many({"plan_id": {"$in": plan_ids}})
        db.subscription_plans.delete_many({"id": {"$in": plan_ids}})
    db.subscriptions.delete_many({"user_id": user_id})

    db.shared_content.delete_many({"author_id": user_id})
    db.reports.delete_many({"$or": [{"reporter_id": user_id}, {"target_user_id": user_id}]})
    db.notifications.delete_many({"user_id": user_id})
    db.warnings.delete_many({"user_id": user_id})
    db.warnings.update_many({"admin_id": user_id}, {"$set": {"admin_id": None}})
    db.audit_log.update_many({"actor_id": user_id}, {"$set": {"actor_id": None}})
    db.users.delete_one({"id": user_id})
