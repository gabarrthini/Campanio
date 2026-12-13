import math
import secrets
from datetime import timedelta
from flask import Blueprint, current_app, g, jsonify, request, session
from pydantic import ValidationError

from ..db import naive_utc, utcnow
from ..models import build_user_doc, delete_user_cascade
from ..schemas import (
    ChangePasswordSchema,
    DeleteAccountSchema,
    LoginSchema,
    RegisterSchema,
    UpdateMeSchema,
)
from ..security import (
    hash_password,
    sanitize_text,
    unsafe,
    validate_password,
    verify_password,
    write_audit_log,
)

bp = Blueprint("auth", __name__, url_prefix="/api")

RATE_WINDOW_SECONDS = 900  # 15 minutes
MAX_REG_PER_IP = 10
MAX_LOGIN_ATTEMPTS_PER_KEY = 20


def _check_and_bump_rate_limit(db, key: str, max_count: int, window_seconds: int = RATE_WINDOW_SECONDS) -> bool:
    now = utcnow()
    db.login_attempts.delete_many({"expires_at": {"$lte": now}})
    row = db.login_attempts.find_one({"key": key})
    if row is None:
        db.login_attempts.insert_one(
            {"key": key, "count": 1, "expires_at": now + timedelta(seconds=window_seconds)}
        )
        return True
    if row["count"] >= max_count:
        return False
    db.login_attempts.update_one({"key": key}, {"$inc": {"count": 1}})
    return True


def _serialize_me(db, user: dict) -> dict:
    priv = user.get("privacy") or {}
    tags = user.get("tags") or {}
    uid = user["id"]
    warn_count = db.warnings.count_documents({"user_id": uid})
    unread = db.notifications.count_documents({"user_id": uid, "read": False})
    return {
        "id": uid,
        "username": user["username"],
        "name": user["name"],
        "dept": user.get("dept", ""),
        "year": user.get("year", ""),
        "level": user.get("level", ""),
        "role": user.get("role", "user"),
        "bio": user.get("bio", ""),
        "hidden": bool(user.get("hidden", False)),
        "hide_online": bool(user.get("hide_online", False)),
        "alias_mode": bool(user.get("alias_mode", False)),
        "who_can_message": user.get("who_can_message", "conn"),
        "allow_requests": bool(user.get("allow_requests", True)),
        "profile_vis": priv.get("profile_vis", "all"),
        "bio_vis": priv.get("bio_vis", "all"),
        "goals_vis": priv.get("goals_vis", "all"),
        "skills_vis": priv.get("skills_vis", "all"),
        "interests": list(tags.get("interests") or []),
        "goals": list(tags.get("goals") or []),
        "skills": list(tags.get("skills") or []),
        "looking_for": list(tags.get("looking_for") or []),
        "warning_count": warn_count,
        "unread_notifications": unread,
    }


@bp.post("/register")
def register():
    db = g.db
    ip = request.remote_addr or "unknown"
    if not _check_and_bump_rate_limit(db, f"reg:{ip}", MAX_REG_PER_IP):
        return jsonify({"error": "Too many registration attempts. Try again later."}), 429

    try:
        data = RegisterSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    name = sanitize_text(" ".join(data.name.split()), 100)
    dept = sanitize_text(data.dept, 60)
    if len(name) < 2 or not dept:
        return jsonify({"error": "Enter your full name and department."}), 400
    if unsafe(f"{name} {dept}"):
        return jsonify({"error": "Name or department contains disallowed content."}), 400

    pw_err = validate_password(data.password, data.username, name)
    if pw_err:
        return jsonify({"error": pw_err}), 400

    skills = list(dict.fromkeys(sanitize_text(s, 40) for s in data.skills if sanitize_text(s, 40)))[:20]
    interests = list(dict.fromkeys(sanitize_text(s, 40) for s in data.interests if sanitize_text(s, 40)))[:20]
    if len(skills) + len(interests) < 3:
        return jsonify({"error": "Pick at least 3 skills or activities."}), 400

    for label in skills + interests:
        err = unsafe(label)
        if err:
            return jsonify({"error": err}), 400

    if db.users.find_one({"username": data.username}, {"_id": 1}):
        return jsonify({"error": "That ID is taken."}), 409

    user = build_user_doc(
        db,
        username=data.username,
        name=name,
        dept=dept,
        year=data.year,
        level=data.level,
        role="user",
        pw_hash=hash_password(data.password),
        tags={"skills": skills, "interests": interests},
    )
    db.users.insert_one(user)
    write_audit_log(db, user["id"], "register", f"user:{user['id']}")
    return jsonify({"ok": True, "id": user["id"], "username": user["username"]}), 201


