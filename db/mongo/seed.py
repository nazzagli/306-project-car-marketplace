"""Fill the MongoDB `listing_questions` collection with sample data.

Run from the project folder, after the MySQL schema and seed are loaded:
    python db/mongo/seed.py

Listing and user ids are read from MySQL, so every question points to a
listing and users that really exist. Running it again resets the collection.
"""
import os
import random
import sys
from datetime import datetime, timedelta

from bson import ObjectId
from dotenv import load_dotenv

# Make db.py (in the project folder) importable.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
load_dotenv()

from db import get_mongo, query  # noqa: E402

QUESTIONS = [
    ("Is there any accident record (Tramer) for this car?",
     ["There is a small record from 2022, only the rear bumper was changed.",
      "No accident record at all."]),
    ("Has the timing belt been replaced?",
     ["Yes, it was replaced at 90,000 km. I have the invoice."]),
    ("Can I see the car this weekend?",
     ["Sure, Saturday afternoon works for me.",
      "I am also interested, is Sunday possible?"]),
    ("Are the tyres summer or all-season?",
     ["Summer tyres, about 2 years old. Winter tyres are included in the price."]),
    ("Is the price negotiable?",
     ["A little, for a cash payment."]),
    ("Was the car used as a taxi or rental?", []),
    ("Are all services done at the official dealer?",
     ["All services until 60,000 km are done at the dealer, the rest at a private garage."]),
    ("Which panels are painted?",
     ["Only the front left fender, because of a scratch.",
      "Thanks, is the paint original colour?",
      "Yes, the same colour code."]),
    ("Do you accept a trade-in?", []),
    ("Does it have a spare key?",
     ["Yes, both keys are available."]),
]


def main():
    listings = query("SELECT listing_id, seller_id FROM Listing")
    listings.sort(key=lambda r: r["listing_id"])
    user_ids = sorted(r["user_id"] for r in query("SELECT user_id FROM AppUser"))
    if not listings or len(user_ids) < 2:
        sys.exit("MySQL has no listings or users yet. Load db/mysql/seed.sql first.")

    rnd = random.Random(306)  # fixed seed: the same data every time
    now = datetime.now().replace(microsecond=0)
    docs = []

    for i, (question, answers) in enumerate(QUESTIONS):
        listing = listings[i % len(listings)]
        seller = listing["seller_id"]
        asker = rnd.choice([u for u in user_ids if u != seller])
        created = now - timedelta(days=20 - i * 2, hours=rnd.randint(0, 12))

        answer_docs = []
        for j, text in enumerate(answers):
            # The seller answers first, other users may join the discussion.
            user = seller if j % 2 == 0 else asker
            answer_docs.append({
                "_id": ObjectId(),
                "user_id": user,
                "text": text,
                "created_at": created + timedelta(hours=3 * (j + 1)),
            })

        docs.append({
            "listing_id": listing["listing_id"],
            "asker_id": asker,
            "question": question,
            "created_at": created,
            "answers": answer_docs,
            "is_resolved": len(answer_docs) > 0 and i % 3 == 0,
        })

    collection = get_mongo()["listing_questions"]
    collection.drop()
    collection.insert_many(docs)
    collection.create_index("listing_id")
    collection.create_index([("created_at", -1)])
    print(f"Inserted {len(docs)} questions into listing_questions.")


if __name__ == "__main__":
    main()
