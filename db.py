"""MongoDB connection, indexes and GridFS file storage for Cyber Fraud Complaint Tracker."""
import os
import gridfs
from pymongo import MongoClient, ASCENDING, DESCENDING

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "cyber_fraud_tracker"

client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
db = client[DB_NAME]
complaints = db["complaints"]   # embedded: scammer, evidence[], statusHistory[]
victims = db["victims"]         # normalized: referenced by victimId
fs = gridfs.GridFS(db)          # GridFS: stores uploaded photos/documents (fs.files + fs.chunks)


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


def save_upload(uploaded_file, complaint_id):
    """Store a Streamlit UploadedFile in GridFS and return the evidence entry for the complaint."""
    data = uploaded_file.getvalue()
    ctype = uploaded_file.type or "application/octet-stream"
    fid = fs.put(data, filename=uploaded_file.name, contentType=ctype, complaintId=complaint_id)
    kind = "photo" if ctype.startswith("image/") else "document"
    return {"type": kind, "filename": uploaded_file.name, "fileId": fid,
            "contentType": ctype, "size": len(data)}


def read_file(file_id):
    return fs.get(file_id).read()
