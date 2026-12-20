from contextlib import contextmanager

from flask import Blueprint, flash, redirect, render_template, request, url_for
from mysql.connector import Error, IntegrityError

from db import get_mysql, query

bp = Blueprint("offers", __name__, url_prefix="/offers")

STATUSES = ("pending", "accepted", "rejected", "withdrawn")
MAX_INT = 2147483647


@contextmanager
def transaction():
    conn = get_mysql()
    try:
        with conn.cursor(dictionary=True) as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def next_id(cur, table):
    # These keys are not AUTO_INCREMENT. Lock even when the table has no rows.
    # The dedicated connection closes after commit or rollback, releasing the lock.
    keys = {"Offer": "offer_id", "Transactions": "transaction_id", "Review": "review_id"}
    key = keys[table]
    cur.execute("SELECT GET_LOCK(CONCAT(DATABASE(), '.', %s), 5) AS acquired", (table,))
    if not cur.fetchone()["acquired"]:
        raise Error("Could not reserve an ID.")
    cur.execute(f"SELECT COALESCE(MAX({key}), 0) + 1 AS id FROM {table} FOR UPDATE")
    return cur.fetchone()["id"]


def positive_int(value):
    if value and len(value) <= 10 and value.isascii() and value.isdigit():
        number = int(value)
        if 0 < number <= MAX_INT:
            return number
    return None


def check_listing(cur, listing_id, buyer_id):
    # New offers and sales for the same listing must take turns.
    cur.execute("SELECT seller_id, status FROM Listing WHERE listing_id = %s FOR UPDATE",
                (listing_id,))
    listing = cur.fetchone()
    if not listing:
        raise ValueError("Listing not found.")
    if listing["seller_id"] == buyer_id:
        raise ValueError("You cannot make an offer on your own listing.")
    cur.execute("SELECT transaction_id FROM Transactions WHERE listing_id = %s",
                (listing_id,))
    if cur.fetchone():
        raise ValueError("This listing has already been sold.")
    if listing["status"] != "active":
        raise ValueError("Only active listings can receive or accept offers.")


@bp.route("")
def list_offers():
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    listing_id = positive_int(request.args.get("listing_id"))

    sql = """
        SELECT o.offer_id, o.offer_date, o.amount, o.status, o.listing_id,
               b.name AS buyer, c.brand, c.model, c.year, l.asking_price,
               l.status AS listing_status, t.offer_id AS winning_offer,
               t.transaction_id, t.sale_date, r.rating, r.comment
        FROM Offer o
        JOIN AppUser b ON b.user_id = o.buyer_id
        JOIN Listing l ON l.listing_id = o.listing_id
        JOIN Car c ON c.vin = l.vin
        LEFT JOIN Transactions t ON t.listing_id = o.listing_id
        LEFT JOIN Review r ON r.transaction_id = t.transaction_id AND t.offer_id = o.offer_id
        WHERE 1 = 1
    """
    params = []
    if search:
        sql += " AND (b.name LIKE %s OR CONCAT(c.brand, ' ', c.model) LIKE %s)"
        params.extend([f"%{search}%"] * 2)
    if status in STATUSES:
        sql += " AND o.status = %s"
        params.append(status)
    if listing_id:
        sql += " AND o.listing_id = %s"
        params.append(listing_id)
    offers = query(sql + " ORDER BY o.offer_date DESC, o.offer_id DESC", params)
    listings = query("""
        SELECT l.listing_id, l.seller_id, l.asking_price, c.brand, c.model,
               s.name AS seller, l.status, t.transaction_id
        FROM Listing l JOIN Car c ON c.vin = l.vin
        JOIN AppUser s ON s.user_id = l.seller_id
        LEFT JOIN Transactions t ON t.listing_id = l.listing_id
        ORDER BY l.listing_id
    """)
    available = [item for item in listings
                 if item["status"] == "active" and item["transaction_id"] is None]
    buyers = query("SELECT user_id, name FROM AppUser ORDER BY name, user_id")
    return render_template("offers/list.html", offers=offers, listings=listings,
                           available=available, buyers=buyers, search=search,
                           status=status, statuses=STATUSES, listing_id=listing_id)


@bp.route("/new", methods=["GET", "POST"])
def create_offer():
    if request.method == "POST":
        listing_id = positive_int(request.form.get("listing_id"))
        buyer_id = positive_int(request.form.get("buyer_id"))
        amount = positive_int(request.form.get("amount"))
        if not listing_id or not buyer_id:
            flash("Choose a listing and a buyer.", "error")
        elif not amount:
            flash("Enter a whole number between 1 and 2,147,483,647 for the offer.", "error")
        else:
            try:
                with transaction() as cur:
                    check_listing(cur, listing_id, buyer_id)
                    offer_id = next_id(cur, "Offer")
                    cur.execute("""
                        INSERT INTO Offer (offer_id, amount, status, offer_date, listing_id, buyer_id)
                        VALUES (%s, %s, 'pending', CURDATE(), %s, %s)
                    """, (offer_id, amount, listing_id, buyer_id))
            except ValueError as error:
                flash(str(error), "error")
            except IntegrityError:
                flash("The listing or buyer changed. Select them again and retry.", "error")
            except Error:
                flash("Could not save the offer. Please try again.", "error")
            else:
                flash("Offer added.")
                return redirect(url_for("offers.list_offers", listing_id=listing_id))

    return list_offers()


