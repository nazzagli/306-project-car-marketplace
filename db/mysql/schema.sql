CREATE DATABASE IF NOT EXISTS car_marketplace;
USE car_marketplace;

CREATE TABLE AppUser (
  user_id INT PRIMARY KEY,
  name    VARCHAR(50) NOT NULL,
  email   VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE Individual (
  user_id     INT PRIMARY KEY,
  national_id CHAR(11) NOT NULL UNIQUE,
  FOREIGN KEY (user_id) REFERENCES AppUser(user_id) ON DELETE CASCADE
);

CREATE TABLE Dealership (
  user_id      INT PRIMARY KEY,
  company_name VARCHAR(100) NOT NULL,
  tax_number   VARCHAR(20) NOT NULL UNIQUE,
  FOREIGN KEY (user_id) REFERENCES AppUser(user_id) ON DELETE CASCADE
);

CREATE TABLE Car (
  vin   CHAR(17) PRIMARY KEY,
  brand VARCHAR(30) NOT NULL,
  model VARCHAR(30) NOT NULL,
  year  INT
);

CREATE TABLE InspectionReport (
  report_id       INT PRIMARY KEY,
  inspection_date DATE NOT NULL,
  result          VARCHAR(100),
  vin             CHAR(17) NOT NULL,
  FOREIGN KEY (vin) REFERENCES Car(vin)
);

CREATE TABLE Listing (
  listing_id   INT PRIMARY KEY,
  asking_price INT NOT NULL,
  status       VARCHAR(10) NOT NULL,
  listed_date  DATE NOT NULL,
  mileage      INT,
  vin          CHAR(17) NOT NULL,
  seller_id    INT NOT NULL,
  FOREIGN KEY (vin) REFERENCES Car(vin),
  FOREIGN KEY (seller_id) REFERENCES AppUser(user_id),
  CHECK (status = 'active' OR status = 'removed')
);

CREATE TABLE ListingPhoto (
  photo_no   INT,
  image_url  VARCHAR(200) NOT NULL,
  listing_id INT NOT NULL,
  PRIMARY KEY (listing_id, photo_no),
  FOREIGN KEY (listing_id) REFERENCES Listing(listing_id) ON DELETE CASCADE
);

CREATE TABLE FavoriteList (
  list_id   INT PRIMARY KEY,
  list_name VARCHAR(50) NOT NULL,
  user_id   INT NOT NULL,
  FOREIGN KEY (user_id) REFERENCES Individual(user_id)
);

CREATE TABLE ContainsRelation (
  list_id    INT,
  listing_id INT,
  added_date DATE NOT NULL,
  PRIMARY KEY (list_id, listing_id),
  FOREIGN KEY (list_id) REFERENCES FavoriteList(list_id) ON DELETE CASCADE,
  FOREIGN KEY (listing_id) REFERENCES Listing(listing_id) ON DELETE CASCADE
);

CREATE TABLE Offer (
  offer_id   INT PRIMARY KEY,
  amount     INT NOT NULL,
  status     VARCHAR(10) NOT NULL,
  offer_date DATE NOT NULL,
  listing_id INT NOT NULL,
  buyer_id   INT NOT NULL,
  FOREIGN KEY (listing_id) REFERENCES Listing(listing_id),
  FOREIGN KEY (buyer_id) REFERENCES AppUser(user_id),
  CHECK (status = 'pending' OR status = 'accepted'
         OR status = 'rejected' OR status = 'withdrawn')
);

CREATE TABLE Transactions (
  transaction_id INT PRIMARY KEY,
  sale_date      DATE NOT NULL,
  offer_id       INT NOT NULL UNIQUE,
  listing_id     INT NOT NULL UNIQUE,
  FOREIGN KEY (offer_id) REFERENCES Offer(offer_id),
  FOREIGN KEY (listing_id) REFERENCES Listing(listing_id)
);

CREATE TABLE Review (
  review_id      INT PRIMARY KEY,
  rating         INT NOT NULL,
  comment        VARCHAR(200),
  transaction_id INT NOT NULL UNIQUE,
  FOREIGN KEY (transaction_id) REFERENCES Transactions(transaction_id),
  CHECK (rating >= 1 AND rating <= 5)
);
