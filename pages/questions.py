"""Listing questions: the MongoDB part of the project.

Buyers ask questions about a listing and other users answer them.
Each question is one document in the `listing_questions` collection and
its answers are stored inside it as an embedded array.
"""
import re
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for

from db import get_mongo, query

bp = Blueprint("questions", __name__)

MIN_TEXT, MAX_TEXT = 5, 500


def collection():
    return get_mongo()["listing_questions"]


def listing_options():
    """Listings from MySQL, used for the dropdowns and to show car names."""
    rows = query(
        "SELECT l.listing_id, l.status, c.brand, c.model, c.year "
        "FROM Listing l JOIN Car c ON c.vin = l.vin"
    )
    return {r["listing_id"]: r for r in sorted(rows, key=lambda r: r["listing_id"])}


def user_options():
    rows = query("SELECT user_id, name FROM AppUser")
    return {r["user_id"]: r["name"] for r in sorted(rows, key=lambda r: r["name"])}


def check_text(text, what):
    """Return an error message, or None if the text is fine."""
    if len(text) < MIN_TEXT:
        return f"{what} must be at least {MIN_TEXT} characters."
    if len(text) > MAX_TEXT:
        return f"{what} can be at most {MAX_TEXT} characters."
    return None


def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@bp.route("/questions")
def list_questions():
    listing_id = to_int(request.args.get("listing_id"))
    status = request.args.get("status", "")
    search = request.args.get("q", "").strip()

    filters = {}
    if listing_id is not None:
        filters["listing_id"] = listing_id
    if status == "open":
        filters["is_resolved"] = False
    elif status == "resolved":
        filters["is_resolved"] = True
    if search:
        # Look for the word in the question and in its answers.
        pattern = {"$regex": re.escape(search), "$options": "i"}
        filters["$or"] = [{"question": pattern}, {"answers.text": pattern}]

    questions = list(collection().find(filters).sort("created_at", -1))
    return render_template(
        "questions/list.html",
        questions=questions,
        listings=listing_options(),
        users=user_options(),
        listing_id=listing_id,
        status=status,
        search=search,
    )


@bp.route("/questions/new", methods=["GET", "POST"])
def create_question():
    listings = listing_options()
    users = user_options()

    if request.method == "POST":
        listing_id = to_int(request.form.get("listing_id"))
        asker_id = to_int(request.form.get("asker_id"))
        text = request.form.get("question", "").strip()

        errors = []
        if listing_id not in listings:
            errors.append("Please choose a listing.")
        elif listings[listing_id]["status"] != "active":
            errors.append("Questions can only be asked on active listings.")
        if asker_id not in users:
            errors.append("Please choose who is asking.")
        error = check_text(text, "Question")
        if error:
            errors.append(error)

        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("questions/form.html", listings=listings, users=users,
                                   form=request.form)

        collection().insert_one({
            "listing_id": listing_id,
            "asker_id": asker_id,
            "question": text,
            "created_at": datetime.now().replace(microsecond=0),
            "answers": [],
            "is_resolved": False,
        })
        flash("Question posted.")
        return redirect(url_for("questions.list_questions", listing_id=listing_id))

    return render_template("questions/form.html", listings=listings, users=users,
                           form={"listing_id": request.args.get("listing_id", "")})