def back_to_offers():
    return redirect(url_for("offers.list_offers", q=request.args.get("q") or None,
                            listing_id=positive_int(request.args.get("listing_id")),
                            status=request.args.get("status") or None))


def pending_offer(cur, offer_id):
    cur.execute("SELECT listing_id, buyer_id, amount, status FROM Offer WHERE offer_id = %s FOR UPDATE",
                (offer_id,))
    offer = cur.fetchone()
    if not offer:
        raise ValueError("Offer not found.")
    if offer["status"] != "pending":
        raise ValueError("Only pending offers can be changed.")
    previous = request.form.get("previous_amount")
    if previous is not None and positive_int(previous) != offer["amount"]:
        raise ValueError("The amount changed. Check the new offer before continuing.")
    return offer


@bp.post("/<int:offer_id>/edit")
def edit_offer(offer_id):
    amount = positive_int(request.form.get("amount"))
    if not amount:
        flash("Enter a whole number between 1 and 2,147,483,647 for the offer.", "error")
        return back_to_offers()
    try:
        with transaction() as cur:
            offer = pending_offer(cur, offer_id)
            check_listing(cur, offer["listing_id"], offer["buyer_id"])
            cur.execute("UPDATE Offer SET amount = %s WHERE offer_id = %s", (amount, offer_id))
    except ValueError as error:
        flash(str(error), "error")
    except Error:
        flash("Could not update the offer. Please try again.", "error")
    else:
        flash("Offer updated.")
    return back_to_offers()


@bp.post("/<int:offer_id>/status")
def update_status(offer_id):
    status = request.form.get("status")
    if status not in ("accepted", "rejected", "withdrawn"):
        flash("Choose Accept, Reject or Withdraw.", "error")
        return back_to_offers()

    try:
        with transaction() as cur:
            offer = pending_offer(cur, offer_id)
            if status == "accepted":
                check_listing(cur, offer["listing_id"], offer["buyer_id"])

            cur.execute("UPDATE Offer SET status = %s WHERE offer_id = %s", (status, offer_id))
            if status == "accepted":
                # The offer and its sale are committed together, using the same listing.
                sale_id = next_id(cur, "Transactions")
                cur.execute("""
                    INSERT INTO Transactions (transaction_id, sale_date, offer_id, listing_id)
                    VALUES (%s, CURDATE(), %s, %s)
                """, (sale_id, offer_id, offer["listing_id"]))
                cur.execute("UPDATE Listing SET status = 'removed' WHERE listing_id = %s",
                            (offer["listing_id"],))
    except ValueError as error:
        flash(str(error), "error")
    except IntegrityError:
        flash("A sale already exists for this listing or offer. Refresh the list.", "error")
    except Error:
        flash("The status change could not be saved. No changes were made.", "error")
    else:
        flash("Offer accepted and sale recorded." if status == "accepted" else f"Offer {status}.")
    return back_to_offers()


@bp.post("/<int:offer_id>/delete")
def delete_offer(offer_id):
    try:
        with transaction() as cur:
            cur.execute("DELETE FROM Offer WHERE offer_id = %s AND status <> 'accepted'", (offer_id,))
            deleted = cur.rowcount
    except IntegrityError:
        flash("An offer linked to a sale cannot be deleted.", "error")
    except Error:
        flash("Could not delete this offer. Please try again.", "error")
    else:
        if deleted:
            flash("Offer deleted.")
        else:
            flash("This offer was already deleted or accepted.", "error")
    return back_to_offers()


@bp.route("/sales/<int:transaction_id>/review", methods=["GET", "POST"])
def review_sale(transaction_id):
    rows = query("""
        SELECT t.transaction_id, t.sale_date, t.listing_id, c.brand, c.model,
               b.name AS buyer, o.amount, r.rating, r.comment
        FROM Transactions t
        JOIN Offer o ON o.offer_id = t.offer_id AND o.listing_id = t.listing_id
        JOIN AppUser b ON b.user_id = o.buyer_id
        JOIN Listing l ON l.listing_id = t.listing_id
        JOIN Car c ON c.vin = l.vin
        LEFT JOIN Review r ON r.transaction_id = t.transaction_id
        WHERE t.transaction_id = %s AND o.status = 'accepted'
    """, (transaction_id,))
    if not rows:
        flash("Sale not found.", "error")
        return redirect(url_for("offers.list_offers"))
    sale = rows[0]

    if request.method == "POST":
        rating = positive_int(request.form.get("rating"))
        comment = request.form.get("comment", "").strip()
        if not rating or rating > 5:
            flash("Select a rating from 1 to 5.", "error")
        elif len(comment) > 200:
            flash("The review cannot exceed 200 characters.", "error")
        else:
            try:
                with transaction() as cur:
                    if sale["rating"] is None:
                        review_id = next_id(cur, "Review")
                        cur.execute("""
                            INSERT INTO Review (review_id, rating, comment, transaction_id)
                            VALUES (%s, %s, %s, %s)
                        """, (review_id, rating, comment, transaction_id))
                    else:
                        cur.execute("UPDATE Review SET rating = %s, comment = %s WHERE transaction_id = %s",
                                    (rating, comment, transaction_id))
            except IntegrityError:
                flash("The sale or its review changed. Reload the page and try again.", "error")
            except Error:
                flash("Could not save the review. Please try again.", "error")
            else:
                flash("Review saved.")
                return redirect(url_for("offers.list_offers"))
    return render_template("offers/review.html", sale=sale)
