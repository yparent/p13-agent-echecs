"""État partagé qui circule entre les nœuds du graphe."""

import operator
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict, total=False):
    # Entrée
    fen: str
    moves: list[str]
    question: str
    # Données collectées
    opening: dict | None
    theory: dict
    evaluation: dict | None
    knowledge: list[dict]
    videos: list[dict]
    # Conversation avec le LLM et réponse finale
    messages: Annotated[list[AnyMessage], add_messages]
    answer: str
    answer_source: str
    # Incidents non bloquants et trace des nœuds traversés
    warnings: Annotated[list[str], operator.add]
    steps: Annotated[list[str], operator.add]
