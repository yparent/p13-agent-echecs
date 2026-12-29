"""MongoDB : cache des appels externes et historique des analyses.

Une panne de MongoDB ne doit jamais bloquer une analyse : le cache est alors ignoré.
"""

import logging
from datetime import UTC, datetime, timedelta
from functools import lru_cache

from pymongo import DESCENDING, MongoClient
from pymongo.errors import PyMongoError

from app.config import settings

logger = logging.getLogger(__name__)


@lru_cache
def _database():
    client = MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=1500)
    return client[settings.mongo_db]


def get_cached(key: str):
    oldest = datetime.now(UTC) - timedelta(hours=settings.cache_hours)
    try:
        doc = _database().cache.find_one({"_id": key, "at": {"$gt": oldest}})
    except PyMongoError as exc:
        logger.warning("Cache MongoDB illisible : %s", exc)
        return None
    return doc["value"] if doc else None


def set_cached(key: str, value) -> None:
    try:
        _database().cache.replace_one(
            {"_id": key}, {"value": value, "at": datetime.now(UTC)}, upsert=True
        )
    except PyMongoError as exc:
        logger.warning("Cache MongoDB non écrit : %s", exc)


def save_analysis(record: dict) -> None:
    try:
        _database().history.insert_one({**record, "at": datetime.now(UTC)})
    except PyMongoError as exc:
        logger.warning("Historique MongoDB non écrit : %s", exc)


def recent_analyses(limit: int) -> list[dict]:
    fields = {"_id": 0, "fen": 1, "question": 1, "opening": 1, "in_theory": 1, "answer": 1, "at": 1}
    try:
        cursor = _database().history.find({}, fields).sort("at", DESCENDING).limit(limit)
        return list(cursor)
    except PyMongoError as exc:
        logger.warning("Historique MongoDB illisible : %s", exc)
        return []


def is_alive() -> bool:
    try:
        _database().command("ping")
    except PyMongoError:
        return False
    return True
