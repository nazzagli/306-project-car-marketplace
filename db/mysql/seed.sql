-- =====================================================================
-- CS306 Group 75 - sample data for car_marketplace (Package C)
--
-- Run after the schema:
--     mysql -u root -p < db/mysql/schema.sql
--     mysql -u root -p < db/mysql/seed.sql
-- It can be run again: it empties every table first, then fills them.
--
-- The schema has no AUTO_INCREMENT, so every id is written here and the
-- pages give new rows MAX(id) + 1.
--
-- Business rules that the tables do not enforce but this data follows:
--   * Nobody makes an offer on their own listing.
--   * Every sale points to an 'accepted' offer of the same listing.
--   * A listing is sold at most once; sold listings are 'removed'.
--   * Only Individual users have favorite lists.
--   * A car has at most one 'active' listing at a time.
--
-- Listings 1-10 are active and 11-14 are removed, so db/mongo/seed.py
-- (which puts its questions on the first 10 listings) only uses
-- active listings.
--
-- Contents: 12 users (7 individuals, 5 dealerships), 13 cars,
-- 8 inspection reports, 14 listings, 32 photos, 4 favorite lists,
-- 15 offers (every status), 3 sales, 2 reviews.
-- =====================================================================

USE car_marketplace;
SET NAMES utf8mb4;

-- ---------- Clean up (children before parents) ----------
SET FOREIGN_KEY_CHECKS = 0;
DELETE FROM Review;
DELETE FROM Transactions;
DELETE FROM Offer;
DELETE FROM ContainsRelation;
DELETE FROM FavoriteList;
DELETE FROM ListingPhoto;
DELETE FROM Listing;
DELETE FROM InspectionReport;
DELETE FROM Car;
DELETE FROM Individual;
DELETE FROM Dealership;
DELETE FROM AppUser;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------- AppUser ----------
INSERT INTO AppUser (user_id, name, email) VALUES
 (1,  'Ahmet Yılmaz',       'ahmet.yilmaz@example.com'),
 (2,  'Elif Demir',         'elif.demir@example.com'),
 (3,  'Mehmet Kaya',        'mehmet.kaya@example.com'),
 (4,  'Zeynep Çelik',       'zeynep.celik@example.com'),
 (5,  'Can Öztürk',         'can.ozturk@example.com'),
 (6,  'Ayşe Arslan',        'ayse.arslan@example.com'),
 (7,  'Burak Şahin',        'burak.sahin@example.com'),
 (8,  'Yıldız Otomotiv',    'info@yildizotomotiv.com'),
 (9,  'Anadolu Oto Galeri', 'sales@anadoluoto.com'),
 (10, 'Kuzey Motors',       'contact@kuzeymotors.com'),
 (11, 'Ege Premium Cars',   'info@egepremium.com'),
 (12, 'Boğaziçi Otomotiv',  'support@bogaziciotomotiv.com');

-- ---------- ISA subtables (disjoint and covering) ----------
INSERT INTO Individual (user_id, national_id) VALUES
 (1, '10000000146'),
 (2, '23456789012'),
 (3, '34567890124'),
 (4, '45678901236'),
 (5, '56789012348'),
 (6, '67890123450'),
 (7, '78901234562');

INSERT INTO Dealership (user_id, company_name, tax_number) VALUES
 (8,  'Yıldız Otomotiv Ltd. Şti.',   '1234567890'),
 (9,  'Anadolu Oto Galeri A.Ş.',     '2345678901'),
 (10, 'Kuzey Motors Otomotiv A.Ş.',  '3456789012'),
 (11, 'Ege Premium Cars Ltd. Şti.',  '4567890123'),
 (12, 'Boğaziçi Otomotiv Tic. A.Ş.', '5678901234');

-- ---------- Car (VIN: 17 characters, no I, O or Q) ----------
INSERT INTO Car (vin, brand, model, year) VALUES
 ('WVWZZZAUZLW123456', 'Volkswagen',    'Golf',    2020),
 ('VF1RFB00X65432178', 'Renault',       'Clio',    2019),
 ('NMTBZ3BE00R112233', 'Toyota',        'Corolla', 2021),
 ('WBA8E9C50GK445566', 'BMW',           '320i',    2016),
 ('WDD2050041R778899', 'Mercedes-Benz', 'C200',    2018),
 ('ZFA35600006K22334', 'Fiat',          'Egea',    2022),
 ('VF3LCYHZPKS556677', 'Peugeot',       '3008',    2019),
 ('NLHB851CBLZ889900', 'Hyundai',       'i20',     2020),
 ('SHHFK7H50KU101112', 'Honda',         'Civic',   2019),
 ('WAUZZZ8V5JA131415', 'Audi',          'A3',      2018),
 ('VF1RJA00268161718', 'Renault',       'Megane',  2023),
 ('TMBJJ7NE8K0192021', 'Skoda',         'Octavia', 2019),
 -- Never listed: can be used to demo deleting a car.
 ('WF0XXXGCDXKD22232', 'Ford',          'Focus',   2017);

