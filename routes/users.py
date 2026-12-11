from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user

from app import set_user_password
from extensions import db
from models import User
from routes.helpers import roles_required

users = Blueprint("users", __name__, url_prefix="/users")

ROLES = ["Super Admin", "Pharmacist", "Staff"]


@users.route("/")
@roles_required("Super Admin")
def list_users():
    user_rows = User.query.order_by(User.created_at.asc()).all()
    return render_template("users/list.html", users=user_rows, roles=ROLES)


@users.route("/add", methods=["GET", "POST"])
@roles_required("Super Admin")
def add():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        role = request.form.get("role", "Staff").strip()
        password = request.form.get("password", "")

        if not all([username, email, password]):
            flash("Username, email, and password are required.", "error")
        elif role not in ROLES:
            flash("Invalid role selected.", "error")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "error")
        elif User.query.filter((User.username == username) | (User.email == email)).first():
            flash("A user with that username or email already exists.", "error")
        else:
            new_user = User(
                username=username,
                full_name=full_name or username,
                email=email,
                role=role,
                active=True,
            )
            set_user_password(new_user, password)
            db.session.add(new_user)
            db.session.commit()
            flash(f"Staff account '{username}' created.", "success")
            return redirect(url_for("users.list_users"))

    return render_template("users/form.html", roles=ROLES)


@users.route("/<int:user_id>/toggle", methods=["POST"])
@roles_required("Super Admin")
def toggle_active(user_id):
    target = db.session.get(User, user_id)
    if target is None:
        flash("User not found.", "error")
        return redirect(url_for("users.list_users"))
    if target.id == current_user.id:
        flash("You cannot deactivate your own currently signed-in account.", "error")
        return redirect(url_for("users.list_users"))

    target.active = not target.active
    db.session.commit()
    state_label = "activated" if target.active else "deactivated"
    flash(f"User '{target.username}' {state_label}.", "success")
    return redirect(url_for("users.list_users"))
