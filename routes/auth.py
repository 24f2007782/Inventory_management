from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app import set_user_password, verify_user_password
from extensions import db
from models import User
from routes.helpers import is_safe_redirect

auth = Blueprint("auth", __name__)


@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter_by(username=username).first()

        if user and user.active and verify_user_password(user, password):
            login_user(user)
            next_url = request.args.get("next")
            if is_safe_redirect(next_url):
                return redirect(next_url)
            return redirect(url_for("dashboard.index"))

        if user and not user.active:
            flash("This account is deactivated. Contact your Super Admin.", "error")
        else:
            flash("Invalid username or password.", "error")

    return render_template("login.html")


@auth.route("/logout", methods=["GET", "POST"])
def logout():
    if current_user.is_authenticated:
        logout_user()
        flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))


@auth.route("/profile/password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")

        if not verify_user_password(current_user, current_pw):
            flash("Current password is incorrect.", "error")
        elif len(new_pw) < 6:
            flash("New password must be at least 6 characters.", "error")
        elif new_pw != confirm_pw:
            flash("New passwords do not match.", "error")
        else:
            set_user_password(current_user, new_pw)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("dashboard.index"))

    return render_template("users/password.html")
