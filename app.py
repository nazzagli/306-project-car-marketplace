"""Entry point of the web app. Run with: python app.py"""
import os

from dotenv import load_dotenv
from flask import Flask, render_template, request

from db import query

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

# Each member registers their page's blueprint here, for example:
from pages.users import bp as users_bp
app.register_blueprint(users_bp)

from pages.cars import bp as cars_bp
app.register_blueprint(cars_bp)

from pages.questions import bp as questions_bp
app.register_blueprint(questions_bp)

from pages.offers import bp as offers_bp
app.register_blueprint(offers_bp)

from pages.listings import bp as listings_bp
app.register_blueprint(listings_bp)


@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    sort = request.args.get("sort", "newest")
    orders = {"newest": "l.listed_date DESC", "price": "l.asking_price", "mileage": "l.mileage"}
    sql = """
        SELECT l.listing_id, l.vin, l.mileage, l.asking_price, l.listed_date,
               c.brand, c.model, c.year, u.name AS seller,
               (SELECT image_url FROM ListingPhoto p WHERE p.listing_id = l.listing_id
                ORDER BY photo_no LIMIT 1) AS photo
        FROM Listing l JOIN Car c ON c.vin = l.vin
        JOIN AppUser u ON u.user_id = l.seller_id
        WHERE l.status = 'active'
          AND NOT EXISTS (SELECT 1 FROM Transactions t WHERE t.listing_id = l.listing_id)
    """
    params = []
    if search:
        sql += " AND CONCAT_WS(' ', c.brand, c.model, c.year, u.name) LIKE %s"
        params.append(f"%{search}%")
    sql += " ORDER BY " + orders.get(sort, orders["newest"]) + ", l.listing_id DESC"
    return render_template("index.html", listings=query(sql, params), search=search, sort=sort)


if __name__ == "__main__":
    # Port 5000 is taken by AirPlay Receiver on macOS, so we use 5001.
    app.run(debug=True, port=5001)
