"""MongoDB connection helper and collection management."""

from typing import Any

from pymongo import MongoClient
from pymongo.database import Database

from app.config import get_settings

TRANSCRIPTS = "call_transcripts"
EXTRACTIONS = "extracted_details"
DECISIONS = "decision_logs"
COLLECTIONS = (TRANSCRIPTS, EXTRACTIONS, DECISIONS)

_client: MongoClient[dict[str, Any]] | None = None


def get_db() -> Database[dict[str, Any]]:
    """Return the configured MongoDB database handle."""
    global _client
    settings = get_settings()
    if _client is None:
        _client = MongoClient(settings.mongo_url)
    return _client[settings.mongo_db]


def drop_collections() -> None:
    """Drop all agent logging collections in MongoDB."""
    db = get_db()
    for name in COLLECTIONS:
        db.drop_collection(name)
