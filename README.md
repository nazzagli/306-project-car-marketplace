# Secondhand Car Marketplace (Group 75)

CS306 Database Systems project. Web application on top of a MySQL database
(`car_marketplace`) and a MongoDB component.

## Group members

| Name | Page |
|---|---|
| Naz Zağlı | Users |
| Arda Koçulu | Cars, Listing Questions (MongoDB) |
| | Listings |
| Simay Otlaca | Offers & Sales |

## Database Design

We used MySQL to store users, cars, listings, offers, sales and reviews. For the
NoSQL part, we used MongoDB to store questions about car listings.

Each question is stored as a document in the `listing_questions` collection.
It contains the listing ID, user ID, question text, creation date, answers and
whether the question is resolved.

We stored the answers in an array inside each question document because a
question can have multiple answers.

## Implementation

We used Python and Flask to build our web application. We used HTML, CSS and
Bootstrap for the interface.

We connected Flask to MySQL using `mysql-connector-python` and to MongoDB
using `PyMongo`.

Users can add, view, edit and delete records through the website. They can also
search and filter records. For example, when an offer is accepted, a sale is
recorded in MySQL and the listing is removed from active listings.

## Setup

1. Install Python 3, MySQL and MongoDB.
2. Start both database servers.
3. Open the project folder in the terminal and install the required packages.

   ```bash
   pip install -r requirements.txt
   ```

4. Copy `.env.example` as `.env` and enter your database credentials and Flask secret key.
5. Create the MySQL tables and load the sample data using a fresh database.

   ```bash
   mysql -u root -p < db/mysql/schema.sql
   mysql -u root -p < db/mysql/seed.sql
   ```

6. Load the MongoDB sample data.

   ```bash
   python db/mongo/seed.py
   ```

7. Run the application.

   ```bash
   python app.py
   ```

8. Open `http://localhost:5001` in your browser.

## Individual contributions

### Arda Koçulu (Cars and Listing Questions)

I worked on the Cars page and the MongoDB part of the project.

On the Cars page, users can add, view, edit and delete cars. The list can be
filtered by brand and year, and cars can be searched by model or VIN. The VIN
must be exactly 17 characters and the same VIN cannot be added twice. Each car
has a detail page where its inspection reports can be added, edited and deleted.
A car that has a listing cannot be deleted, and a clear message is shown instead.

For MongoDB, I designed the `listing_questions` collection. Users can ask a
question about an active listing, and other users can answer it. The answers
are stored in an array inside the question document. Questions can be searched
by keyword, filtered by listing and status, edited, marked as resolved and
deleted. I also wrote `db/mongo/seed.py`, which loads sample questions using
the listing and user IDs from the MySQL data.

### Simay Otlaca (Offers & Sales)

I worked on the Offers & Sales page. I created a form to make an offer and added
search and filter options to the offers table. Users can accept, reject, withdraw
or delete an offer. When an offer is accepted, a new sale is added to the
`Transactions` table. I also added a form to leave a review and give a rating
after a sale. I made sure that users cannot make offers on their own listings
and that the same listing cannot be sold twice.

I also helped organize the README, collected the test screenshots and checked
that the app worked in a clean environment.
