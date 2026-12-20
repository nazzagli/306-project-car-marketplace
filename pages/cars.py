import re
from datetime import date

from flask import Blueprint, flash, redirect, render_template, request, url_for
from mysql.connector import IntegrityError

from db import execute, get_mysql, query

bp = Blueprint("cars", __name__)

# 17 letters or digits. Real VINs never use I, O or Q.
VIN_PATTERN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
MIN_YEAR = 1950


def validate_car(form, check_vin):
    """Return (car dict, list of error messages)."""
    car = {
        "vin": form.get("vin", "").strip().upper(),
        "brand": form.get("brand", "").strip(),
        "model": form.get("model", "").strip(),
        "year": form.get("year", "").strip(),
    }
    errors = []

    if check_vin and not VIN_PATTERN.match(car["vin"]):
        errors.append("VIN must be exactly 17 letters or digits (I, O and Q are not allowed).")
    if not car["brand"] or len(car["brand"]) > 30:
        errors.append("Brand is required and can be at most 30 characters.")
    if not car["model"] or len(car["model"]) > 30:
        errors.append("Model is required and can be at most 30 characters.")

    max_year = date.today().year + 1
    if car["year"] == "":
        car["year"] = None
    elif not car["year"].isdigit() or not MIN_YEAR <= int(car["year"]) <= max_year:
        errors.append(f"Year must be between {MIN_YEAR} and {max_year}.")
    else:
        car["year"] = int(car["year"])

    return car, errors


@bp.route("/cars")
def list_cars():
    brand = request.args.get("brand", "")
    year = request.args.get("year", "")
    search = request.args.get("q", "").strip()

    sql = "SELECT vin, brand, model, year FROM Car WHERE 1 = 1"
    params = []
    if brand:
        sql += " AND brand = %s"
        params.append(brand)
    if year.isdigit():
        sql += " AND year = %s"
        params.append(int(year))
    if search:
        sql += " AND (model LIKE %s OR vin LIKE %s)"
        params += [f"%{search}%", f"%{search}%"]
    cars = query(sql, params)
    cars.sort(key=lambda c: (c["brand"], c["model"], c["year"] or 0))

    # Number of reports and listings of each car, with GROUP BY and COUNT.
    report_counts = {r["vin"]: r["total"] for r in query(
        "SELECT vin, COUNT(*) AS total FROM InspectionReport GROUP BY vin")}
    listing_counts = {r["vin"]: r["total"] for r in query(
        "SELECT vin, COUNT(*) AS total FROM Listing GROUP BY vin")}
    for car in cars:
        car["report_count"] = report_counts.get(car["vin"], 0)
        car["listing_count"] = listing_counts.get(car["vin"], 0)

    brands = sorted(r["brand"] for r in query("SELECT DISTINCT brand FROM Car"))
    years = sorted((r["year"] for r in query(
        "SELECT DISTINCT year FROM Car WHERE year IS NOT NULL")), reverse=True)

    return render_template("cars/list.html", cars=cars, brands=brands, years=years,
                           brand=brand, year=year, search=search)


@bp.route("/cars/new", methods=["GET", "POST"])
def create_car():
    if request.method == "POST":
        car, errors = validate_car(request.form, check_vin=True)
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("cars/form.html", car=car, is_new=True)
        try:
            execute(
                "INSERT INTO Car (vin, brand, model, year) VALUES (%s, %s, %s, %s)",
                (car["vin"], car["brand"], car["model"], car["year"]),
            )
        except IntegrityError:
            flash(f"A car with VIN {car['vin']} already exists.", "error")
            return render_template("cars/form.html", car=car, is_new=True)
        flash(f"{car['brand']} {car['model']} added.")
        return redirect(url_for("cars.list_cars"))

    return render_template("cars/form.html", car=None, is_new=True)


@bp.route("/cars/<vin>/edit", methods=["GET", "POST"])
def edit_car(vin):
    rows = query("SELECT vin, brand, model, year FROM Car WHERE vin = %s", (vin,))
    if not rows:
        flash("Car not found.", "error")
        return redirect(url_for("cars.list_cars"))

    if request.method == "POST":
        # The VIN is the primary key, so it cannot be changed here.
        car, errors = validate_car(request.form, check_vin=False)
        car["vin"] = vin
        if errors:
            for e in errors:
                flash(e, "error")
            return render_template("cars/form.html", car=car, is_new=False)
        execute(
            "UPDATE Car SET brand = %s, model = %s, year = %s WHERE vin = %s",
            (car["brand"], car["model"], car["year"], vin),
        )
        flash("Car updated.")
        return redirect(url_for("cars.list_cars"))

    return render_template("cars/form.html", car=rows[0], is_new=False)


