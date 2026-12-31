# Secondhand Car Marketplace (Group 75)

CS306 Database Systems project. Web application on top of a MySQL database
(`car_marketplace`) and a MongoDB component.

## Group members

| Name | Page |
|---|---|
| Naz Zağlı | Users |
| Arda Koçulu | Cars, Listing Questions (MongoDB) |
| Yiğit Turan | Listings |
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

## Testing the application

After setting up the project, you can try these steps to check if everything
works as expected.

- **Users**\
  Go to the Users page and select **Dealership** from the filter. After clicking
  **Search**, you should see 5 dealerships out of 12 users.
- **Listings**\
  Open the Listings page and leave the filters empty. Under **Sort by**, select
  **Newest first** and click **Search**. The first listing should be the
  Skoda Octavia (5 December 2026). Switch to **Oldest first** and click **Search**
  again. The Audi A3 (22 July 2026) should now appear first.
- **Offers & Sales**\
  Go to the Offers & Sales page and select **Accepted** from the status filter.
  Click **Search**. You should see 3 accepted offers out of 15.

## Individual contributions

### Naz Zağlı (Users)

I set up the project: the Flask app, the shared database helpers in `db.py`,
the base template with the menu, `requirements.txt` and `.env.example`. I also
added our Phase 2 MySQL schema to the project, so everyone built their page on
the same structure.

I worked on the Users page. Users can see all users, add a new user, edit a
user's name and email, and delete a user. The page shows an error if the email
is already used by someone else, and it does not delete a user who still has
listings, offers or favorites.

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

### Yiğit Turan (Listings)

I worked on the Listings page. Users can create, edit and delete listings, and
search them and filter them by brand, status and price range. Each listing has
a detail page with the seller's information and the listing's photos, where
users can add and delete photos. I made sure that a car cannot have two active
listings at the same time, that a sold listing cannot become active again and
that the price, mileage and listing date are valid. A listing that has offers
or a sale cannot be deleted. When a listing is deleted, its photos are deleted
too, and its questions are removed from MongoDB.

I also wrote `db/mysql/seed.sql`, the sample data for all MySQL tables. It can
be run again at any time to reset the data.

### Simay Otlaca (Offers & Sales)

I worked on the Offers & Sales page. I created a form to make an offer and added
search and filter options to the offers table. Users can accept, reject, withdraw
or delete an offer. When an offer is accepted, a new sale is added to the
`Transactions` table. I also added a form to leave a review and give a rating
after a sale. I made sure that users cannot make offers on their own listings
and that the same listing cannot be sold twice.

I also helped organize the README, collected the test screenshots and checked
that the app worked in a clean environment.
