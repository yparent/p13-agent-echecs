"""Validation des FEN et outils communs sur les positions."""

import chess

from app.services.errors import InvalidPositionError


def parse_fen(fen: str) -> chess.Board:
    try:
        board = chess.Board(fen.strip())
    except ValueError as exc:
        raise InvalidPositionError(f"FEN invalide : {exc}") from exc
    if not board.is_valid():
        raise InvalidPositionError("FEN invalide : cette position est illégale aux échecs.")
    return board


def replay(moves: list[str]) -> list[chess.Board]:
    """Rejoue une liste de coups UCI depuis la position initiale, position initiale comprise."""
    board = chess.Board()
    boards = [board.copy(stack=False)]
    for uci in moves:
        try:
            board.push_uci(uci)
        except ValueError as exc:
            raise InvalidPositionError(f"Coup illégal dans l'historique : {uci}") from exc
        boards.append(board.copy(stack=False))
    return boards
