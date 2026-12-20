"""Entry point of the web app. Run with: python app.py"""
import os

from dotenv import load_dotenv
from flask import Flask, render_template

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

from pages.listings import bp as listings_bp
app.register_blueprint(listings_bp)

from pages.offers import bp as offers_bp
app.register_blueprint(offers_bp)


@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    # Port 5000 is taken by AirPlay Receiver on macOS, so we use 5001.
    app.run(debug=True, port=5001)
