"""Listings page (Package C): Listing and its weak entity ListingPhoto."""
import re
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from mysql.connector import Error as MySQLError
from mysql.connector import IntegrityError

from db import execute, get_mongo, get_mysql, query

bp = Blueprint("listings", __name__)

STATUSES = ("active", "removed")
MAX_PRICE = 1_000_000_000      # asking_price is INT
MAX_MILEAGE = 2_000_000
MAX_URL = 200                  # ListingPhoto.image_url is VARCHAR(200)
URL_PATTERN = re.compile(r"^(https?://|/)\S+$")

SORTS = {
    "newest": ("listed_date", True),
    "oldest": ("listed_date", False),
    "price_asc": ("asking_price", False),
    "price_desc": ("asking_price", True),
    "mileage_asc": ("mileage", False),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def get_listing(listing_id):
    """The listing with its car and seller, or None."""
    rows = query(
        "SELECT l.listing_id, l.asking_price, l.status, l.listed_date, l.mileage, "
        "       l.vin, l.seller_id, c.brand, c.model, c.year, "
        "       u.name AS seller_name, u.email AS seller_email, d.company_name "
        "FROM Listing l "
        "JOIN Car c ON c.vin = l.vin "
        "JOIN AppUser u ON u.user_id = l.seller_id "
        "LEFT JOIN Dealership d ON d.user_id = u.user_id "
        "WHERE l.listing_id = %s",
        (listing_id,),
    )
    return rows[0] if rows else None


def get_photos(listing_id):
    return query(
        "SELECT photo_no, image_url FROM ListingPhoto WHERE listing_id = %s ORDER BY photo_no",
        (listing_id,),
    )


def get_activity(listing_id):
    """How many offers the listing has and whether it was sold."""
    return query(
        "SELECT (SELECT COUNT(*) FROM Offer WHERE listing_id = %s) AS offers, "
        "       (SELECT COUNT(*) FROM Transactions WHERE listing_id = %s) AS sales",
        (listing_id, listing_id),
    )[0]


def form_options():
    """Cars and sellers for the dropdowns, read from the database."""
    cars = query("SELECT vin, brand, model, year FROM Car ORDER BY brand, model, year")
    sellers = query(
        "SELECT u.user_id, u.name, "
        "       CASE WHEN d.user_id IS NULL THEN 'Individual' ELSE 'Dealership' END AS user_type "
        "FROM AppUser u LEFT JOIN Dealership d ON d.user_id = u.user_id "
        "ORDER BY u.name"
    )
    return cars, sellers


def validate_listing(form, listing_id=None, locked=None):
    """Return (listing dict, dict of field -> error message).

    "locked" holds the vin and seller_id that cannot change because the
    listing already has offers. Those values replace what the form sent.
    """
    listing = {
        "vin": form.get("vin", "").strip().upper(),
        "seller_id": form.get("seller_id", "").strip(),
        "asking_price": form.get("asking_price", "").strip(),
        "mileage": form.get("mileage", "").strip(),
        "listed_date": form.get("listed_date", "").strip(),
        "status": form.get("status", "").strip(),
    }
    if locked:
        listing["vin"] = locked["vin"]
        listing["seller_id"] = str(locked["seller_id"])
    errors = {}

    car = query("SELECT vin, year FROM Car WHERE vin = %s", (listing["vin"],)) if listing["vin"] else []
    if not car:
        errors["vin"] = "Please choose a car."

    if to_int(listing["seller_id"]) is None or not query(
            "SELECT user_id FROM AppUser WHERE user_id = %s", (to_int(listing["seller_id"]),)):
        errors["seller_id"] = "Please choose a seller."

    price = to_int(listing["asking_price"])
    if price is None or price <= 0:
        errors["asking_price"] = "Price must be a positive whole number."
    elif price > MAX_PRICE:
        errors["asking_price"] = f"Price can be at most {MAX_PRICE:,} TL."

    mileage = to_int(listing["mileage"])
    if mileage is None or mileage <= 0:
        errors["mileage"] = "Mileage must be a positive whole number."
    elif mileage > MAX_MILEAGE:
        errors["mileage"] = f"Mileage can be at most {MAX_MILEAGE:,} km."

    try:
        listed = date.fromisoformat(listing["listed_date"])
        if listed > date.today():
            errors["listed_date"] = "Listing date cannot be in the future."
        elif car and car[0]["year"] and listed.year < car[0]["year"] - 1:
            errors["listed_date"] = f"Listing date cannot be before the car's model year ({car[0]['year']})."
    except ValueError:
        errors["listed_date"] = "Please enter a valid listing date."

    if listing["status"] not in STATUSES:
        errors["status"] = "Status must be active or removed."

    # Rules the tables do not enforce.
    if not errors and listing["status"] == "active":
        other = query(
            "SELECT listing_id FROM Listing WHERE vin = %s AND status = 'active' AND listing_id <> %s",
            (listing["vin"], listing_id or 0),
        )
        if other:
            errors["vin"] = (f"This car already has an active listing (#{other[0]['listing_id']}). "
                             "Remove that listing first.")
        elif listing_id and get_activity(listing_id)["sales"]:
            errors["status"] = "This listing was sold, so it cannot be active again."

    return listing, errors


def render_form(listing, errors, is_new, listing_id=None, locked=False):
    cars, sellers = form_options()
    return render_template(
        "listings/form.html", listing=listing, errors=errors, is_new=is_new,
        listing_id=listing_id, locked=locked, cars=cars, sellers=sellers,
        today=date.today().isoformat(),
    )


def flash_errors(errors):
    for message in errors.values():
        flash(message, "error")


# ---------------------------------------------------------------------------
# Read: list, search and filter
# ---------------------------------------------------------------------------
@bp.route("/listings")
def list_listings():
    search = request.args.get("q", "").strip()
    brand = request.args.get("brand", "")
    status = request.args.get("status", "")
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    sort = request.args.get("sort", "newest")

    sql = (
        "SELECT l.listing_id, l.asking_price, l.status, l.listed_date, l.mileage, l.vin, "
        "       c.brand, c.model, c.year, u.name AS seller_name, "
        "       (d.user_id IS NOT NULL) AS is_dealer "
        "FROM Listing l "
        "JOIN Car c ON c.vin = l.vin "
        "JOIN AppUser u ON u.user_id = l.seller_id "
        "LEFT JOIN Dealership d ON d.user_id = u.user_id "
        "WHERE 1 = 1"
    )
    params = []
    if search:
        sql += " AND (c.brand LIKE %s OR c.model LIKE %s OR u.name LIKE %s OR l.vin LIKE %s)"
        params += [f"%{search}%"] * 4
    if brand:
        sql += " AND c.brand = %s"
        params.append(brand)
    if status in STATUSES:
        sql += " AND l.status = %s"
        params.append(status)

    low, high = to_int(min_price), to_int(max_price)
    if min_price and (low is None or low < 0):
        flash("Minimum price must be a positive whole number. That filter was ignored.", "error")
        min_price, low = "", None
    if max_price and (high is None or high < 0):
        flash("Maximum price must be a positive whole number. That filter was ignored.", "error")
        max_price, high = "", None
    if low is not None and high is not None and low > high:
        flash("Minimum price is greater than maximum price, so nothing can match.", "error")
    if low is not None:
        sql += " AND l.asking_price >= %s"
        params.append(low)
    if high is not None:
        sql += " AND l.asking_price <= %s"
        params.append(high)

    listings = query(sql, params)
    key, reverse = SORTS.get(sort, SORTS["newest"])
    listings.sort(key=lambda l: (l[key] if l[key] is not None else 0, l["listing_id"]), reverse=reverse)

    # First photo and photo count of every listing.
    covers, photo_counts = {}, {}
    for p in query("SELECT listing_id, photo_no, image_url FROM ListingPhoto ORDER BY listing_id, photo_no"):
        covers.setdefault(p["listing_id"], p["image_url"])
        photo_counts[p["listing_id"]] = photo_counts.get(p["listing_id"], 0) + 1
    for l in listings:
        l["cover_url"] = covers.get(l["listing_id"])
        l["photo_count"] = photo_counts.get(l["listing_id"], 0)

    brands = sorted(r["brand"] for r in query("SELECT DISTINCT brand FROM Car"))
    totals = query(
        "SELECT COUNT(*) AS total, "
        "       COALESCE(SUM(status = 'active'), 0) AS active, "
        "       COALESCE(SUM(status = 'removed'), 0) AS removed "
        "FROM Listing"
    )[0]

    return render_template(
        "listings/list.html", listings=listings, brands=brands, totals=totals,
        search=search, brand=brand, status=status,
        min_price=min_price, max_price=max_price, sort=sort,
    )


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------
@bp.route("/listings/new", methods=["GET", "POST"])
def create_listing():
    if request.method == "POST":
        listing, errors = validate_listing(request.form)
        if errors:
            flash_errors(errors)
            return render_form(listing, errors, is_new=True)

        new_id = query("SELECT COALESCE(MAX(listing_id), 0) + 1 AS id FROM Listing")[0]["id"]
        try:
            execute(
                "INSERT INTO Listing (listing_id, asking_price, status, listed_date, mileage, vin, seller_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (new_id, int(listing["asking_price"]), listing["status"], listing["listed_date"],
                 int(listing["mileage"]), listing["vin"], int(listing["seller_id"])),
            )
        except IntegrityError:
            flash("The listing could not be saved. Please try again.", "error")
            return render_form(listing, {}, is_new=True)
        flash(f"Listing #{new_id} created. You can add photos now.")
        return redirect(url_for("listings.listing_detail", listing_id=new_id))

    listing = {"vin": request.args.get("vin", ""), "seller_id": "", "asking_price": "",
               "mileage": "", "listed_date": date.today().isoformat(), "status": "active"}
    return render_form(listing, {}, is_new=True)


