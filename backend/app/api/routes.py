"""Routes HTTP. Aucune logique métier ici : chaque route appelle un service."""

from fastapi import APIRouter, Query

from app.agent.graph import agent_graph, analyze
from app.api.schemas import AnalyzeRequest
from app.config import settings
from app.services import engine, lichess, rag, store, youtube

router = APIRouter(prefix="/api/v1")


@router.get("/healthcheck", tags=["exploitation"])
def healthcheck() -> dict:
    return {"status": "ok"}


@router.get("/status", tags=["exploitation"])
def status() -> dict:
    """État des dépendances et des clés, sans jamais afficher leur valeur."""
    try:
        chunks = rag.count_chunks()
    except Exception:
        chunks = None
    return {
        "mongodb": store.is_alive(),
        "milvus": chunks is not None,
        "indexed_chunks": chunks,
        "embedding_provider": settings.embedding_provider,
        "lichess_token": bool(settings.lichess_token),
        "youtube_key": bool(settings.youtube_api_key),
        "llm": settings.llm_model or None,
    }


@router.get("/moves/{fen:path}", tags=["échecs"])
def theory_moves(fen: str, top: int = Query(5, ge=1, le=12)) -> dict:
    """Coups théoriques depuis une position."""
    return lichess.get_theory_moves(fen, top)


@router.get("/evaluate/{fen:path}", tags=["échecs"])
def evaluate(fen: str, depth: int | None = Query(None, ge=1, le=22)) -> dict:
    """Évaluation Stockfish en centipawns, du point de vue des blancs."""
    return engine.evaluate_position(fen, depth)


@router.get("/vector-search", tags=["connaissances"])
def vector_search(
    q: str = Query(min_length=2, max_length=500),
    k: int = Query(4, ge=1, le=10),
    opening: str | None = Query(None, description="Titre français exact, ex. « Partie espagnole »"),
) -> list[dict]:
    """Passages d'articles les plus proches de la question."""
    return rag.search(q, k, opening)


@router.get("/videos/{opening}", tags=["connaissances"])
def videos(opening: str) -> dict:
    """Vidéos YouTube sur une ouverture, donnée par son nom anglais ou français."""
    return {"videos": youtube.search_videos(opening), "search_url": youtube.search_url(opening)}


@router.post("/agent/analyze", tags=["agent"])
def agent_analyze(request: AnalyzeRequest) -> dict:
    """Analyse complète d'une position par l'agent LangGraph."""
    result = analyze(request.fen, request.moves, request.question)
    store.save_analysis(result)
    return result


@router.get("/agent/history", tags=["agent"])
def agent_history(limit: int = Query(10, ge=1, le=50)) -> list[dict]:
    return store.recent_analyses(limit)


@router.get("/agent/graph", tags=["agent"])
def agent_diagram() -> dict:
    """Schéma du graphe au format Mermaid."""
    return {"mermaid": agent_graph.get_graph().draw_mermaid()}
