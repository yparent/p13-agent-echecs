"""Outils que le LLM peut appeler pour répondre à une question libre.

Le LLM choisit un outil en lisant sa docstring. Une erreur est renvoyée sous forme de texte,
pour qu'il puisse la signaler au joueur au lieu d'interrompre l'analyse.
"""

from collections.abc import Callable

from langchain_core.tools import tool

from app.agent.coach import describe_evaluation, localize_moves
from app.services import engine, lichess, rag, youtube
from app.services.errors import ExternalServiceError, InvalidPositionError


def _safe(call: Callable, *args, **kwargs):
    try:
        return localize_moves(call(*args, **kwargs))
    except (ExternalServiceError, InvalidPositionError) as exc:
        return {"error": str(exc)}


@tool
def get_theory_moves(fen: str) -> dict:
    """Coups théoriques joués par les maîtres depuis une position FEN, avec leurs statistiques."""
    return _safe(lichess.get_theory_moves, fen)


@tool
def evaluate_position(fen: str) -> dict:
    """Évaluation Stockfish d'une position FEN : centipawns (positif = avantage blanc), meilleur
    coup et suite principale. À utiliser pour juger un coup précis ou une position hors théorie."""
    result = _safe(engine.evaluate_position, fen)
    if "error" not in result:
        result["jugement"] = describe_evaluation(result)
    return result


@tool
def search_opening_knowledge(query: str) -> list | dict:
    """Recherche dans les articles sur les ouvertures : idées, plans, pièges, histoire."""
    return _safe(rag.search, query, k=4)


@tool
def search_opening_videos(opening: str) -> list | dict:
    """Vidéos YouTube pédagogiques sur une ouverture, donnée par son nom anglais."""
    return _safe(youtube.search_videos, opening)


TOOLS = [get_theory_moves, evaluate_position, search_opening_knowledge, search_opening_videos]
