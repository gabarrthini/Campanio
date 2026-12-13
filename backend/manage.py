import argparse
import getpass
import re

from app import create_app
from app.config import Config
from app.db import create_mongo_client, ensure_indexes, get_mongo_db, next_id, seed_default_groups
from app.models import build_user_doc
from app.security import hash_password, validate_password

USERNAME_RE = re.compile(r"^[a-z0-9_]{4,20}$")


def _db():
    client = create_mongo_client(Config.MONGO_URI)
    return get_mongo_db(client, Config.MONGO_URI, Config.MONGO_DB_NAME)


def cmd_init_db() -> None:
    db = _db()
    ensure_indexes(db)
    seed_default_groups(db)
    print("MongoDB initialized, indexes ensured, and default groups seeded.")


def create_admin_user(db, username: str, name: str, password: str) -> dict:
    uname = (username or "").strip().lower()
    if not USERNAME_RE.match(uname):
        raise ValueError("Username must be 4-20 chars [a-z0-9_].")
    err = validate_password(password, uname, name)
    if err:
        raise ValueError(err)
    ensure_indexes(db)
    if db.users.find_one({"username": uname}, {"_id": 1}):
        raise ValueError("Username already exists.")
    user = build_user_doc(
        db,
        username=uname,
        name=name or "College Admin",
        dept="Administration",
        year="",
        level="",
        role="admin",
        bio="Official college account",
        pw_hash=hash_password(password),
    )
    db.users.insert_one(user)
    return user


def cmd_create_admin() -> None:
    username = input("Admin username (4-20 chars [a-z0-9_]): ").strip().lower()
    if not USERNAME_RE.match(username):
        raise SystemExit("Username must be 4-20 chars [a-z0-9_].")
    name = input("Admin display name: ").strip()
    pw = getpass.getpass("Admin password: ")
    pw2 = getpass.getpass("Confirm password: ")
    if pw != pw2:
        raise SystemExit("Passwords do not match.")

    db = _db()
    try:
        user = create_admin_user(db, username, name, pw)
    except ValueError as exc:
        raise SystemExit(str(exc))
    print(f"Admin '{user['username']}' created (id={user['id']}).")


def cmd_seed_demo() -> None:
    pw = getpass.getpass("Enter password to assign to demo students: ")
    err = validate_password(pw)
    if err:
        raise SystemExit(err)

    demo_students = [
        ("priya", "Priya Sharma", "IT", "1", "Beginner", ["AI", "Coding", "Hackathons"], ["Placement", "AI/ML"], ["Python"]),
        ("arun", "Arun Kumar", "CSE", "1", "Beginner", ["AI", "Coding", "Cricket"], ["Placement"], ["Python", "Java"]),
        ("meera", "Meera Nair", "ECE", "2", "Intermediate", ["Robotics", "Drawing"], ["Higher studies"], ["Arduino"]),
        ("karthik", "Karthik Raj", "CIVIL", "3", "Intermediate", ["UPSC", "Reading"], ["UPSC"], ["Current affairs"]),
        ("divya", "Divya Menon", "IT", "2", "Advanced", ["Web Dev", "Music", "Coding"], ["Startup", "Placement"], ["React", "Python"]),
    ]

    db = _db()
    ensure_indexes(db)
    pw_hash = hash_password(pw)
    created = 0
    first_id = None
    for uname, name, dept, year, level, interests, goals, skills in demo_students:
        if db.users.find_one({"username": uname}, {"_id": 1}):
            continue
        user = build_user_doc(
            db,
            username=uname,
            name=name,
            dept=dept,
            year=year,
            level=level,
            role="user",
            bio="Student at Campanio",
            pw_hash=pw_hash,
            tags={
                "interests": interests,
                "goals": goals,
                "skills": skills,
                "looking_for": ["Study partner"],
            },
        )
        db.users.insert_one(user)
        if first_id is None:
            first_id = user["id"]
        created += 1

    if first_id and db.goal_circles.count_documents({}) == 0:
        db.goal_circles.insert_one(
            {
                "id": next_id(db, "goal_circles"),
                "title": "Learn Python in 30 days",
                "target_date": "2026-12-31",
                "creator_id": first_id,
            }
        )

    print(f"Seeded {created} demo student(s).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Campanio management CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db", help="Ensure MongoDB indexes and seed default groups")
    sub.add_parser("create-admin", help="Create an admin user interactively")
    sub.add_parser("seed-demo", help="Seed demo student profiles")
    sub.add_parser("run", help="Run development server")

    args = parser.parse_args()
    if args.cmd == "init-db":
        cmd_init_db()
    elif args.cmd == "create-admin":
        cmd_create_admin()
    elif args.cmd == "seed-demo":
        cmd_seed_demo()
    elif args.cmd == "run":
        app = create_app()
        app.run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
