"""Recherche de vidéos explicatives avec l'API YouTube Data v3."""

import html
import re
from urllib.parse import quote_plus

from googleapiclient.discovery import build
from googleapiclient.errors import Error as GoogleApiError

from app.config import settings
from app.services import store
from app.services.articles import french_title
from app.services.errors import ExternalServiceError

# Mots trop généraux pour prouver qu'une vidéo parle bien de l'ouverture demandée.
GENERIC_WORDS = {"opening", "defense", "defence", "game", "gambit", "attack", "variation", "system"}
GENERIC_WORDS |= {"partie", "defense", "défense", "ouverture", "système", "echecs", "échecs"}


def search_url(opening: str) -> str:
    """Lien de recherche à proposer quand aucune vidéo n'est disponible."""
    return f"https://www.youtube.com/results?search_query={quote_plus(opening + ' chess opening')}"


def _simplify(text: str) -> str:
    """Minuscules sans apostrophe : « Queen's » et « Queens » se valent."""
    return re.sub(r"['’]", "", text.lower())


def _keywords(name: str | None) -> set[str]:
    words = re.findall(r"[\w-]+", _simplify(name or ""))
    return {w for w in words if len(w) > 2} - GENERIC_WORDS


def _search_ids(client, query: str, language: str) -> list[str]:
    response = (
        client.search()
        .list(
            q=query,
            part="id",
            type="video",
            maxResults=10,
            relevanceLanguage=language,
            videoEmbeddable="true",
            safeSearch="strict",
            videoDuration="medium",
        )
        .execute()
    )
    return [item["id"]["videoId"] for item in response.get("items", [])]


def _details(client, ids: list[str]) -> list[dict]:
    if not ids:
        return []
    response = client.videos().list(id=",".join(ids), part="snippet,statistics").execute()
    videos = []
    for item in response.get("items", []):
        video_id, snippet = item["id"], item["snippet"]
        videos.append(
            {
                "video_id": video_id,
                "title": html.unescape(snippet["title"]),
                "channel": html.unescape(snippet["channelTitle"]),
                "thumbnail": snippet["thumbnails"]["medium"]["url"],
                "views": int(item.get("statistics", {}).get("viewCount", 0)),
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "embed_url": f"https://www.youtube-nocookie.com/embed/{video_id}",
            }
        )
    return videos


def _is_relevant(video: dict, names: list[set[str]]) -> bool:
    """Le titre contient tous les mots propres du nom anglais, ou tous ceux du nom français."""
    title = _simplify(video["title"])
    named = any(words and all(w in title for w in words) for words in names)
    return named and video["views"] >= settings.youtube_min_views


def search_videos(opening: str, limit: int = 4) -> list[dict]:
    """Vidéos en français d'abord, complétées en anglais, triées par nombre de vues."""
    family = opening.split(":")[0].strip()
    key = f"videos:{family.lower()}:{limit}"
    if (cached := store.get_cached(key)) is not None:
        return cached
    if not settings.youtube_api_key:
        raise ExternalServiceError("YouTube : clé YOUTUBE_API_KEY absente.")

    french = french_title(family)
    names = [_keywords(family), _keywords(french)]
    queries = [
        (f"{french or family} ouverture échecs explication", "fr"),
        (f"{family} chess opening tutorial explanation", "en"),
    ]
    found: dict[str, dict] = {}
    try:
        client = build(
            "youtube", "v3", developerKey=settings.youtube_api_key, cache_discovery=False
        )
        for query, language in queries:
            batch = [
                v
                for v in _details(client, _search_ids(client, query, language))
                if _is_relevant(v, names)
            ]
            for video in sorted(batch, key=lambda v: -v["views"]):
                found.setdefault(video["video_id"], video)
            if len(found) >= limit:
                break
    except (GoogleApiError, OSError) as exc:
        status = getattr(exc, "status_code", None)
        reason = "quota dépassé ou clé refusée" if status == 403 else "service injoignable"
        raise ExternalServiceError(f"YouTube : {reason}.") from exc

    videos = list(found.values())[:limit]
    store.set_cached(key, videos)
    return videos
