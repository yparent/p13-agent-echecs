import httpx
import pytest

from app.config import settings
from app.services import articles, engine, lichess, youtube
from app.services.embeddings import HashingEmbedder
from app.services.errors import ExternalServiceError, InvalidPositionError
from app.services.opening_book import get_book
from app.services.position import parse_fen, replay
from tests.conftest import OFF_BOOK, SPANISH, SPANISH_REPLY, START


def lichess_replies(monkeypatch, status=200, body=None, error=None):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(kwargs)
        if error:
            raise error
        return httpx.Response(status, json=body or {}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    return calls


@pytest.mark.parametrize("fen", ["abc", "", "8/8/8/8/8/8/8/8 w - - 0 1"])
def test_invalid_fen_is_rejected(fen):
    with pytest.raises(InvalidPositionError):
        parse_fen(fen)


def test_replay_rejects_illegal_move():
    with pytest.raises(InvalidPositionError):
        replay(["e2e5"])


def test_lichess_moves_are_formatted_and_rare_moves_dropped(monkeypatch):
    lichess_replies(monkeypatch, body=SPANISH_REPLY)
    result = lichess.get_theory_moves(SPANISH)
    assert result["source"] == "lichess"
    assert [m["san"] for m in result["moves"]] == ["a6"]
    assert result["moves"][0]["white_pct"] == 30.0
    assert result["games"][0]["url"] == "https://lichess.org/abc"


def test_lichess_answer_is_cached(monkeypatch):
    calls = lichess_replies(monkeypatch, body=SPANISH_REPLY)
    lichess.get_theory_moves(SPANISH)
    lichess.get_theory_moves(SPANISH.replace("3 3", "9 9"))  # mêmes pièces, autres compteurs
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({"error": httpx.ReadTimeout("lent")}, "délai dépassé"),
        ({"error": httpx.ConnectError("coupé")}, "injoignable"),
        ({"status": 401}, "LICHESS_TOKEN"),
        ({"status": 500}, "500"),
    ],
)
def test_lichess_failure_falls_back_to_local_book(monkeypatch, isolated, options, message):
    lichess_replies(monkeypatch, **options)
    result = lichess.get_theory_moves(SPANISH)
    assert result["source"] == "repertoire_local"
    assert result["opening"]["name"] == "Ruy Lopez"
    assert "a6" in [m["san"] for m in result["moves"]]
    assert message in result["warning"]
    assert not isolated  # une réponse de secours n'est pas mise en cache


def test_lichess_is_not_called_during_rate_limit_pause(monkeypatch):
    calls = lichess_replies(monkeypatch, status=429)
    lichess.get_theory_moves(SPANISH)
    lichess.get_theory_moves(START)
    assert len(calls) == 1


def test_book_keeps_last_known_opening_name():
    boards = replay(["e2e4", "c7c5", "h2h4", "a7a5", "h1h3"])
    assert get_book().last_known_opening(boards)["name"].startswith("Sicilian Defense")


def test_stockfish_evaluates_from_white_point_of_view():
    mate_for_black = "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2"
    result = engine.evaluate_position(mate_for_black, depth=8)
    assert result["mate_in"] == -1
    assert result["best_move"] == "Qh4#"


def test_stockfish_off_book_position():
    result = engine.evaluate_position(OFF_BOOK, depth=8)
    assert isinstance(result["centipawns"], int)
    assert result["best_move_uci"]


def test_stockfish_missing(monkeypatch):
    monkeypatch.setattr(settings, "stockfish_path", "/nulle/part")
    with pytest.raises(ExternalServiceError):
        engine.evaluate_position(START)


def test_chunks_respect_size_and_do_not_cut_sentences():
    text = " ".join(f"Phrase numéro {i} avec quelques mots de plus." for i in range(60))
    chunks = articles.chunk_text(text, max_words=50)
    assert all(len(c.split()) <= 50 and c.endswith(".") for c in chunks)
    assert chunks[1].startswith(chunks[0].rsplit(". ", 1)[-1])  # chevauchement d'une phrase


def test_every_article_is_usable():
    loaded = articles.load_articles()
    assert len(loaded) >= 10
    for article in loaded:
        rows = articles.article_chunks(article)
        assert rows and all(r["text"].startswith(article.title) for r in rows)


@pytest.mark.parametrize(
    ("english", "french"),
    [
        ("Ruy Lopez: Berlin Defense", "Partie espagnole"),
        ("Semi-Slav Defense", "Défense slave"),
        ("Bird Opening", None),
        (None, None),
    ],
)
def test_french_title(english, french):
    assert articles.french_title(english) == french


def test_hashing_embedder_ranks_matching_text_first():
    embedder = HashingEmbedder()
    good, bad = embedder.documents(["Le fou attaque le cavalier c6", "Histoire du tournoi"])
    query = embedder.query("Pourquoi le fou attaque-t-il le cavalier ?")

    def score(vector):
        return sum(a * b for a, b in zip(query, vector, strict=True))

    assert score(good) > score(bad)


class FakeYoutube:
    """Imite client.search().list().execute() et client.videos().list().execute()."""

    def __init__(self):
        self.searches = 0

    def search(self):
        self.searches += 1
        return self._reply([{"id": {"videoId": v}} for v in ("ok", "vide", "hors")])

    def videos(self):
        def video(video_id, title, views):
            snippet = {
                "title": title,
                "channelTitle": "Chaîne",
                "thumbnails": {"medium": {"url": "http://image"}},
            }
            return {"id": video_id, "snippet": snippet, "statistics": {"viewCount": str(views)}}

        return self._reply(
            [
                video("ok", "Apprendre l&#39;espagnole", 50_000),
                video("vide", "La partie espagnole", 12),
                video("hors", "Mon voyage en Italie", 90_000),
            ]
        )

    @staticmethod
    def _reply(items):
        class Request:
            def list(self, **_):
                return self

            def execute(self):
                return {"items": items}

        return Request()


def test_youtube_filters_irrelevant_and_unseen_videos(monkeypatch):
    client = FakeYoutube()
    monkeypatch.setattr(settings, "youtube_api_key", "cle")
    monkeypatch.setattr(youtube, "build", lambda *a, **k: client)
    videos = youtube.search_videos("Ruy Lopez: Berlin Defense")
    assert [v["video_id"] for v in videos] == ["ok"]
    assert videos[0]["title"] == "Apprendre l'espagnole"
    searches = client.searches
    youtube.search_videos("Ruy Lopez: Morphy Defense")  # même famille : lu dans le cache
    assert client.searches == searches


def test_youtube_without_key():
    with pytest.raises(ExternalServiceError, match="YOUTUBE_API_KEY"):
        youtube.search_videos("Ruy Lopez")


@pytest.mark.parametrize(
    ("title", "opening", "expected"),
    [
        ("The King's Indian Defense", "King's Pawn Game", False),
        ("The Queens Gambit explained", "Queen's Gambit", True),
        ("Ruy Lopez for beginners", "Ruy Lopez", True),
    ],
)
def test_video_title_must_name_the_opening(title, opening, expected):
    video = {"title": title, "views": 10**7}
    assert youtube._is_relevant(video, [youtube._keywords(opening)]) is expected
