"""Listing questions: the MongoDB part of the project.

Buyers ask questions about a listing and other users answer them.
Each question is one document in the `listing_questions` collection and
its answers are stored inside it as an embedded array.
"""
import re
from datetime import datetime

from bson import ObjectId
from flask import Blueprint, flash, redirect, render_template, request, url_for

from db import get_mongo, query

bp = Blueprint("questions", __name__)

MIN_TEXT, MAX_TEXT = 5, 500


def collection():
    return get_mongo()["listing_questions"]


def listing_options():
    """Listings from MySQL, used for the dropdowns and to show car names."""
    rows = query(
        "SELECT l.listing_id, l.status, l.seller_id, c.brand, c.model, c.year "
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


def find_question(question_id):
    """Return the question document, or None if the id is wrong or missing."""
    if not ObjectId.is_valid(question_id):
        return None
    return collection().find_one({"_id": ObjectId(question_id)})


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
        form=request.form,
    )


@bp.route("/questions/new", methods=["GET", "POST"])
def create_question():
    if request.method == "GET":
        return list_questions()
    listings = listing_options()
    users = user_options()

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
        return list_questions()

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


def after_action(question_id=None):
    if question_id and request.args.get("source") != "list":
        return redirect(url_for("questions.question_detail", question_id=question_id))
    return redirect(url_for("questions.list_questions", q=request.args.get("q") or None,
                            listing_id=to_int(request.args.get("listing_id")),
                            status=request.args.get("status") or None))


@bp.route("/questions/<question_id>")
def question_detail(question_id):
    question = find_question(question_id)
    if question is None:
        flash("Question not found.", "error")
        return redirect(url_for("questions.list_questions"))
    return render_template("questions/detail.html", q=question,
                           listings=listing_options(), users=user_options())


@bp.route("/questions/<question_id>/edit", methods=["GET", "POST"])
def edit_question(question_id):
    question = find_question(question_id)
    if question is None:
        flash("Question not found.", "error")
        return redirect(url_for("questions.list_questions"))

    if request.method == "POST":
        text = request.form.get("question", "").strip()
        error = check_text(text, "Question")
        if error:
            flash(error, "error")
            question["question"] = text
            return render_template("questions/form.html", question=question,
                                   users=user_options())
        result = collection().update_one({"_id": question["_id"]}, {"$set": {"question": text}})
        if not result.matched_count:
            flash("Question not found.", "error")
            return after_action()
        flash("Question updated.")
        return after_action(question_id)

    return render_template("questions/form.html", question=question,
                           users=user_options())


@bp.route("/questions/<question_id>/resolve", methods=["POST"])
def toggle_resolved(question_id):
    question = find_question(question_id)
    if question is None:
        flash("Question not found.", "error")
        return redirect(url_for("questions.list_questions"))
    new_value = not question.get("is_resolved", False)
    result = collection().update_one({"_id": question["_id"]}, {"$set": {"is_resolved": new_value}})
    if not result.matched_count:
        flash("Question not found.", "error")
        return after_action()
    flash("Question marked as resolved." if new_value else "Question opened again.")
    return after_action(question_id)


@bp.route("/questions/<question_id>/delete", methods=["POST"])
def delete_question(question_id):
    if not ObjectId.is_valid(question_id):
        flash("Question not found.", "error")
        return after_action()
    result = collection().delete_one({"_id": ObjectId(question_id)})
    if result.deleted_count:
        flash("Question and its answers deleted.")
    else:
        flash("Question not found.", "error")
    return after_action()


@bp.route("/questions/<question_id>/answers", methods=["POST"])
def add_answer(question_id):
    question = find_question(question_id)
    if question is None:
        flash("Question not found.", "error")
        return redirect(url_for("questions.list_questions"))

    user_id = to_int(request.form.get("user_id"))
    text = request.form.get("text", "").strip()
    errors = []
    if user_id not in user_options():
        errors.append("Please choose who is answering.")
    error = check_text(text, "Answer")
    if error:
        errors.append(error)

    if errors:
        for e in errors:
            flash(e, "error")
    else:
        # $push adds the answer to the embedded array of this document.
        collection().update_one({"_id": question["_id"]}, {"$push": {"answers": {
            "_id": ObjectId(),
            "user_id": user_id,
            "text": text,
            "created_at": datetime.now().replace(microsecond=0),
        }}})
        flash("Answer added.")
    return redirect(url_for("questions.question_detail", question_id=question_id))


@bp.route("/questions/<question_id>/answers/<answer_id>/delete", methods=["POST"])
def delete_answer(question_id, answer_id):
    question = find_question(question_id)
    if question is None:
        flash("Question not found.", "error")
        return redirect(url_for("questions.list_questions"))
    removed = False
    if ObjectId.is_valid(answer_id):
        result = collection().update_one(
            {"_id": question["_id"]},
            {"$pull": {"answers": {"_id": ObjectId(answer_id)}}},
        )
        removed = result.modified_count > 0
    if removed:
        flash("Answer deleted.")
    else:
        flash("Answer not found.", "error")
    return redirect(url_for("questions.question_detail", question_id=question_id))
