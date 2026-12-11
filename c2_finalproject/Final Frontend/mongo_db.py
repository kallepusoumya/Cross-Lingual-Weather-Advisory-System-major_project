"""
MongoDB persistence layer for Cross-Lingual Climatological Advisory system.
Connects to MongoDB on localhost:27017 with transparent local persistence fallback
when the local daemon is offline.
"""

import hashlib
import json
import os
from datetime import datetime, timezone

import mongomock
from pymongo import MongoClient
from pymongo.errors import PyMongoError


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = "climate_advisory_db"
USERS_COLLECTION = "advisory_personnel"
LOGS_COLLECTION = "advisory_predictions"
LOCAL_STORE_PATH = os.path.join(BASE_DIR, "mongo_storage", "climate_advisory_db.json")


class PersistentMongoStore:
    """Manages MongoDB client connection and local snapshot persistence."""

    def __init__(self, uri=None, db_name=DB_NAME):
        self.uri = uri or os.environ.get("MONGODB_URI", "mongodb://localhost:27017/")
        self.db_name = db_name
        self.mode = "mongodb"
        self.client = None
        self.db = None
        self._connect()

    def _connect(self):
        try:
            client = MongoClient(self.uri, serverSelectionTimeoutMS=1500)
            client.admin.command("ping")
            self.client = client
            self.db = client[self.db_name]
            self.mode = "mongodb"
        except Exception:
            self.client = mongomock.MongoClient()
            self.db = self.client[self.db_name]
            self.mode = "mongomock_local"
            self._load_snapshot()

    def _load_snapshot(self):
        if not os.path.exists(LOCAL_STORE_PATH):
            return
        try:
            with open(LOCAL_STORE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            for coll_name, docs in data.items():
                if docs:
                    coll = self.db[coll_name]
                    if coll.count_documents({}) == 0:
                        coll.insert_many(docs)
        except Exception:
            pass

    def _save_snapshot(self):
        if self.mode != "mongomock_local":
            return
        os.makedirs(os.path.dirname(LOCAL_STORE_PATH), exist_ok=True)
        snapshot = {}
        for coll_name in [USERS_COLLECTION, LOGS_COLLECTION]:
            docs = []
            for doc in self.db[coll_name].find({}):
                clean_doc = {k: (str(v) if k == "_id" else v) for k, v in doc.items()}
                docs.append(clean_doc)
            snapshot[coll_name] = docs
        with open(LOCAL_STORE_PATH, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2, ensure_ascii=False)

    @staticmethod
    def hash_password(password):
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def register_user(self, user_doc):
        """Insert a new climatology personnel document into MongoDB."""
        users = self.db[USERS_COLLECTION]
        username = user_doc["username"].strip()
        email = user_doc["email"].strip().lower()

        if users.find_one({"username": username}):
            return False, "Account username already exists in MongoDB."
        if users.find_one({"email": email}):
            return False, "Email address is already registered in MongoDB."

        record = {
            "full_name": user_doc["full_name"].strip(),
            "username": username,
            "email": email,
            "station_region": user_doc["station_region"].strip(),
            "preferred_language": user_doc["preferred_language"].strip(),
            "agency": user_doc["agency"].strip(),
            "role": user_doc["role"].strip(),
            "password": self.hash_password(user_doc["password"]),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            users.insert_one(record)
            self._save_snapshot()
            return True, f"{user_doc['role']} registered in MongoDB ({self.mode})."
        except PyMongoError as exc:
            return False, f"MongoDB write error: {exc}"

    def authenticate_user(self, username, station_region, preferred_language, password, role):
        """Verify personnel credentials against MongoDB."""
        users = self.db[USERS_COLLECTION]
        doc = users.find_one({"username": username.strip(), "role": role})
        if not doc:
            return False, None, f"{role} account not found in MongoDB."

        if doc.get("password") != self.hash_password(password):
            return False, None, "Invalid password."

        if doc.get("station_region") != station_region.strip():
            return False, None, "Selected Meteorological Station / Region does not match account record."

        if doc.get("preferred_language") != preferred_language.strip():
            return False, None, "Selected Advisory Language does not match account record."

        return True, doc, "Authentication successful."

    def log_prediction(self, username, mode, input_summary, event_type, severity, language="English"):
        """Store prediction audit record in MongoDB."""
        try:
            self.db[LOGS_COLLECTION].insert_one({
                "username": username,
                "prediction_mode": mode,
                "input_summary": str(input_summary)[:300],
                "weather_event_type": event_type,
                "severity": severity,
                "language": language,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            self._save_snapshot()
        except Exception:
            pass

    def get_collection_stats(self):
        """Return record counts from MongoDB collections."""
        return {
            "mode": self.mode,
            "personnel_count": self.db[USERS_COLLECTION].count_documents({}),
            "prediction_logs_count": self.db[LOGS_COLLECTION].count_documents({}),
        }
