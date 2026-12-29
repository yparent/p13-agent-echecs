"""Transformation d'un texte en vecteur."""

import hashlib
import math
import re
import unicodedata
from functools import lru_cache
from typing import Protocol

from app.config import settings


class Embedder(Protocol):
    dimension: int

    def documents(self, texts: list[str]) -> list[list[float]]: ...

    def query(self, text: str) -> list[float]: ...


class SentenceTransformerEmbedder:
    """Modèle sémantique multilingue : une question trouve un texte proche par le sens."""

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model_name)
        # La méthode a changé de nom dans les versions récentes de sentence-transformers.
        get_dimension = getattr(
            self.model, "get_embedding_dimension", self.model.get_sentence_embedding_dimension
        )
        self.dimension = get_dimension()
        # Qwen3-Embedding attend une consigne devant les questions, pas devant les documents.
        self.query_options = {"prompt_name": "query"} if "query" in self.model.prompts else {}

    def documents(self, texts: list[str]) -> list[list[float]]:
        return self.model.encode(texts, normalize_embeddings=True, batch_size=8).tolist()

    def query(self, text: str) -> list[float]:
        return self.model.encode(text, normalize_embeddings=True, **self.query_options).tolist()


class HashingEmbedder:
    """Vecteurs lexicaux sans modèle, pour les tests et les postes hors ligne.

    Ils rapprochent les textes qui partagent des mots, pas ceux qui partagent un sens.
    """

    dimension = 1024

    def _vector(self, text: str) -> list[float]:
        plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
        vector = [0.0] * self.dimension
        for word in re.findall(r"[a-z0-9]{3,}", plain):
            digest = hashlib.md5(word[:6].encode(), usedforsecurity=False).digest()
            vector[int.from_bytes(digest[:4], "big") % self.dimension] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    def query(self, text: str) -> list[float]:
        return self._vector(text)


@lru_cache
def get_embedder() -> Embedder:
    if settings.embedding_provider == "hashing":
        return HashingEmbedder()
    return SentenceTransformerEmbedder(settings.embedding_model)
