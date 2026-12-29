"""Coups théoriques : API Lichess (parties de maîtres), avec le répertoire local en secours."""

import logging
import time

import httpx

from app.config import settings
from app.services import store
from app.services.errors import ExternalServiceError
from app.services.opening_book import get_book
from app.services.position import parse_fen

logger = logging.getLogger(__name__)

# Lichess demande d'attendre une minute entière après une réponse 429.
RATE_LIMIT_PAUSE = 60
_blocked_until = 0.0


def _query_lichess(fen: str, top: int) -> dict:
    global _blocked_until
    if time.monotonic() < _blocked_until:
        raise ExternalServiceError("Lichess : limite de requêtes atteinte, pause d'une minute.")
    headers = (
        {"Authorization": f"Bearer {settings.lichess_token}"} if settings.lichess_token else {}
    )
    params = {"fen": fen, "moves": top, "topGames": 3, "recentGames": 0}
    try:
        response = httpx.get(
            settings.lichess_url, params=params, headers=headers, timeout=settings.lichess_timeout
        )
        response.raise_for_status()
        return response.json()
    except httpx.TimeoutException as exc:
        raise ExternalServiceError("Lichess ne répond pas (délai dépassé).") from exc
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        if status == 429:
            _blocked_until = time.monotonic() + RATE_LIMIT_PAUSE
            raise ExternalServiceError("Lichess : limite de requêtes atteinte.") from exc
        if status == 401:
            raise ExternalServiceError("Lichess : jeton LICHESS_TOKEN absent ou refusé.") from exc
        raise ExternalServiceError(f"Lichess a répondu {status}.") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ExternalServiceError("Lichess est injoignable.") from exc


def _format_move(move: dict) -> dict:
    games = move["white"] + move["draws"] + move["black"]

    def percent(count: int) -> float:
        return round(100 * count / games, 1) if games else 0.0

    return {
        "san": move["san"],
        "uci": move["uci"],
        "games": games,
        "white_pct": percent(move["white"]),
        "draw_pct": percent(move["draws"]),
        "black_pct": percent(move["black"]),
    }


def _format_game(game: dict) -> dict:
    return {
        "white": game["white"]["name"],
        "black": game["black"]["name"],
        "year": game.get("year"),
        "winner": game.get("winner"),
        "url": f"https://lichess.org/{game['id']}",
    }


def get_theory_moves(fen: str, top: int = 5) -> dict:
    """Coups théoriques depuis une position.

    `source` vaut « lichess » ou « repertoire_local ». Dans le second cas, `warning` explique
    pourquoi Lichess n'a pas été utilisé et les statistiques de parties sont absentes.
    """
    board = parse_fen(fen)
    # Les compteurs de coups ne changent pas la théorie : on les retire de la clé de cache.
    key = f"lichess:{board.epd()}:{top}"
    if (cached := store.get_cached(key)) is not None:
        return cached

    book = get_book()
    try:
        data = _query_lichess(board.fen(), top)
    except ExternalServiceError as exc:
        logger.warning("Repli sur le répertoire local : %s", exc)
        moves = [
            {"san": m["san"], "uci": m["uci"], "games": None} for m in book.moves_from(board, top)
        ]
        return {
            "opening": book.name_of(board),
            "moves": moves,
            "games": [],
            "in_theory": bool(moves),
            "source": "repertoire_local",
            "warning": f"{exc} Coups issus du répertoire local, sans statistiques.",
        }

    moves = [_format_move(m) for m in data.get("moves", [])]
    moves = [m for m in moves if m["games"] >= settings.theory_min_games]
    result = {
        "opening": data.get("opening") or book.name_of(board),
        "moves": moves,
        "games": [_format_game(g) for g in data.get("topGames", [])],
        "in_theory": bool(moves),
        "source": "lichess",
        "warning": None,
    }
    store.set_cached(key, result)
    return result
