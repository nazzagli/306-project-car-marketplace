"""Database connections shared by all pages."""
import os

import mysql.connector
from pymongo import MongoClient


def get_mysql():
    """Open a new MySQL connection. Close it when you are done."""
    return mysql.connector.connect(
        host=os.environ["MYSQL_HOST"],
        port=int(os.environ["MYSQL_PORT"]),
        user=os.environ["MYSQL_USER"],
        password=os.environ["MYSQL_PASSWORD"],
        database=os.environ["MYSQL_DATABASE"],
    )


def query(sql, params=()):
    """Run a SELECT and return the rows as a list of dicts."""
    conn = get_mysql()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=()):
    """Run an INSERT / UPDATE / DELETE and commit it."""
    conn = get_mysql()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


_mongo_client = None


def get_mongo():
    """Return the MongoDB database (connection is created on first use)."""
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=3000)
    return _mongo_client[os.environ["MONGO_DATABASE"]]
