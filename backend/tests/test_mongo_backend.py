import pytest

from app import create_app
from app.db import next_id
from app.models import build_user_doc
from app.security import hash_password


@pytest.fixture()
def app():
    application = create_app(
        {
            "TESTING": True,
            "MONGO_URI": "mongomock://localhost/campanio_test",
            "MONGO_DB_NAME": "campanio_test",
            "SECRET_KEY": "test-secret-key",
        }
    )
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


def _csrf_headers(client):
    res = client.get("/api/csrf")
    token = res.get_json()["csrf_token"]
    return {"X-Campanio": "1", "X-CSRF-Token": token}


def _register_and_login(client, username, name="Test User", dept="CSE", year="2", level="Intermediate", pw="StrongPass1!"):
    headers = _csrf_headers(client)
    reg = client.post(
        "/api/register",
        headers=headers,
        json={
            "username": username,
            "name": name,
            "dept": dept,
            "year": year,
            "level": level,
            "password": pw,
            "skills": ["Python", "SQL"],
            "interests": ["AI", "Coding"],
        },
    )
    assert reg.status_code == 201, reg.get_json()
    login = client.post(
        "/api/login",
        headers=headers,
        json={"username": username, "password": pw},
    )
    assert login.status_code == 200, login.get_json()
    data = login.get_json()
    return data["user"], {"X-Campanio": "1", "X-CSRF-Token": data["csrf_token"]}


def test_health_and_auth_lifecycle(client):
    res = client.get("/")
    assert res.status_code == 200
    assert res.get_json()["status"] == "ok"

    user, headers = _register_and_login(client, "alice_01", name="Alice Smith")
    assert isinstance(user["id"], int)
    assert user["skills"] == ["Python", "SQL"]

    patch_res = client.patch(
        "/api/me",
        headers=headers,
        json={"bio": "Building with MongoDB", "goals": ["Placement"], "profile_vis": "conn"},
    )
    assert patch_res.status_code == 200
    patched = patch_res.get_json()
    assert patched["bio"] == "Building with MongoDB"
    assert patched["goals"] == ["Placement"]
    assert patched["profile_vis"] == "conn"

    pw_res = client.post(
        "/api/me/password",
        headers=headers,
        json={"current_password": "StrongPass1!", "new_password": "NewStrongPass2!"},
    )
    assert pw_res.status_code == 200

    del_res = client.delete("/api/me", headers=headers, json={"password": "NewStrongPass2!"})
    assert del_res.status_code == 200
    assert client.get("/api/me").status_code == 401


def test_connections_messages_ratings_and_blocks(app):
    c1 = app.test_client()
    c2 = app.test_client()

    u1, h1 = _register_and_login(c1, "student_a", name="Student Alpha")
    u2, h2 = _register_and_login(c2, "student_b", name="Student Beta")

    # People search and privacy
    people = c1.get("/api/people?q=Beta").get_json()
    assert people["total"] == 1
    assert people["items"][0]["id"] == u2["id"]

    # Send and accept connection
    assert c1.post(f"/api/connect/{u2['id']}", headers=h1).status_code == 201
    reqs = c2.get("/api/requests").get_json()
    assert reqs["total"] == 1
    assert c2.post(f"/api/connect/{u1['id']}/accept", headers=h2).status_code == 200

    # PII confirmation flow & messaging
    pii_res = c1.post(f"/api/messages/{u2['id']}", headers=h1, json={"body": "Email me at a@b.com"})
    assert pii_res.status_code == 409
    assert pii_res.get_json()["needs_confirm"] is True

    msg_res = c1.post(f"/api/messages/{u2['id']}", headers=h1, json={"body": "Hello there!", "confirm": True})
    assert msg_res.status_code == 201

    inbox = c2.get(f"/api/messages/{u1['id']}").get_json()
    assert len(inbox["items"]) == 1
    assert inbox["items"][0]["body"] == "Hello there!"

    # Rating & cooldown
    assert c1.post(f"/api/ratings/{u2['id']}", headers=h1, json={"stars": 5}).status_code == 201
    assert c1.post(f"/api/ratings/{u2['id']}", headers=h1, json={"stars": 4}).status_code == 429

    # Block removes connection and prevents messaging
    assert c1.post(f"/api/block/{u2['id']}", headers=h1).status_code == 200
    assert c2.get(f"/api/messages/{u1['id']}").status_code == 403


