import pytest

from app import create_app
from app.db import next_id
from app.security import is_admin_role
from manage import create_admin_user


@pytest.fixture()
def app():
    return create_app(
        {
            "TESTING": True,
            "MONGO_URI": "mongomock://localhost/campanio_admin_rbac",
            "MONGO_DB_NAME": "campanio_admin_rbac",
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


def test_single_admin_role_full_rbac(app):
    db = app.extensions["mongo_db"]
    admin = create_admin_user(db, "college_admin", "College Admin", "StrongPass1!")
    assert admin["role"] == "admin"
    assert is_admin_role("admin") is True
    assert is_admin_role("user") is False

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
    stud_id = _register_student(c_stud, "stud_one")
    _, h_stud = _login(c_stud, "stud_one", "StrongPass1!")

    # Regular student is blocked from all admin actions and official group posting
    assert c_stud.get("/api/admin/summary").status_code == 403
    assert c_stud.post(f"/api/groups/{official_gid}/posts", headers=h_stud, json={"body": "Nope"}).status_code == 403
    assert c_stud.post("/api/groups", headers=h_stud, json={"name": "Nope", "description": "Nope"}).status_code == 403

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

    # Admin can perform all admin activities after login
    c_admin = app.test_client()
    user, h_admin = _login(c_admin, "college_admin", "StrongPass1!")
    assert user["role"] == "admin"

    assert c_admin.get("/api/admin/summary").status_code == 200
    assert c_admin.get("/api/admin/queue").status_code == 200
    assert c_admin.get("/api/admin/users").status_code == 200
    assert c_admin.get("/api/admin/audit-log").status_code == 200
    assert c_admin.post(f"/api/admin/plans/{plan_id}", headers=h_admin, json={"action": "approve"}).status_code == 200
    assert c_admin.post(f"/api/admin/content/{content_id}", headers=h_admin, json={"action": "approve"}).status_code == 200
    assert c_admin.post(f"/api/admin/group-requests/{greq_id}", headers=h_admin, json={"action": "approve"}).status_code == 200
    assert c_admin.post(f"/api/admin/reports/{rep_id}", headers=h_admin, json={"action": "dismiss"}).status_code == 200
    assert c_admin.post(f"/api/groups/{official_gid}/posts", headers=h_admin, json={"body": "Official update"}).status_code == 201
    assert c_admin.post(f"/api/admin/users/{stud_id}/warn", headers=h_admin, json={"reason": "Be polite"}).status_code == 200
    assert c_admin.delete(f"/api/admin/groups/{custom_gid}", headers=h_admin).status_code == 200
    assert c_admin.delete(f"/api/admin/users/{stud_id}", headers=h_admin).status_code == 200