def validate_report(form):
    """Return (report dict, list of error messages)."""
    report = {
        "inspection_date": form.get("inspection_date", "").strip(),
        "result": form.get("result", "").strip(),
    }
    errors = []
    try:
        d = date.fromisoformat(report["inspection_date"])
        if d > date.today():
            errors.append("Inspection date cannot be in the future.")
    except ValueError:
        errors.append("Please enter a valid inspection date.")
    if not report["result"]:
        errors.append("Result is required.")
    elif len(report["result"]) > 100:
        errors.append("Result can be at most 100 characters.")
    return report, errors


@bp.route("/cars/<vin>")
def car_detail(vin):
    rows = query("SELECT vin, brand, model, year FROM Car WHERE vin = %s", (vin,))
    if not rows:
        flash("Car not found.", "error")
        return redirect(url_for("cars.list_cars"))
    reports = query(
        "SELECT report_id, inspection_date, result FROM InspectionReport WHERE vin = %s",
        (vin,),
    )
    reports.sort(key=lambda r: r["inspection_date"], reverse=True)
    listings = query(
        "SELECT listing_id, asking_price, status, listed_date FROM Listing WHERE vin = %s",
        (vin,),
    )
    listings.sort(key=lambda l: l["listed_date"], reverse=True)
    return render_template("cars/detail.html", car=rows[0], reports=reports,
                           listings=listings, today=date.today().isoformat())


@bp.route("/cars/<vin>/reports/new", methods=["POST"])
def create_report(vin):
    if not query("SELECT vin FROM Car WHERE vin = %s", (vin,)):
        flash("Car not found.", "error")
        return redirect(url_for("cars.list_cars"))

    report, errors = validate_report(request.form)
    if errors:
        for e in errors:
            flash(e, "error")
        return redirect(url_for("cars.car_detail", vin=vin))

    last_id = query("SELECT MAX(report_id) AS last_id FROM InspectionReport")[0]["last_id"]
    new_id = (last_id or 0) + 1  # MAX is NULL when the table is empty
    execute(
        "INSERT INTO InspectionReport (report_id, inspection_date, result, vin) "
        "VALUES (%s, %s, %s, %s)",
        (new_id, report["inspection_date"], report["result"], vin),
    )
    flash("Inspection report added.")
    return redirect(url_for("cars.car_detail", vin=vin))


@bp.route("/reports/<int:report_id>/edit", methods=["GET", "POST"])
def edit_report(report_id):
    rows = query(
        "SELECT r.report_id, r.inspection_date, r.result, r.vin, c.brand, c.model "
        "FROM InspectionReport r JOIN Car c ON c.vin = r.vin WHERE r.report_id = %s",
        (report_id,),
    )
    if not rows:
        flash("Inspection report not found.", "error")
        return redirect(url_for("cars.list_cars"))
    report = rows[0]

    if request.method == "POST":
        new_values, errors = validate_report(request.form)
        if errors:
            for e in errors:
                flash(e, "error")
            report.update(new_values)
            return render_template("cars/report_form.html", report=report,
                                   today=date.today().isoformat())
        execute(
            "UPDATE InspectionReport SET inspection_date = %s, result = %s WHERE report_id = %s",
            (new_values["inspection_date"], new_values["result"], report_id),
        )
        flash("Inspection report updated.")
        return redirect(url_for("cars.car_detail", vin=report["vin"]))

    return render_template("cars/report_form.html", report=report,
                           today=date.today().isoformat())


@bp.route("/reports/<int:report_id>/delete", methods=["POST"])
def delete_report(report_id):
    rows = query("SELECT vin FROM InspectionReport WHERE report_id = %s", (report_id,))
    if not rows:
        flash("Inspection report not found.", "error")
        return redirect(url_for("cars.list_cars"))
    execute("DELETE FROM InspectionReport WHERE report_id = %s", (report_id,))
    flash(f"Inspection report #{report_id} deleted.")
    return redirect(url_for("cars.car_detail", vin=rows[0]["vin"]))


@bp.route("/cars/<vin>/delete", methods=["POST"])
def delete_car(vin):
    """Delete a car together with its inspection reports.

    Both deletes run in one transaction. If the car is used by a listing,
    MySQL rejects the delete (foreign key) and nothing is removed.
    """
    conn = get_mysql()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM InspectionReport WHERE vin = %s", (vin,))
        cur.execute("DELETE FROM Car WHERE vin = %s", (vin,))
        deleted = cur.rowcount
        conn.commit()
    except IntegrityError:
        conn.rollback()
        flash("This car cannot be deleted because it has a listing. "
              "Delete its listings first.", "error")
        return redirect(url_for("cars.car_detail", vin=vin))
    finally:
        conn.close()

    if deleted:
        flash(f"Car {vin} deleted.")
    else:
        flash("Car not found.", "error")
    return redirect(url_for("cars.list_cars"))
