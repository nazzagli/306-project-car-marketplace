from flask import Blueprint, flash, redirect, render_template, request, url_for
from mysql.connector import IntegrityError

from db import execute, query

bp = Blueprint("users", __name__)


@bp.route("/users")
def list_users():
    users = query("SELECT user_id, name, email FROM AppUser ORDER BY user_id")
    return render_template("users/list.html", users=users)


@bp.route("/users/new", methods=["GET", "POST"])
def create_user():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        new_id = query("SELECT COALESCE(MAX(user_id), 0) + 1 AS id FROM AppUser")[0]["id"]
        try:
            execute(
                "INSERT INTO AppUser (user_id, name, email) VALUES (%s, %s, %s)",
                (new_id, name, email),
            )
        except IntegrityError:
            flash("This email is already used.", "error")
            return render_template("users/form.html")
        flash("User added.")
        return redirect(url_for("users.list_users"))

    return render_template("users/form.html")
