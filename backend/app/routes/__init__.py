from .admin import bp as admin_bp
from .auth import bp as auth_bp
from .circles import bp as circles_bp
from .connections import bp as connections_bp
from .groups import bp as groups_bp
from .messages import bp as messages_bp
from .people import bp as people_bp
from .plans import bp as plans_bp
from .reports import bp as reports_bp


def register_blueprints(app):
    app.register_blueprint(auth_bp)
    app.register_blueprint(people_bp)
    app.register_blueprint(connections_bp)
    app.register_blueprint(messages_bp)
    app.register_blueprint(groups_bp)
    app.register_blueprint(circles_bp)
    app.register_blueprint(plans_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)
