"""Configuration lue dans les variables d'environnement (fichier .env via docker compose)."""

import shutil
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    cors_origins: str = "http://localhost:4200"

    # Lichess
    lichess_token: str = ""
    lichess_url: str = "https://explorer.lichess.ovh/masters"
    lichess_timeout: float = 5.0
    # En dessous de ce nombre de parties de maîtres, un coup n'est pas considéré comme théorique.
    theory_min_games: int = 5

    # Stockfish
    # Homebrew et Debian ne l'installent pas au même endroit.
    stockfish_path: str = shutil.which("stockfish") or "/usr/games/stockfish"
    stockfish_depth: int = 16
    stockfish_time: float = 3.0

    # Milvus / RAG
    milvus_uri: str = "http://milvus:19530"
    milvus_collection: str = "openings"
    # « sentence-transformers » (défaut) ou « hashing » (hors ligne, sans modèle à télécharger)
    embedding_provider: str = "sentence-transformers"
    embedding_model: str = "Qwen/Qwen3-Embedding-0.6B"

    # YouTube
    youtube_api_key: str = ""
    youtube_min_views: int = 1000

    # MongoDB
    mongo_uri: str = "mongodb://mongo:27017"
    mongo_db: str = "chess_agent"
    cache_hours: int = 24 * 7

    # LLM : vide = réponse rédigée par un gabarit, sans modèle de langage
    llm_model: str = ""


settings = Settings()
