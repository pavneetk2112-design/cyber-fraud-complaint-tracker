"""MongoDB connection + index setup for Cyber Fraud Complaint Tracker."""
import os
from pymongo import MongoClient, ASCENDING, DESCENDING

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "cyber_fraud_tracker"

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
db = client[DB_NAME]
complaints = db["complaints"]   # embedded: scammer, evidence[], statusHistory[]
victims = db["victims"]         # normalized: referenced by victimId


def is_connected():
    try:
        client.admin.command("ping")
        return True
    except Exception:
        return False


def ensure_indexes():
    complaints.create_index([("complaintNo", ASCENDING)], unique=True)
    complaints.create_index([("scammer.phone", ASCENDING)])
    complaints.create_index([("scamType", ASCENDING), ("date", DESCENDING)])
    victims.create_index([("phone", ASCENDING)], unique=True)