def test_groups_circles_plans_reports_and_admin(app):
    db = app.extensions["mongo_db"]
    admin_doc = build_user_doc(
        db,
        username="admin_01",
        name="College Admin",
        role="admin",
        pw_hash=hash_password("AdminPass1!"),
    )
    db.users.insert_one(admin_doc)
    db.groups.insert_one(
        {
            "id": next_id(db, "groups"),
            "name": "🏛 College Official",
            "description": "Announcements",
            "official": True,
            "created_by": None,
        }
    )

    c_admin = app.test_client()
    admin_headers = _csrf_headers(c_admin)
    assert (
        c_admin.post(
            "/api/login",
            headers=admin_headers,
            json={"username": "admin_01", "password": "AdminPass1!"},
        ).status_code
        == 200
    )
    admin_headers = {"X-Campanio": "1", "X-CSRF-Token": c_admin.get("/api/csrf").get_json()["csrf_token"]}

    c_u1 = app.test_client()
    c_u2 = app.test_client()
    u1, h1 = _register_and_login(c_u1, "stud_one", name="Stud One")
    u2, h2 = _register_and_login(c_u2, "stud_two", name="Stud Two")

    # Group request -> admin approve -> join/post
    greq = c_u1.post(
        "/api/group-requests",
        headers=h1,
        json={"name": "Robotics", "description": "Bots and hardware", "why": "Build robots together"},
    )
    assert greq.status_code == 201
    greq_id = greq.get_json()["id"]
    assert c_admin.post(f"/api/admin/group-requests/{greq_id}", headers=admin_headers, json={"action": "approve"}).status_code == 200

    groups = c_u2.get("/api/groups").get_json()["items"]
    robotics = next(g for g in groups if "Robotics" in g["name"])
    assert c_u2.post(f"/api/groups/{robotics['id']}/join", headers=h2).status_code == 200
    post_res = c_u2.post(f"/api/groups/{robotics['id']}/posts", headers=h2, json={"body": "First bot post"})
    assert post_res.status_code == 201

    # Circle + highlight + feed
    circle = c_u1.post("/api/circles", headers=h1, json={"title": "Learn MongoDB", "target_date": "2026-12-31"})
    assert circle.status_code == 201
    cid = circle.get_json()["id"]
    assert c_u2.post(f"/api/circles/{cid}/join", headers=h2).status_code == 200
    assert c_u2.patch(f"/api/circles/{cid}/progress", headers=h2, json={"progress": 60}).status_code == 200
    assert c_u1.post("/api/highlights", headers=h1, json={"body": "Solved 5 problems", "audience": "all"}).status_code == 201
    feed = c_u2.get("/api/feed").get_json()
    assert len(feed["highlights"]) == 1

    # Plan + report + admin warn auto-ban
    plan = c_u1.post("/api/plans", headers=h1, json={"title": "DSA Mentor", "description": "Weekly 1-on-1 DSA mentoring", "price": 100})
    assert plan.status_code == 201
    pid = plan.get_json()["id"]
    assert c_admin.post(f"/api/admin/plans/{pid}", headers=admin_headers, json={"action": "approve"}).status_code == 200
    assert c_u2.post(f"/api/plans/{pid}/subscribe", headers=h2).status_code == 201

    rep = c_u2.post(
        "/api/reports",
        headers=h2,
        json={"target_type": "post", "target_id": post_res.get_json()["id"], "reason": "Spam post"},
    )
    assert rep.status_code == 201
    assert (
        c_admin.post(
            f"/api/admin/reports/{rep.get_json()['id']}",
            headers=admin_headers,
            json={"action": "remove_content"},
        ).status_code
        == 200
    )

    for _ in range(3):
        w = c_admin.post(f"/api/admin/users/{u1['id']}/warn", headers=admin_headers, json={"reason": "Policy violation"})
        assert w.status_code == 200
    assert w.get_json()["banned"] is True

    summary = c_admin.get("/api/admin/summary").get_json()
    assert summary["students"] == 2
    assert summary["plans_ok"] == 1


def test_cors_origin_trailing_slash_and_wsgi_import():
    app = create_app(
        {
            "TESTING": True,
            "MONGO_URI": "mongomock://localhost/campanio_cors_test",
            "MONGO_DB_NAME": "campanio_cors_test",
            "SECRET_KEY": "test-secret",
            "APP_ORIGIN": "https://campanio.vercel.app/",
        }
    )
    client = app.test_client()
    res = client.get("/api/csrf", headers={"Origin": "https://campanio.vercel.app"})
    assert res.status_code == 200
    assert res.headers.get("Access-Control-Allow-Origin") == "https://campanio.vercel.app"
    assert res.headers.get("Access-Control-Allow-Credentials") == "true"

    blocked = client.get("/api/csrf", headers={"Origin": "https://evil.example"})
    assert blocked.status_code == 403

