"""Recherche vectorielle dans Milvus."""

from functools import lru_cache

from pymilvus import DataType, MilvusClient
from pymilvus.exceptions import MilvusException

from app.config import settings
from app.services.embeddings import get_embedder
from app.services.errors import ExternalServiceError

TIMEOUT = 10


@lru_cache
def _client() -> MilvusClient:
    return MilvusClient(uri=settings.milvus_uri, timeout=TIMEOUT)


def count_chunks() -> int:
    client = _client()
    if not client.has_collection(settings.milvus_collection):
        return 0
    rows = client.query(settings.milvus_collection, filter="", output_fields=["count(*)"])
    return rows[0]["count(*)"]


def recreate_collection() -> None:
    client = _client()
    name = settings.milvus_collection
    if client.has_collection(name):
        client.drop_collection(name)
    schema = client.create_schema(auto_id=True)
    schema.add_field("id", DataType.INT64, is_primary=True)
    schema.add_field("vector", DataType.FLOAT_VECTOR, dim=get_embedder().dimension)
    schema.add_field("text", DataType.VARCHAR, max_length=8000)
    schema.add_field("opening", DataType.VARCHAR, max_length=200)
    schema.add_field("source", DataType.VARCHAR, max_length=500)
    index = client.prepare_index_params()
    index.add_index(
        field_name="vector",
        index_type="HNSW",
        metric_type="COSINE",
        params={"M": 16, "efConstruction": 200},
    )
    client.create_collection(name, schema=schema, index_params=index, consistency_level="Strong")


def index_chunks(chunks: list[dict]) -> None:
    vectors = get_embedder().documents([c["text"] for c in chunks])
    rows = [{**chunk, "vector": vector} for chunk, vector in zip(chunks, vectors, strict=True)]
    _client().insert(settings.milvus_collection, rows)


def search(query: str, k: int = 4, opening: str | None = None) -> list[dict]:
    """Les `k` passages les plus proches de la question, dans une ouverture si elle est donnée."""
    options = {}
    if opening:
        options = {"filter": "opening == {name}", "filter_params": {"name": opening}}
    try:
        hits = _client().search(
            settings.milvus_collection,
            data=[get_embedder().query(query)],
            limit=k,
            output_fields=["text", "opening", "source"],
            **options,
        )[0]
    except (MilvusException, OSError) as exc:
        raise ExternalServiceError("La base de connaissances Milvus est indisponible.") from exc
    return [{"score": round(hit["distance"], 3), **hit["entity"]} for hit in hits]
