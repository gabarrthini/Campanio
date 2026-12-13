import secrets
from flask import Flask, g, jsonify, make_response, request, session
from pymongo.errors import DuplicateKeyError
from werkzeug.middleware.proxy_fix import ProxyFix
from .config import Config
from .db import create_mongo_client, ensure_indexes, get_mongo_db, seed_default_groups

STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
PUBLIC_API_PATHS = {"/api/login", "/api/register", "/api/csrf"}


def _allowed_origins(app: Flask) -> set[str]:
    raw = app.config.get("APP_ORIGIN") or ""
    return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    mongo_db = app.config.get("MONGO_DB")
    mongo_client = app.config.get("MONGO_CLIENT")
    if mongo_db is None:
        if mongo_client is None:
            mongo_client = create_mongo_client(app.config["MONGO_URI"])
        mongo_db = get_mongo_db(
            mongo_client,
            app.config["MONGO_URI"],
            app.config.get("MONGO_DB_NAME", ""),
        )

    ensure_indexes(mongo_db)
    if not app.config.get("TESTING"):
        seed_default_groups(mongo_db)
        from .models import ensure_admin_user
        from .security import hash_password

        admin_user = app.config.get("ADMIN_USERNAME")
        admin_pass = app.config.get("ADMIN_PASSWORD")
        if admin_user and admin_pass:
            ensure_admin_user(mongo_db, admin_user, hash_password(admin_pass))

    app.extensions["mongo_client"] = mongo_client
    app.extensions["mongo_db"] = mongo_db

    @app.before_request
    def _before_request():
        g.db = mongo_db
        session.permanent = True

        # Origin check for CORS / CSRF defense in depth
        raw_origin = request.headers.get("Origin")
        origin = raw_origin.rstrip("/") if raw_origin else ""
        allowed = _allowed_origins(app)
        if origin and allowed and origin not in allowed:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Origin not allowed."}), 403

        if request.method == "OPTIONS" and request.path.startswith("/api/"):
            return make_response("", 204)

        if request.path.startswith("/api/"):
            if request.method in STATE_CHANGING_METHODS:
                if request.headers.get("X-Campanio") != "1":
                    return jsonify({"error": "Missing required X-Campanio header."}), 403
                expected_csrf = session.get("csrf_token")
                provided_csrf = request.headers.get("X-CSRF-Token")
                if not expected_csrf or not provided_csrf or not secrets.compare_digest(
                    expected_csrf, provided_csrf
                ):
                    return jsonify({"error": "Invalid or missing CSRF token."}), 403

            if request.path not in PUBLIC_API_PATHS:
                uid = session.get("user_id")
                if not uid:
                    return jsonify({"error": "Authentication required."}), 401
                user = g.db.users.find_one({"id": uid})
                if not user:
                    session.clear()
                    return jsonify({"error": "Authentication required."}), 401
                if user.get("banned"):
                    session.clear()
                    return jsonify({"error": "This account has been suspended by the admin."}), 403
                g.current_user = user

    @app.after_request
    def _security_headers(response):
        raw_origin = request.headers.get("Origin")
        origin = raw_origin.rstrip("/") if raw_origin else ""
        if origin and origin in _allowed_origins(app):
            response.headers["Access-Control-Allow-Origin"] = raw_origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Campanio, X-CSRF-Token"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
            response.headers["Vary"] = "Origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "frame-ancestors 'none'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.errorhandler(DuplicateKeyError)
    def _handle_duplicate_key(err):
        return jsonify({"error": "Conflict: duplicate or invalid reference."}), 409

    @app.get("/")
    def index():
        return jsonify({"service": "Campanio API", "status": "ok"})

    @app.get("/api/csrf")
    def get_csrf():
        token = session.get("csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["csrf_token"] = token
        return jsonify({"csrf_token": token})

    from .routes import register_blueprints
    register_blueprints(app)

    return app
