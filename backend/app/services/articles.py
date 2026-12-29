"""Lecture et découpage des articles sur les ouvertures.

Chaque article est un fichier Markdown avec un en-tête :

    ---
    title: Partie espagnole
    english: Ruy Lopez
    source: ...
    ---
"""

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.config import DATA_DIR

ARTICLES_DIR = DATA_DIR / "articles"


@dataclass(frozen=True)
class Article:
    title: str
    english: tuple[str, ...]
    source: str
    body: str


def parse_article(path: Path) -> Article:
    _, header, body = path.read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in header.strip().splitlines())
    english = tuple(n.strip() for n in fields.get("english", "").split("|") if n.strip())
    return Article(fields["title"], english, fields["source"], body.strip())


def load_articles(folder: Path = ARTICLES_DIR) -> list[Article]:
    return [parse_article(p) for p in sorted(folder.rglob("*.md"))]


@lru_cache
def _titles_by_english_name() -> dict[str, str]:
    return {name: a.title for a in load_articles() for name in a.english}


def french_title(opening_name: str | None) -> str | None:
    """« Ruy Lopez: Berlin Defense » -> « Partie espagnole », si un article existe."""
    if not opening_name:
        return None
    titles = _titles_by_english_name()
    # Le nom le plus long d'abord : « Queen's Gambit Declined » avant « Queen's Gambit ».
    for name in sorted(titles, key=len, reverse=True):
        if opening_name.startswith(name):
            return titles[name]
    return None


def chunk_text(text: str, max_words: int = 130, overlap: int = 1) -> list[str]:
    """Découpe en morceaux d'au plus `max_words` mots, sans couper une phrase.

    Les `overlap` dernières phrases d'un morceau sont reprises au début du suivant.
    """
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(text.split())) if s]
    chunks: list[str] = []
    current: list[str] = []
    for sentence in sentences:
        size = sum(len(s.split()) for s in current) + len(sentence.split())
        if current and size > max_words:
            chunks.append(" ".join(current))
            current = current[-overlap:] if overlap else []
        current.append(sentence)
    if current:
        chunks.append(" ".join(current))
    return chunks


def article_chunks(article: Article) -> list[dict]:
    """Morceaux prêts à indexer. Le titre et la section sont repris dans chaque morceau."""
    rows = []
    for section in re.split(r"^## ", article.body, flags=re.MULTILINE):
        heading, _, content = section.partition("\n")
        if not content.strip():
            heading, content = "", section
        prefix = f"{article.title} – {heading.strip()}" if heading.strip() else article.title
        for chunk in chunk_text(content):
            rows.append(
                {
                    "text": f"{prefix} : {chunk}",
                    "opening": article.title,
                    "source": article.source,
                }
            )
    return rows
