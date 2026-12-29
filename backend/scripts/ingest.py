"""Indexe les articles dans Milvus.

python -m scripts.ingest           # ne fait rien si la collection est déjà remplie
python -m scripts.ingest --force   # reconstruit la collection
"""

import argparse

from app.services.articles import article_chunks, load_articles
from app.services.rag import count_chunks, index_chunks, recreate_collection


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="reconstruit la collection")
    force = parser.parse_args().force

    if not force and (existing := count_chunks()):
        print(f"Collection déjà remplie : {existing} morceaux. Utilise --force pour réindexer.")
        return
    articles = load_articles()
    chunks = [chunk for article in articles for chunk in article_chunks(article)]
    recreate_collection()
    index_chunks(chunks)
    print(f"{len(articles)} articles, {len(chunks)} morceaux indexés.")


if __name__ == "__main__":
    main()
