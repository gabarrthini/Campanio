import pytest

from app import create_app
from app.db import next_id
from app.models import build_user_doc
from app.security import hash_password
from manage import create_admin_user, migrate_admin_roles, set_admin_role


@pytest.fixture()
def app():
    return create_app(
        {
            "TESTING": True,
            "MONGO_URI": "mongomock://localhost/campanio_rbac_tiers",
            "MONGO_DB_NAME": "campanio_rbac_tiers",
            "SECRET_KEY": "test-secret-key",
        }
    )


def _csrf_headers(client):
    token = client.get("/api/csrf").get_json()["csrf_token"]
    return {"X-Campanio": "1", "X-CSRF-Token": token}


def _login(client, username, password):
    headers = _csrf_headers(client)
    res = client.post("/api/login", headers=headers, json={"username": username, "password": password})
    assert res.status_code == 200, res.get_json()
    data = res.get_json()
    return data["user"], {"X-Campanio": "1", "X-CSRF-Token": data["csrf_token"]}


def _register_student(client, username):
    headers = _csrf_headers(client)
    res = client.post(
        "/api/register",
        headers=headers,
        json={
            "username": username,
            "name": f"Student {username}",
            "dept": "CSE",
            "year": "2",
            "level": "Intermediate",
            "password": "StrongPass1!",
            "skills": ["Python", "SQL"],
            "interests": ["AI", "Coding"],
        },
    )
    assert res.status_code == 201, res.get_json()
    return res.get_json()["id"]


def test_migrate_admin_roles_idempotent(app):
    db = app.extensions["mongo_db"]
    legacy = build_user_doc(
        db,
        username="legacy_adm",
        name="Legacy Admin",
        role="admin",
        pw_hash=hash_password("StrongPass1!"),
    )
    db.users.insert_one(legacy)

    assert migrate_admin_roles(db) == 1
    assert db.users.find_one({"id": legacy["id"]})["role"] == "admin_owner"
    # Second run is a no-op
    assert migrate_admin_roles(db) == 0


def test_create_admin_and_set_admin_role_last_owner_protection(app):
    db = app.extensions["mongo_db"]
    owner = create_admin_user(db, "owner_one", "Owner One", "StrongPass1!", tier="owner")
    mod = create_admin_user(db, "mod_one", "Mod One", "StrongPass1!", tier="moderator")
    pub = create_admin_user(db, "pub_one", "Pub One", "StrongPass1!", tier="publisher")

    assert owner["role"] == "admin_owner"
    assert mod["role"] == "admin_moderator"
    assert pub["role"] == "admin_publisher"

    # Cannot demote the last remaining admin_owner
    with pytest.raises(ValueError, match="last remaining admin_owner"):
        set_admin_role(db, "owner_one", "moderator")

    # Promote mod_one to owner, then demoting owner_one succeeds
    set_admin_role(db, "mod_one", "owner")
    res = set_admin_role(db, "owner_one", "publisher")
    assert res["role"] == "admin_publisher"

    # Non-admin user cannot have admin role set
    c_stud = app.test_client()
    _register_student(c_stud, "stud_plain")
    with pytest.raises(ValueError, match="not an admin"):
        set_admin_role(db, "stud_plain", "moderator")