# ---------------------------------------------------------------------------
# Read: detail page with photos
# ---------------------------------------------------------------------------
@bp.route("/listings/<int:listing_id>")
def listing_detail(listing_id, photo_error=None, photo_url=""):
    listing = get_listing(listing_id)
    if not listing:
        flash("Listing not found.", "error")
        return redirect(url_for("listings.list_listings"))
    photos = get_photos(listing_id)
    next_no = (photos[-1]["photo_no"] + 1) if photos else 1
    return render_template(
        "listings/detail.html", listing=listing, photos=photos, next_no=next_no,
        activity=get_activity(listing_id), photo_error=photo_error, photo_url=photo_url,
    )


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------
@bp.route("/listings/<int:listing_id>/edit", methods=["GET", "POST"])
def edit_listing(listing_id):
    current = get_listing(listing_id)
    if not current:
        flash("Listing not found.", "error")
        return redirect(url_for("listings.list_listings"))

    # Once a listing has offers, its car and seller stay fixed, otherwise an
    # existing offer could end up on the buyer's own listing.
    locked = current if get_activity(listing_id)["offers"] else None

    if request.method == "POST":
        listing, errors = validate_listing(request.form, listing_id=listing_id, locked=locked)
        if errors:
            flash_errors(errors)
            return render_form(listing, errors, is_new=False, listing_id=listing_id, locked=bool(locked))
        execute(
            "UPDATE Listing SET asking_price = %s, status = %s, listed_date = %s, mileage = %s, "
            "vin = %s, seller_id = %s WHERE listing_id = %s",
            (int(listing["asking_price"]), listing["status"], listing["listed_date"],
             int(listing["mileage"]), listing["vin"], int(listing["seller_id"]), listing_id),
        )
        flash(f"Listing #{listing_id} updated.")
        return redirect(url_for("listings.listing_detail", listing_id=listing_id))

    listing = {
        "vin": current["vin"], "seller_id": str(current["seller_id"]),
        "asking_price": current["asking_price"],
        "mileage": current["mileage"] if current["mileage"] is not None else "",
        "listed_date": current["listed_date"].isoformat(), "status": current["status"],
    }
    return render_form(listing, {}, is_new=False, listing_id=listing_id, locked=bool(locked))


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------
@bp.route("/listings/<int:listing_id>/delete", methods=["POST"])
def delete_listing(listing_id):
    """Delete a listing. Its photos and favorite entries go with it (ON DELETE
    CASCADE). A listing with offers or a sale cannot be deleted (foreign key)."""
    try:
        deleted = execute("DELETE FROM Listing WHERE listing_id = %s", (listing_id,))
    except IntegrityError:
        flash("This listing has offers or a sale, so it cannot be deleted. "
              "Set its status to removed instead.", "error")
        return redirect(url_for("listings.listing_detail", listing_id=listing_id))

    if not deleted:
        flash("Listing not found.", "error")
        return redirect(url_for("listings.list_listings"))

    # Questions about this listing live in MongoDB; remove them too.
    try:
        removed = get_mongo()["listing_questions"].delete_many({"listing_id": listing_id}).deleted_count
    except Exception:  # MongoDB is not running: the MySQL part is still done
        removed = 0
        flash("Listing deleted, but its questions in MongoDB could not be removed.", "error")
    note = f" and {removed} question(s)" if removed else ""
    flash(f"Listing #{listing_id} deleted together with its photos{note}.")
    return redirect(url_for("listings.list_listings"))