@bp.post("/login")
def login():
    db = g.db
    ip = request.remote_addr or "unknown"
    try:
        data = LoginSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError:
        return jsonify({"error": "Enter your ID and password."}), 400

    if not _check_and_bump_rate_limit(db, f"login_ip:{ip}", MAX_LOGIN_ATTEMPTS_PER_KEY):
        return jsonify({"error": "Too many login attempts. Try again later."}), 429
    if not _check_and_bump_rate_limit(db, f"login_user:{data.username}", MAX_LOGIN_ATTEMPTS_PER_KEY):
        return jsonify({"error": "Too many login attempts. Try again later."}), 429

    now = utcnow()
    user = db.users.find_one({"username": data.username})
    if user and user.get("locked_until"):
        locked_until = naive_utc(user["locked_until"])
        if locked_until > now:
            mins = max(1, math.ceil((locked_until - now).total_seconds() / 60))
            return jsonify({"error": f"Account locked. Try again in {mins} minute(s)."}), 429

    if not user or not verify_password(user["pw_hash"], data.password):
        if user:
            attempts = int(user.get("failed_attempts", 0)) + 1
            if attempts >= 5:
                db.users.update_one(
                    {"id": user["id"]},
                    {"$set": {"failed_attempts": 0, "locked_until": now + timedelta(minutes=5)}},
                )
                write_audit_log(db, user["id"], "login_locked", f"user:{user['id']}")
                return jsonify({"error": "Too many wrong attempts. Account locked for 5 minutes."}), 429
            db.users.update_one({"id": user["id"]}, {"$set": {"failed_attempts": attempts}})
        return jsonify({"error": "Wrong ID or password."}), 401

    if user.get("banned"):
        return jsonify({"error": "This account has been suspended by the admin."}), 403

    if data.login_as == "admin":
        designated_admin = (current_app.config.get("ADMIN_USERNAME") or "").strip().lower()
        if user.get("role") != "admin" or (designated_admin and user["username"] != designated_admin):
            return jsonify({"error": "Only the designated administrator account can log in here."}), 403
    elif data.login_as == "user" and user.get("role") == "admin":
        return jsonify({"error": "Please use Admin Login for administrator accounts."}), 403

    db.users.update_one(
        {"id": user["id"]},
        {"$set": {"failed_attempts": 0, "locked_until": None}},
    )
    user["failed_attempts"] = 0
    user["locked_until"] = None

    session.clear()
    session["user_id"] = user["id"]
    session["csrf_token"] = secrets.token_urlsafe(32)
    session.permanent = True
    write_audit_log(db, user["id"], "login", f"user:{user['id']}")
    return jsonify({"user": _serialize_me(db, user), "csrf_token": session["csrf_token"]})


@bp.post("/logout")
def logout():
    uid = session.get("user_id")
    if uid:
        write_audit_log(g.db, uid, "logout", f"user:{uid}")
    session.clear()
    return jsonify({"ok": True})


@bp.get("/me")
def get_me():
    return jsonify(_serialize_me(g.db, g.current_user))


@bp.patch("/me")
def patch_me():
    db = g.db
    user = g.current_user
    try:
        data = UpdateMeSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    updates: dict = {}
    if data.bio is not None:
        bio = sanitize_text(data.bio, 200)
        err = unsafe(bio)
        if err:
            return jsonify({"error": err}), 400
        updates["bio"] = bio

    tag_inputs = {
        "interests": data.interests,
        "goals": data.goals,
        "skills": data.skills,
        "looking_for": data.looking_for,
    }
    for kind, items in tag_inputs.items():
        if items is not None:
            cleaned = list(dict.fromkeys(sanitize_text(x, 40) for x in items if sanitize_text(x, 40)))[:20]
            for label in cleaned:
                err = unsafe(label)
                if err:
                    return jsonify({"error": err}), 400
            updates[f"tags.{kind}"] = cleaned

    if data.allow_requests is not None:
        updates["allow_requests"] = data.allow_requests
    if data.who_can_message is not None:
        updates["who_can_message"] = data.who_can_message
    if data.alias_mode is not None:
        updates["alias_mode"] = data.alias_mode
    if data.hidden is not None:
        updates["hidden"] = data.hidden
    if data.hide_online is not None:
        updates["hide_online"] = data.hide_online

    if data.profile_vis is not None:
        updates["privacy.profile_vis"] = data.profile_vis
    if data.bio_vis is not None:
        updates["privacy.bio_vis"] = data.bio_vis
    if data.goals_vis is not None:
        updates["privacy.goals_vis"] = data.goals_vis
    if data.skills_vis is not None:
        updates["privacy.skills_vis"] = data.skills_vis

    if updates:
        db.users.update_one({"id": user["id"]}, {"$set": updates})
        user = db.users.find_one({"id": user["id"]})
        g.current_user = user

    return jsonify(_serialize_me(db, user))


@bp.delete("/me")
def delete_me():
    db = g.db
    user = g.current_user
    try:
        data = DeleteAccountSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError:
        return jsonify({"error": "Password is required."}), 400

    if not verify_password(user["pw_hash"], data.password):
        return jsonify({"error": "Password is wrong."}), 403

    uid = user["id"]
    write_audit_log(db, None, "delete_account", f"user:{uid}")
    delete_user_cascade(db, uid)
    session.clear()
    return jsonify({"ok": True})


@bp.post("/me/password")
def change_password():
    db = g.db
    user = g.current_user
    try:
        data = ChangePasswordSchema.model_validate(request.get_json(silent=True) or {})
    except ValidationError as exc:
        return jsonify({"error": exc.errors()[0]["msg"]}), 400

    if not verify_password(user["pw_hash"], data.current_password):
        return jsonify({"error": "Current password is wrong."}), 403

    pw_err = validate_password(data.new_password, user["username"], user["name"])
    if pw_err:
        return jsonify({"error": pw_err}), 400

    db.users.update_one({"id": user["id"]}, {"$set": {"pw_hash": hash_password(data.new_password)}})
    write_audit_log(db, user["id"], "password_change", f"user:{user['id']}")
    return jsonify({"ok": True})


@bp.post("/me/panic")
def panic():
    db = g.db
    user = g.current_user
    db.users.update_one({"id": user["id"]}, {"$set": {"hidden": True, "hide_online": True}})
    write_audit_log(db, user["id"], "panic", f"user:{user['id']}")
    session.clear()
    return jsonify({"ok": True})