def test_admin_tier_permissions_and_live_role_change(app):
    db = app.extensions["mongo_db"]
    create_admin_user(db, "adm_owner", "Owner", "StrongPass1!", tier="owner")
    create_admin_user(db, "adm_mod", "Moderator", "StrongPass1!", tier="moderator")
    create_admin_user(db, "adm_pub", "Publisher", "StrongPass1!", tier="publisher")

    official_gid = next_id(db, "groups")
    db.groups.insert_one(
        {
            "id": official_gid,
            "name": "🏛 College Official",
            "description": "Announcements",
            "official": True,
            "created_by": None,
        }
    )
    custom_gid = next_id(db, "groups")
    db.groups.insert_one(
        {
            "id": custom_gid,
            "name": "👥 Coding Club",
            "description": "Code",
            "official": False,
            "created_by": None,
        }
    )

    c_stud = app.test_client()
    stud_id = _register_student(c_stud, "stud_target")
    _, h_stud = _login(c_stud, "stud_target", "StrongPass1!")

    plan_id = c_stud.post(
        "/api/plans",
        headers=h_stud,
        json={"title": "DSA Mentor", "description": "Weekly DSA sessions", "price": 100},
    ).get_json()["id"]
    content_id = c_stud.post(
        "/api/content",
        headers=h_stud,
        json={"type": "paper", "title": "ML Notes", "description": "Clean ML summary notes"},
    ).get_json()["id"]
    greq_id = c_stud.post(
        "/api/group-requests",
        headers=h_stud,
        json={"name": "AI Club", "description": "AI discussions", "why": "Study AI together"},
    ).get_json()["id"]
    rep_id = c_stud.post(
        "/api/reports",
        headers=h_stud,
        json={"target_type": "user", "target_id": stud_id, "reason": "Test report"},
    ).get_json()["id"]

    c_owner = app.test_client()
    _, h_owner = _login(c_owner, "adm_owner", "StrongPass1!")
    c_mod = app.test_client()
    _, h_mod = _login(c_mod, "adm_mod", "StrongPass1!")
    c_pub = app.test_client()
    _, h_pub = _login(c_pub, "adm_pub", "StrongPass1!")

    # Moderator cannot approve plans or content, cannot delete user/group, cannot post to official group
    assert c_mod.post(f"/api/admin/plans/{plan_id}", headers=h_mod, json={"action": "approve"}).status_code == 403
    assert c_mod.post(f"/api/admin/content/{content_id}", headers=h_mod, json={"action": "approve"}).status_code == 403
    assert c_mod.delete(f"/api/admin/users/{stud_id}", headers=h_mod).status_code == 403
    assert c_mod.delete(f"/api/admin/groups/{custom_gid}", headers=h_mod).status_code == 403
    assert c_mod.post(f"/api/groups/{official_gid}/posts", headers=h_mod, json={"body": "Official post"}).status_code == 403

    # Moderator CAN approve group requests and handle reports/warn/ban
    assert c_mod.post(f"/api/admin/group-requests/{greq_id}", headers=h_mod, json={"action": "approve"}).status_code == 200
    assert c_mod.post(f"/api/admin/reports/{rep_id}", headers=h_mod, json={"action": "dismiss"}).status_code == 200
    assert c_mod.post(f"/api/admin/users/{stud_id}/warn", headers=h_mod, json={"reason": "Be polite"}).status_code == 200

    # Publisher cannot handle reports, warn, ban, delete user/group, create group, or approve group requests
    assert c_pub.post(f"/api/admin/reports/{rep_id}", headers=h_pub, json={"action": "dismiss"}).status_code == 403
    assert c_pub.post(f"/api/admin/users/{stud_id}/warn", headers=h_pub, json={"reason": "Be polite"}).status_code == 403
    assert c_pub.post(f"/api/admin/users/{stud_id}/ban", headers=h_pub).status_code == 403
    assert c_pub.delete(f"/api/admin/users/{stud_id}", headers=h_pub).status_code == 403
    assert c_pub.delete(f"/api/admin/groups/{custom_gid}", headers=h_pub).status_code == 403
    assert c_pub.post("/api/groups", headers=h_pub, json={"name": "Pub Group", "description": "Desc"}).status_code == 403
    assert c_pub.post(f"/api/admin/group-requests/{greq_id}", headers=h_pub, json={"action": "approve"}).status_code == 403

    # Publisher CAN post to official group and approve plans/content
    assert c_pub.post(f"/api/groups/{official_gid}/posts", headers=h_pub, json={"body": "College update"}).status_code == 201
    assert c_pub.post(f"/api/admin/plans/{plan_id}", headers=h_pub, json={"action": "approve"}).status_code == 200
    assert c_pub.post(f"/api/admin/content/{content_id}", headers=h_pub, json={"action": "approve"}).status_code == 200

    # Role change via set_admin_role takes effect on the very next request
    set_admin_role(db, "adm_pub", "moderator")
    assert c_pub.post(f"/api/admin/users/{stud_id}/warn", headers=h_pub, json={"reason": "Now mod"}).status_code == 200
    assert c_pub.post(f"/api/groups/{official_gid}/posts", headers=h_pub, json={"body": "Should fail"}).status_code == 403

    # Only Owner can delete group or user
    assert c_owner.delete(f"/api/admin/groups/{custom_gid}", headers=h_owner).status_code == 200
    assert c_owner.delete(f"/api/admin/users/{stud_id}", headers=h_owner).status_code == 200