# ---------------------------------------------------------------------------
# ListingPhoto: add and delete
# ---------------------------------------------------------------------------
@bp.route("/listings/<int:listing_id>/photos", methods=["POST"])
def add_photo(listing_id):
    url = request.form.get("image_url", "").strip()
    error = None
    if not url:
        error = "Photo URL is required."
    elif len(url) > MAX_URL:
        error = f"Photo URL can be at most {MAX_URL} characters."
    elif not URL_PATTERN.match(url):
        error = "Photo URL must start with http://, https:// or / and cannot contain spaces."
    if error:
        flash(error, "error")
        return listing_detail(listing_id, photo_error=error, photo_url=url)

    # photo_no is numbered inside each listing: 1, 2, 3 ...
    # The listing row is locked so two uploads at once cannot get the same number.
    conn = get_mysql()
    try:
        cur = conn.cursor()
        conn.start_transaction()
        cur.execute("SELECT listing_id FROM Listing WHERE listing_id = %s FOR UPDATE", (listing_id,))
        if cur.fetchone() is None:
            conn.rollback()
            flash("Listing not found.", "error")
            return redirect(url_for("listings.list_listings"))
        cur.execute("SELECT COALESCE(MAX(photo_no), 0) + 1 FROM ListingPhoto WHERE listing_id = %s",
                    (listing_id,))
        photo_no = cur.fetchone()[0]
        cur.execute("INSERT INTO ListingPhoto (photo_no, image_url, listing_id) VALUES (%s, %s, %s)",
                    (photo_no, url, listing_id))
        conn.commit()
    except MySQLError:
        conn.rollback()
        flash("The photo could not be saved. Please try again.", "error")
        return redirect(url_for("listings.listing_detail", listing_id=listing_id))
    finally:
        conn.close()

    flash(f"Photo #{photo_no} added.")
    return redirect(url_for("listings.listing_detail", listing_id=listing_id) + "#photos")


@bp.route("/listings/<int:listing_id>/photos/<int:photo_no>/delete", methods=["POST"])
def delete_photo(listing_id, photo_no):
    deleted = execute("DELETE FROM ListingPhoto WHERE listing_id = %s AND photo_no = %s",
                      (listing_id, photo_no))
    if deleted:
        flash(f"Photo #{photo_no} deleted.")
    else:
        flash("Photo not found.", "error")
    return redirect(url_for("listings.listing_detail", listing_id=listing_id) + "#photos")