-- ---------- InspectionReport ----------
INSERT INTO InspectionReport (report_id, inspection_date, result, vin) VALUES
 (1, '2026-09-28', 'No accident record. Local paint on the rear left fender.',    'WVWZZZAUZLW123456'),
 (2, '2026-10-15', 'No damage, original paint. Engine and gearbox tests clean.',  'NMTBZ3BE00R112233'),
 (3, '2026-08-10', 'Front bumper replaced, bonnet painted. 18,500 TL record.',    'WBA8E9C50GK445566'),
 (4, '2026-11-28', 'After sale check: new timing kit and new brake pads.',        'WBA8E9C50GK445566'),
 (5, '2026-10-25', 'Right front door painted. Suspension in good condition.',     'WDD2050041R778899'),
 (6, '2026-11-05', 'No damage. Tyres at 70% tread.',                             'VF3LCYHZPKS556677'),
 (7, '2026-11-12', '2 painted panels, nothing replaced. A/C gas needs a refill.', 'SHHFK7H50KU101112'),
 (8, '2026-11-20', 'Still under warranty. No defects found.',                     'VF1RJA00268161718');

-- ---------- Listing ----------
-- 1-10 active.  11, 12, 13 sold.  14 taken down by the seller (not sold).
-- 9:  the BMW sold in listing 11 is listed again by the dealer who bought it.
-- 10: the Skoda of listing 14 is listed again at a lower price.
INSERT INTO Listing (listing_id, asking_price, status, listed_date, mileage, vin, seller_id) VALUES
 (1,  1150000, 'active',  '2026-10-05',  42000, 'WVWZZZAUZLW123456', 8),
 (2,   690000, 'active',  '2026-10-12',  78000, 'VF1RFB00X65432178', 1),
 (3,  1240000, 'active',  '2026-10-20',  35000, 'NMTBZ3BE00R112233', 9),
 (4,  1890000, 'active',  '2026-11-01',  68000, 'WDD2050041R778899', 10),
 (5,  1560000, 'active',  '2026-11-08',  54000, 'VF3LCYHZPKS556677', 11),
 (6,   640000, 'active',  '2026-11-10',  61000, 'NLHB851CBLZ889900', 4),
 (7,  1120000, 'active',  '2026-11-15',  47000, 'SHHFK7H50KU101112', 12),
 (8,  1050000, 'active',  '2026-11-25',   9000, 'VF1RJA00268161718', 9),
 (9,  1520000, 'active',  '2026-12-01', 123500, 'WBA8E9C50GK445566', 9),
 (10,  890000, 'active',  '2026-12-05', 103000, 'TMBJJ7NE8K0192021', 5),
 (11, 1450000, 'removed', '2026-08-14', 121000, 'WBA8E9C50GK445566', 3),
 (12,  820000, 'removed', '2026-09-03',  25000, 'ZFA35600006K22334', 2),
 (13, 1380000, 'removed', '2026-07-22',  88000, 'WAUZZZ8V5JA131415', 8),
 (14,  930000, 'removed', '2026-09-18', 102000, 'TMBJJ7NE8K0192021', 5);

