import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from app.agent import graph
from app.config import settings
from app.main import app
from app.services import rag, youtube
from app.services.errors import ExternalServiceError
from tests.conftest import OFF_BOOK, SPANISH, SPANISH_REPLY

client = TestClient(app)
PASSAGE = {"text": "Partie espagnole : Le fou attaque c6.", "opening": "Partie espagnole"}
VIDEO = {"video_id": "v", "title": "L'espagnole"}


@pytest.fixture(autouse=True)
def fake_services(monkeypatch):
    def fake_get(url, params, **_):
        body = SPANISH_REPLY if params["fen"] == SPANISH else {"opening": None, "moves": []}
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr(rag, "search", lambda *a, **k: [PASSAGE])
    monkeypatch.setattr(youtube, "search_videos", lambda *a, **k: [VIDEO])
    monkeypatch.setattr(settings, "stockfish_depth", 8)


class FakeLLM:
    """LLM de test : renvoie des réponses préparées et garde les messages reçus."""

    def __init__(self, *replies):
        self.replies, self.received = list(replies), []

    def bind_tools(self, *_, **__):
        return self

    def invoke(self, messages):
        self.received.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def use_llm(monkeypatch, *replies):
    llm = FakeLLM(*replies)
    monkeypatch.setattr(settings, "llm_model", "test:modele")
    monkeypatch.setattr(graph, "get_llm", lambda: llm)
    return llm


def analyze(**body):
    response = client.post("/api/v1/agent/analyze", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_theory_position_does_not_start_stockfish():
    result = analyze(fen=SPANISH)
    assert result["in_theory"] and result["evaluation"] is None
    assert "evaluate" not in result["steps"]
    assert result["opening"]["french_name"] == "Partie espagnole"
    assert result["videos"] == [VIDEO]
    assert "a6" in result["answer"]


def test_off_book_position_uses_stockfish():
    result = analyze(fen=OFF_BOOK)
    assert not result["in_theory"]
    assert result["evaluation"]["best_move"]
    assert result["steps"] == [
        "find_theory",
        "evaluate",
        "retrieve_knowledge",
        "find_videos",
        "template",
    ]


def test_no_article_is_shown_for_an_undocumented_opening():
    assert analyze(fen=OFF_BOOK)["knowledge"] == []
    assert analyze(fen=OFF_BOOK, question="Que faire ?")["knowledge"] == [PASSAGE]


def test_opening_name_comes_from_move_history():
    result = analyze(
        fen="rnbqkbnr/pp1ppppp/8/2p5/4P1P1/7P/PPPP1P2/RNBQKBNR b KQkq - 0 3",
        moves=["e2e4", "c7c5", "h2h3", "a7a6", "g2g4"],
    )
    # L'historique ne mène pas à cette FEN : il doit être ignoré.
    assert result["opening"] is None

    result = analyze(
        fen="rnbqkbnr/1p1ppppp/p7/2p5/4P1P1/7P/PPPP1P2/RNBQKBNR b KQkq - 0 3",
        moves=["e2e4", "c7c5", "h2h3", "a7a6", "g2g4"],
    )
    assert result["opening"]["french_name"] == "Défense sicilienne"


def test_llm_answer_and_context(monkeypatch):
    llm = use_llm(monkeypatch, AIMessage("Le fou vise le cavalier."))
    result = analyze(fen=SPANISH, question="Pourquoi Fb5 ?")
    assert result["answer"] == "Le fou vise le cavalier."
    assert result["answer_source"] == "llm"
    context = llm.received[0][-1].content
    assert "Coups légaux" in context and "Pourquoi Fb5 ?" in context and "attaque c6" in context


def test_llm_can_call_a_tool(monkeypatch):
    call = {"name": "evaluate_position", "args": {"fen": SPANISH}, "id": "1"}
    llm = use_llm(monkeypatch, AIMessage("", tool_calls=[call]), AIMessage("C'est égal."))
    result = analyze(fen=SPANISH, question="Qui est mieux ?")
    assert result["steps"][-3:] == ["coach", "tools", "coach"]
    assert result["answer"] == "C'est égal."
    assert "centipawns" in llm.received[1][-1].content


def test_llm_gets_the_main_move_and_french_notation(monkeypatch):
    llm = use_llm(monkeypatch, AIMessage("**3...a6** ou Nf6 (Ng8-f6), puis Rf1.\n- Fin"))
    result = analyze(fen=SPANISH)
    assert result["answer"] == "3...a6 ou Cf6 (Cg8-f6), puis Rf1.\nFin"
    context = llm.received[0][-1].content
    assert "Coup principal, le plus joué : a6" in context
    assert "Cf6" in context and "Nf6" not in context


def test_llm_failure_falls_back_to_template(monkeypatch):
    use_llm(monkeypatch, RuntimeError("panne"))
    result = analyze(fen=SPANISH)
    assert result["answer_source"] == "template"
    assert any("modèle de langage" in w for w in result["warnings"])


def test_endless_tool_calls_are_stopped(monkeypatch):
    call = {"name": "evaluate_position", "args": {"fen": SPANISH}, "id": "1"}
    use_llm(monkeypatch, *[AIMessage("", tool_calls=[call]) for _ in range(9)])
    result = analyze(fen=SPANISH)
    assert result["steps"].count("coach") == graph.MAX_LLM_TURNS
    assert result["answer_source"] == "template"


def test_unavailable_services_become_warnings(monkeypatch):
    def down(*_, **__):
        raise ExternalServiceError("en panne")

    monkeypatch.setattr(rag, "search", down)
    monkeypatch.setattr(youtube, "search_videos", down)
    result = analyze(fen=SPANISH)
    assert result["warnings"] == ["en panne", "en panne"]
    assert result["answer"]


def test_routes():
    assert client.get("/api/v1/healthcheck").json() == {"status": "ok"}
    assert client.get(f"/api/v1/moves/{SPANISH}").json()["opening"]["name"] == "Ruy Lopez"
    assert client.get("/api/v1/moves/abc").status_code == 400
    assert client.get(f"/api/v1/evaluate/{OFF_BOOK}?depth=6").json()["best_move"]
    assert client.get("/api/v1/videos/Ruy Lopez").json()["videos"] == [VIDEO]
    assert client.get("/api/v1/vector-search", params={"q": "fou"}).json() == [PASSAGE]
    assert "find_theory" in client.get("/api/v1/agent/graph").json()["mermaid"]
    assert client.post("/api/v1/agent/analyze", json={"fen": "abc"}).status_code == 400


def test_history_is_saved():
    analyze(fen=SPANISH, question="Et ensuite ?")
    assert client.get("/api/v1/agent/history").json()[0]["question"] == "Et ensuite ?"
