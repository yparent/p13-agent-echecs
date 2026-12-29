"""Évaluation d'une position par Stockfish."""

import chess.engine

from app.config import settings
from app.services.errors import ExternalServiceError
from app.services.position import parse_fen


def evaluate_position(fen: str, depth: int | None = None) -> dict:
    """Évaluation du point de vue des blancs : positif = avantage blanc."""
    board = parse_fen(fen)
    if board.is_game_over():
        return {
            "centipawns": None,
            "mate_in": None,
            "best_move": None,
            "best_move_uci": None,
            "principal_variation": "",
            "depth": 0,
            "game_over": board.result(),
        }
    limit = chess.engine.Limit(
        depth=depth or settings.stockfish_depth, time=settings.stockfish_time
    )
    try:
        with chess.engine.SimpleEngine.popen_uci(settings.stockfish_path, timeout=10) as engine:
            info = engine.analyse(board, limit)
    except (OSError, TimeoutError, chess.engine.EngineError) as exc:
        raise ExternalServiceError("Stockfish est indisponible.") from exc

    score = info["score"].white()
    line = info.get("pv", [])[:6]
    return {
        "centipawns": score.score(),
        "mate_in": score.mate(),
        "best_move": board.san(line[0]) if line else None,
        "best_move_uci": line[0].uci() if line else None,
        "principal_variation": board.variation_san(line) if line else "",
        "depth": info.get("depth", 0),
        "game_over": None,
    }