-- ---------- ListingPhoto (weak entity; photo_no starts at 1 in each listing) ----------
INSERT INTO ListingPhoto (photo_no, image_url, listing_id) VALUES
 (1, 'https://loremflickr.com/800/500/volkswagen,golf?lock=101', 1),
 (2, 'https://loremflickr.com/800/500/volkswagen,golf?lock=102', 1),
 (3, 'https://loremflickr.com/800/500/car,interior?lock=103',    1),
 (1, 'https://loremflickr.com/800/500/renault,clio?lock=201',    2),
 (2, 'https://loremflickr.com/800/500/renault,clio?lock=202',    2),
 (1, 'https://loremflickr.com/800/500/toyota,corolla?lock=301',  3),
 (2, 'https://loremflickr.com/800/500/toyota,corolla?lock=302',  3),
 (3, 'https://loremflickr.com/800/500/car,interior?lock=303',    3),
 (1, 'https://loremflickr.com/800/500/mercedes?lock=401',        4),
 (2, 'https://loremflickr.com/800/500/mercedes?lock=402',        4),
 (3, 'https://loremflickr.com/800/500/mercedes?lock=403',        4),
 (4, 'https://loremflickr.com/800/500/car,interior?lock=404',    4),
 (1, 'https://loremflickr.com/800/500/peugeot?lock=501',         5),
 (2, 'https://loremflickr.com/800/500/peugeot?lock=502',         5),
 (3, 'https://loremflickr.com/800/500/suv?lock=503',             5),
 (1, 'https://loremflickr.com/800/500/hyundai?lock=601',         6),
 (2, 'https://loremflickr.com/800/500/hyundai?lock=602',         6),
 (1, 'https://loremflickr.com/800/500/honda,civic?lock=701',     7),
 (2, 'https://loremflickr.com/800/500/honda,civic?lock=702',     7),
 (1, 'https://loremflickr.com/800/500/renault?lock=801',         8),
 (2, 'https://loremflickr.com/800/500/renault?lock=802',         8),
 (3, 'https://loremflickr.com/800/500/car,interior?lock=803',    8),
 (1, 'https://loremflickr.com/800/500/bmw?lock=901',             9),
 (2, 'https://loremflickr.com/800/500/bmw?lock=902',             9),
 (1, 'https://loremflickr.com/800/500/skoda?lock=1001',          10),
 (2, 'https://loremflickr.com/800/500/skoda?lock=1002',          10),
 (1, 'https://loremflickr.com/800/500/bmw?lock=1101',            11),
 (2, 'https://loremflickr.com/800/500/bmw?lock=1102',            11),
 (1, 'https://loremflickr.com/800/500/fiat?lock=1201',           12),
 (1, 'https://loremflickr.com/800/500/audi?lock=1301',           13),
 (2, 'https://loremflickr.com/800/500/audi?lock=1302',           13),
 (1, 'https://loremflickr.com/800/500/skoda?lock=1401',          14);

-- ---------- FavoriteList (Individuals only) and ContainsRelation ----------
INSERT INTO FavoriteList (list_id, list_name, user_id) VALUES
 (1, 'Family car options', 1),
 (2, 'Budget friendly',    2),
 (3, 'Dream cars',         4),
 (4, 'SUVs and sedans',    5);

INSERT INTO ContainsRelation (list_id, listing_id, added_date) VALUES
 (1, 3,  '2026-10-22'),
 (1, 7,  '2026-11-16'),
 (1, 8,  '2026-11-26'),
 (2, 2,  '2026-10-14'),
 (2, 6,  '2026-11-11'),
 (2, 10, '2026-12-06'),
 (3, 4,  '2026-11-03'),
 (3, 9,  '2026-12-02'),
 (4, 5,  '2026-11-09'),
 (4, 4,  '2026-11-04');

-- ---------- Offer (every status) ----------
INSERT INTO Offer (offer_id, amount, status, offer_date, listing_id, buyer_id) VALUES
 (1,  1400000, 'accepted',  '2026-08-20', 11, 9),
 (2,  1350000, 'rejected',  '2026-08-18', 11, 5),
 (3,   800000, 'accepted',  '2026-09-10', 12, 6),
 (4,  1330000, 'accepted',  '2026-07-30', 13, 2),
 (5,  1250000, 'rejected',  '2026-07-26', 13, 7),
 (6,  1100000, 'pending',   '2026-11-20', 1,  2),
 (7,  1080000, 'rejected',  '2026-11-18', 1,  4),
 (8,  1200000, 'pending',   '2026-11-22', 3,  5),
 (9,  1800000, 'withdrawn', '2026-11-05', 4,  1),
 (10, 1850000, 'pending',   '2026-12-02', 4,  7),
 (11, 1500000, 'pending',   '2026-12-03', 5,  3),
 (12,  600000, 'rejected',  '2026-11-14', 6,  6),
 (13, 1100000, 'pending',   '2026-12-10', 7,  4),
 (14,  670000, 'withdrawn', '2026-10-20', 2,  7),
 (15,  900000, 'rejected',  '2026-09-25', 14, 1);

-- ---------- Transactions (accepted offer, same listing as the offer) ----------
INSERT INTO Transactions (transaction_id, sale_date, offer_id, listing_id) VALUES
 (1, '2026-08-25', 1, 11),
 (2, '2026-09-14', 3, 12),
 (3, '2026-08-02', 4, 13);

-- ---------- Review (at most one per sale) ----------
-- Sale 3 has no review on purpose, so a review can be added in the demo.
INSERT INTO Review (review_id, rating, comment, transaction_id) VALUES
 (1, 5, 'Very helpful seller, the car was exactly as described.', 1),
 (2, 4, 'Smooth purchase, delivery was one day late.',            2);
