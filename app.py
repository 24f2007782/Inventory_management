import os
import secrets
from flask import Flask, abort, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db, login_manager
from models import ist_today


def set_user_password(user, password):
    user.password_hash = generate_password_hash(password)


def verify_user_password(user, password):
    return check_password_hash(user.password_hash, password)


def get_csrf_token():
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["_csrf_token"] = token
    return token


def create_app(test_config=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-pharmastock-secret-key-change-in-prod")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///inventory.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["CSRF_ENABLED"] = True

    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "error"

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": get_csrf_token,
            "today_date": ist_today(),
        }

    @app.before_request
    def validate_csrf():
        if not app.config.get("CSRF_ENABLED", True):
            return
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            session_token = session.get("_csrf_token")
            submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
            if not session_token or not submitted or not secrets.compare_digest(session_token, submitted):
                abort(400, description="Invalid or missing CSRF token.")

    from routes.auth import auth
    from routes.customers import customers
    from routes.dashboard import dashboard
    from routes.products import products
    from routes.purchases import purchases
    from routes.reports import reports
    from routes.sales import sales
    from routes.suppliers import suppliers
    from routes.users import users

    app.register_blueprint(auth)
    app.register_blueprint(dashboard)
    app.register_blueprint(products)
    app.register_blueprint(customers)
    app.register_blueprint(suppliers)
    app.register_blueprint(sales)
    app.register_blueprint(purchases)
    app.register_blueprint(reports)
    app.register_blueprint(users)

    os.makedirs(app.instance_path, exist_ok=True)
    with app.app_context():
        db.create_all()
        if not app.config.get("SKIP_SEED"):
            initialize_database()

    return app


def initialize_database():
    from models import User
    from seed_homeopathy import seed_indian_homeopathy_catalog

    if User.query.filter_by(username="superadmin").first() is None:
        superuser = User(
            username="superadmin",
            full_name="Chief Homoeopathic Pharmacist",
            email="admin@pharmastock.local",
            role="Super Admin",
            active=True,
        )
        set_user_password(superuser, "admin123")
        db.session.add(superuser)
        db.session.commit()

    seed_indian_homeopathy_catalog()


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=5000, debug=True)
