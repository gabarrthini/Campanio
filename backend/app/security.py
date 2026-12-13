import re
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from .db import next_id, utcnow

_ph = PasswordHasher()

BAD_WORDS = [
    "fuck",
    "shit",
    "bitch",
    "bastard",
    "asshole",
    "slut",
    "idiot",
    "stupid",
    "loser",
    "kill yourself",
    "nude",
    "sex",
    "porn",
    "hate you",
]

LINK_OR_PHONE_RE = re.compile(r"https?:|www\.|(?<!@)\b[a-z0-9-]+\.com\b|\d{10}", re.IGNORECASE)
PII_RE = re.compile(
    r"(\+?\d[\d\s-]{8,}\d|[\w.+-]+@[\w-]+\.\w+|\b(otp|password|pin)\b)",
    re.IGNORECASE,
)
HTTPS_RE = re.compile(r"^https://[^\s<>\"']+$")
COMMON_PASSWORDS = ("password", "qwerty", "12345", "admin", "campanio")


def hash_password(password: str) -> str:
    return _ph.hash(password)


def verify_password(pw_hash: str, password: str) -> bool:
    try:
        return _ph.verify(pw_hash, password)
    except (VerifyMismatchError, InvalidHashError, Exception):
        return False


def validate_password(password: str, username: str = "", name: str = "") -> str | None:
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[A-Z]", password):
        return "Password must include an uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password must include a lowercase letter."
    if not re.search(r"\d", password):
        return "Password must include a number."
    if not re.search(r"[^\w\s]", password):
        return "Password must include a symbol."
    lower = password.lower()
    if username and username.lower() in lower:
        return "Password must not contain your username."
    first = (name.split(" ")[0] if name else "").lower()
    if len(first) > 2 and first in lower:
        return "Password must not contain your name."
    if any(c in lower for c in COMMON_PASSWORDS):
        return "Password is too common."
    return None


def unsafe(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"[^a-z ]", "", text.lower())
    if any(w in cleaned for w in BAD_WORDS):
        return "Message contains abusive language."
    if LINK_OR_PHONE_RE.search(text):
        return "Links and phone numbers are not allowed."
    return ""


def has_pii(text: str) -> bool:
    return bool(PII_RE.search(text or ""))


def is_valid_https_link(url: str) -> bool:
    if not url:
        return True
    return bool(HTTPS_RE.match(url))


def display_name(user: dict, viewer_id: int, is_connected: bool, is_admin: bool) -> str:
    name = user["name"]
    if not user.get("alias_mode") or user["id"] == viewer_id or is_connected or is_admin:
        return name
    parts = name.strip().split(" ")
    if len(parts) > 1 and parts[1]:
        return f"{parts[0]} {parts[1][0]}."
    return parts[0]


def sanitize_text(text: str, max_len: int | None = None) -> str:
    s = "".join(ch for ch in (text or "") if ch >= " " or ch in "\n\t").strip()
    if max_len is not None:
        s = s[:max_len]
    return s


def write_audit_log(db, actor_id: int | None, action: str, target: str = "", meta: str = "") -> None:
    db.audit_log.insert_one(
        {
            "id": next_id(db, "audit_log"),
            "actor_id": actor_id,
            "action": action,
            "target": str(target),
            "meta": meta[:500],
            "at": utcnow(),
        }
    )


ADMIN_TIERS = ("owner", "moderator", "publisher")
ADMIN_ROLES = {f"admin_{t}" for t in ADMIN_TIERS}

PERMISSIONS = {
    "admin_owner": {"*"},
    "admin_moderator": {
        "view_queue",
        "handle_reports",
        "decide_group_requests",
        "warn_user",
        "ban_user",
        "restore_user",
        "view_user_warnings",
        "view_user_ratings",
    },
    "admin_publisher": {
        "view_queue",
        "decide_plans",
        "decide_content",
        "manage_official_group",
    },
}


def is_admin_role(role: str | None) -> bool:
    return bool(role and role.startswith("admin_"))


def has_permission(role: str | None, perm: str) -> bool:
    if not is_admin_role(role):
        return False
    allowed = PERMISSIONS.get(role or "", set())
    return "*" in allowed or perm in allowed
