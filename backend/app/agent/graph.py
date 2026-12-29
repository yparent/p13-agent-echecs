"""Graphe LangGraph de l'agent.

Partie fixe : Lichess d'abord, Stockfish seulement hors théorie, puis articles et vidéos.
Partie libre : le LLM rédige la réponse et appelle lui-même des outils s'il lui manque une donnée.
Sans LLM configuré, ou s'il échoue, un gabarit rédige la réponse à partir des mêmes données.
"""

import logging
from functools import lru_cache

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.agent.coach import (
    SYSTEM_PROMPT,
    clean_answer,
    display_name,
    position_context,
    template_answer,
)
from app.agent.state import AgentState
from app.agent.tools import TOOLS
from app.config import settings
from app.services import engine, lichess, rag, youtube
from app.services.articles import french_title
from app.services.errors import ExternalServiceError
from app.services.opening_book import get_book
from app.services.position import parse_fen, replay

logger = logging.getLogger(__name__)

RECURSION_LIMIT = 20
MAX_LLM_TURNS = 4


# --- Partie fixe : collecte des données -----------------------------------------------------


def find_theory(state: AgentState) -> dict:
    theory = lichess.get_theory_moves(state["fen"])
    opening = theory["opening"]
    if opening is None and state.get("moves"):
        # Une position sans nom propre garde celui de la dernière position connue de la partie.
        opening = get_book().last_known_opening(replay(state["moves"]))
    warnings = [theory["warning"]] if theory["warning"] else []
    return {"theory": theory, "opening": opening, "warnings": warnings, "steps": ["find_theory"]}


def choose_source(state: AgentState) -> str:
    """Position connue : inutile de lancer le moteur. Sinon, Stockfish prend le relais."""
    return "retrieve_knowledge" if state["theory"]["in_theory"] else "evaluate"


def evaluate(state: AgentState) -> dict:
    try:
        return {"evaluation": engine.evaluate_position(state["fen"]), "steps": ["evaluate"]}
    except ExternalServiceError as exc:
        return {"evaluation": None, "warnings": [str(exc)], "steps": ["evaluate"]}


def retrieve_knowledge(state: AgentState) -> dict:
    name = (state.get("opening") or {}).get("name")
    title = french_title(name)
    question = state.get("question")
    if not title and not question:
        # Aucun article sur cette ouverture : mieux vaut ne rien montrer qu'un texte hors sujet.
        return {"knowledge": [], "steps": ["retrieve_knowledge"]}
    query = question or f"Idées et plans : {title}"
    try:
        knowledge = rag.search(query, k=3, opening=title)
    except ExternalServiceError as exc:
        return {"knowledge": [], "warnings": [str(exc)], "steps": ["retrieve_knowledge"]}
    return {"knowledge": knowledge, "steps": ["retrieve_knowledge"]}


def find_videos(state: AgentState) -> dict:
    opening = state.get("opening")
    if not opening:
        return {"videos": [], "steps": ["find_videos"]}
    try:
        return {"videos": youtube.search_videos(opening["name"]), "steps": ["find_videos"]}
    except ExternalServiceError as exc:
        return {"videos": [], "warnings": [str(exc)], "steps": ["find_videos"]}


# --- Partie libre : rédaction ----------------------------------------------------------------


@lru_cache
def get_llm():
    # Pas de température : les modèles Claude récents refusent ce paramètre.
    return init_chat_model(settings.llm_model, timeout=30, max_retries=1, max_tokens=4000)


def choose_writer(state: AgentState) -> str:
    return "coach" if settings.llm_model else "template"


def coach(state: AgentState) -> dict:
    history = state.get("messages") or [HumanMessage(position_context(state))]
    turns = sum(message.type == "ai" for message in history)
    # ToolNode n'écrit pas dans la trace : on y note son passage ici.
    steps = ["tools", "coach"] if history[-1].type == "tool" else ["coach"]
    llm = get_llm()
    # Au dernier tour, le LLM n'a plus d'outils : il doit conclure.
    model = (
        llm.bind_tools(TOOLS)
        if turns < MAX_LLM_TURNS - 1
        else llm.bind_tools(TOOLS, tool_choice="none")
    )
    try:
        reply = model.invoke([SystemMessage(SYSTEM_PROMPT), *history])
    except Exception as exc:  # chaque fournisseur de LLM a ses propres classes d'erreurs
        logger.exception("Le LLM a échoué")
        return {
            "answer": "",
            "warnings": [f"Le modèle de langage est indisponible ({type(exc).__name__})."],
            "steps": steps,
        }
    new_messages = [reply] if state.get("messages") else [*history, reply]
    return {
        "messages": new_messages,
        "answer": "" if reply.tool_calls else clean_answer(reply.text),
        "answer_source": "llm",
        "steps": steps,
    }


def after_coach(state: AgentState) -> str:
    if state.get("answer"):
        return END
    messages = state.get("messages", [])
    turns = sum(message.type == "ai" for message in messages)
    if messages and turns < MAX_LLM_TURNS and tools_condition(state) == "tools":
        return "tools"
    return "template"


def template(state: AgentState) -> dict:
    return {
        "answer": template_answer(state),
        "answer_source": "template",
        "steps": ["template"],
    }


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("find_theory", find_theory)
    graph.add_node("evaluate", evaluate)
    graph.add_node("retrieve_knowledge", retrieve_knowledge)
    graph.add_node("find_videos", find_videos)
    graph.add_node("coach", coach)
    graph.add_node("tools", ToolNode(TOOLS))
    graph.add_node("template", template)

    graph.add_edge(START, "find_theory")
    graph.add_conditional_edges("find_theory", choose_source, ["evaluate", "retrieve_knowledge"])
    graph.add_edge("evaluate", "retrieve_knowledge")
    graph.add_edge("retrieve_knowledge", "find_videos")
    graph.add_conditional_edges("find_videos", choose_writer, ["coach", "template"])
    graph.add_conditional_edges("coach", after_coach, ["tools", "template", END])
    graph.add_edge("tools", "coach")
    graph.add_edge("template", END)
    return graph.compile()


agent_graph = build_graph()


def analyze(fen: str, moves: list[str] | None = None, question: str = "") -> dict:
    """Point d'entrée unique de l'agent, appelé par la couche API."""
    board = parse_fen(fen)
    moves = moves or []
    if moves and replay(moves)[-1].epd() != board.epd():
        moves = []  # l'historique ne mène pas à cette position : on l'ignore
    state = agent_graph.invoke(
        {"fen": board.fen(), "moves": moves, "question": question.strip()},
        {"recursion_limit": RECURSION_LIMIT},
    )
    opening = state.get("opening")
    return {
        "fen": state["fen"],
        "question": state["question"],
        "opening": {**opening, "french_name": display_name(state)} if opening else None,
        "in_theory": state["theory"]["in_theory"],
        "theory_source": state["theory"]["source"],
        "theory_moves": state["theory"]["moves"],
        "reference_games": state["theory"]["games"],
        "evaluation": state.get("evaluation"),
        "knowledge": state.get("knowledge", []),
        "videos": state.get("videos", []),
        "video_search_url": youtube.search_url(opening["name"]) if opening else None,
        "answer": state["answer"],
        "answer_source": state["answer_source"],
        "warnings": state.get("warnings", []),
        "steps": state["steps"],
    }
