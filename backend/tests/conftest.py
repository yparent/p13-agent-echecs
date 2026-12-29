"""Les tests n'appellent aucun service réel : ni Lichess, ni YouTube, ni Milvus, ni MongoDB."""

import pytest

from app.config import settings
from app.services import lichess, store

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
SPANISH = "r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"
OFF_BOOK = "rnbqkbnr/1ppppppp/8/p7/7P/7R/PPPPPPP1/RNBQKBN1 b Qkq - 1 2"

SPANISH_REPLY = {
    "opening": {"eco": "C60", "name": "Ruy Lopez"},
    "moves": [
        {"san": "a6", "uci": "a7a6", "white": 300, "draws": 500, "black": 200},
        {"san": "Nge7", "uci": "g8e7", "white": 1, "draws": 1, "black": 0},
    ],
    "topGames": [
        {"id": "abc", "white": {"name": "A"}, "black": {"name": "B"}, "year": 2020, "winner": None}
    ],
}


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    """Cache en mémoire, aucune clé, aucun LLM."""
    cache, history = {}, []
    monkeypatch.setattr(store, "get_cached", cache.get)
    monkeypatch.setattr(store, "set_cached", cache.__setitem__)
    monkeypatch.setattr(store, "save_analysis", history.append)
    monkeypatch.setattr(store, "recent_analyses", lambda limit: history[-limit:])
    monkeypatch.setattr(lichess, "_blocked_until", 0.0)
    for key in ("llm_model", "youtube_api_key", "lichess_token"):
        monkeypatch.setattr(settings, key, "")
    return cache
