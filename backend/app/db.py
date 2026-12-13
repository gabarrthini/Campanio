from datetime import datetime, timezone
from urllib.parse import urlparse
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.errors import ConfigurationError


def utcnow() -> datetime:
    """Return naive UTC datetime for consistent storage and comparison in MongoDB."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def naive_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def create_mongo_client(mongo_uri: str):
    if mongo_uri.startswith("mongomock://"):
        import mongomock

        return mongomock.MongoClient()
    return MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)


def get_mongo_db(client, mongo_uri: str, db_name: str = ""):
    if db_name:
        return client[db_name]
    try:
        return client.get_default_database()
    except ConfigurationError:
        parsed = urlparse(mongo_uri)
        path_name = (parsed.path or "").lstrip("/").split("/")[0]
        return client[path_name or "campanio"]


def next_id(db, name: str) -> int:
    """Atomically increment and return an integer sequence ID for a collection."""
    doc = db.counters.find_one_and_update(
        {"_id": name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def _ensure_id_index(db, coll_name: str) -> None:
    """Backfill any missing/null integer id fields before creating a unique id index."""
    coll = db[coll_name]
    missing = list(coll.find({"$or": [{"id": None}, {"id": {"$exists": False}}]}, {"_id": 1}))
    if missing:
        top = coll.find_one({"id": {"$type": "number"}}, {"id": 1}, sort=[("id", DESCENDING)])
        max_id = int(top["id"]) if top else 0
        counter = db.counters.find_one({"_id": coll_name})
        if not counter or int(counter.get("seq", 0)) < max_id:
            db.counters.update_one({"_id": coll_name}, {"$set": {"seq": max_id}}, upsert=True)
        for doc in missing:
            coll.update_one({"_id": doc["_id"]}, {"$set": {"id": next_id(db, coll_name)}})
    coll.create_index([("id", ASCENDING)], unique=True)


def ensure_indexes(db) -> None:
    _ensure_id_index(db, "users")
    db.users.create_index([("username", ASCENDING)], unique=True)
    db.users.create_index([("dept", ASCENDING)])
    db.users.create_index([("year", ASCENDING)])
    db.users.create_index([("role", ASCENDING)])

    _ensure_id_index(db, "connections")
    db.connections.create_index([("user_a", ASCENDING), ("user_b", ASCENDING)], unique=True)
    db.connections.create_index([("status", ASCENDING)])

    db.blocks.create_index([("blocker_id", ASCENDING), ("blocked_id", ASCENDING)], unique=True)
    db.blocks.create_index([("blocked_id", ASCENDING)])

    _ensure_id_index(db, "messages")
    db.messages.create_index([("sender_id", ASCENDING), ("recipient_id", ASCENDING), ("created_at", ASCENDING)])
    db.messages.create_index([("recipient_id", ASCENDING), ("read", ASCENDING)])

    _ensure_id_index(db, "ratings")
    db.ratings.create_index([("rater_id", ASCENDING), ("ratee_id", ASCENDING), ("created_at", DESCENDING)])
    db.ratings.create_index([("ratee_id", ASCENDING), ("created_at", ASCENDING)])

    _ensure_id_index(db, "groups")
    db.groups.create_index([("name", ASCENDING)], unique=True)

    db.group_members.create_index([("group_id", ASCENDING), ("user_id", ASCENDING)], unique=True)
    db.group_members.create_index([("user_id", ASCENDING)])

    _ensure_id_index(db, "group_requests")
    db.group_requests.create_index([("status", ASCENDING)])

    _ensure_id_index(db, "posts")
    db.posts.create_index([("kind", ASCENDING), ("parent_id", ASCENDING), ("created_at", DESCENDING)])
    db.posts.create_index([("author_id", ASCENDING), ("created_at", DESCENDING)])

    _ensure_id_index(db, "goal_circles")

    db.circle_members.create_index([("circle_id", ASCENDING), ("user_id", ASCENDING)], unique=True)
    db.circle_members.create_index([("user_id", ASCENDING)])

    _ensure_id_index(db, "highlights")
    db.highlights.create_index([("author_id", ASCENDING), ("created_at", DESCENDING)])
    db.highlights.create_index([("created_at", DESCENDING)])

    _ensure_id_index(db, "subscription_plans")
    db.subscription_plans.create_index([("status", ASCENDING), ("id", DESCENDING)])
    db.subscription_plans.create_index([("author_id", ASCENDING)])

    _ensure_id_index(db, "subscriptions")
    db.subscriptions.create_index([("user_id", ASCENDING), ("plan_id", ASCENDING)], unique=True)

    _ensure_id_index(db, "shared_content")
    db.shared_content.create_index([("status", ASCENDING), ("id", DESCENDING)])
    db.shared_content.create_index([("author_id", ASCENDING)])

    _ensure_id_index(db, "reports")
    db.reports.create_index([("status", ASCENDING)])

    _ensure_id_index(db, "notifications")
    db.notifications.create_index([("user_id", ASCENDING), ("read", ASCENDING), ("created_at", DESCENDING)])

    _ensure_id_index(db, "warnings")
    db.warnings.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])

    _ensure_id_index(db, "audit_log")
    db.audit_log.create_index([("at", DESCENDING), ("id", DESCENDING)])

    db.login_attempts.create_index([("key", ASCENDING)], unique=True)
    db.login_attempts.create_index([("expires_at", ASCENDING)])


DEFAULT_GROUPS = [
    ("🏛 College Official", "Announcements from college authorities. Only admins can post.", True),
    ("💻 Coding Club", "Web, apps, DSA and hackathons.", False),
    ("📚 UPSC / TNPSC Prep", "Daily discussion and resources.", False),
    ("🚀 Space & Astronomy", "Stargazing and ISRO talk.", False),
    ("⚽ Sports Circle", "Teams, practice and tournaments.", False),
    ("🎵 Music & Dance", "Jam sessions, dance crews and fest practice.", False),
    ("🎨 Art & Design", "Sketching, digital art and exhibitions.", False),
    ("🎓 Higher Studies", "GATE, GRE, CAT and abroad applications.", False),
    ("🏆 Hackathon Teams", "Find teammates for hackathons.", False),
    ("💼 Placement Prep", "Aptitude, interviews and resumes.", False),
]


def seed_default_groups(db) -> None:
    if db.groups.count_documents({}) == 0:
        for name, desc, official in DEFAULT_GROUPS:
            db.groups.insert_one(
                {
                    "id": next_id(db, "groups"),
                    "name": name,
                    "description": desc,
                    "official": official,
                    "created_by": None,
                }
            )

