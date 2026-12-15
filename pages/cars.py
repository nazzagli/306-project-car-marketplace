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

    sql = """
        SELECT c.vin, c.brand, c.model, c.year,
               (SELECT COUNT(*) FROM InspectionReport r WHERE r.vin = c.vin) AS report_count,
               (SELECT COUNT(*) FROM Listing l WHERE l.vin = c.vin) AS listing_count
        FROM Car c
        WHERE 1 = 1
    """
    params = []
    if brand:
        sql += " AND c.brand = %s"
        params.append(brand)
    if year.isdigit():
        sql += " AND c.year = %s"
        params.append(int(year))
    if search:
        sql += " AND (c.model LIKE %s OR c.vin LIKE %s)"
        params += [f"%{search}%", f"%{search}%"]
    sql += " ORDER BY c.brand, c.model, c.year"

    cars = query(sql, params)
    brands = [r["brand"] for r in query("SELECT DISTINCT brand FROM Car ORDER BY brand")]
    years = [r["year"] for r in query(
        "SELECT DISTINCT year FROM Car WHERE year IS NOT NULL ORDER BY year DESC")]

    return render_template("cars/list.html", cars=cars, brands=brands, years=years,
                           brand=brand, year=year, search=search)
