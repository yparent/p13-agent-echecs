"""Télécharge les articles de Wikipédia en français sur les ouvertures (licence CC BY-SA 4.0).

python -m scripts.fetch_wikipedia
python -m scripts.ingest --force
"""

import re
import time

import httpx

from app.services.articles import ARTICLES_DIR

API = "https://fr.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "p13-agent-echecs/1.0 (projet pedagogique)"}

# Titre de la page Wikipédia -> (titre affiché, noms anglais utilisés par Lichess)
PAGES = {
    "Partie espagnole": ("Partie espagnole", "Ruy Lopez"),
    "Partie italienne": ("Partie italienne", "Italian Game"),
    "Défense sicilienne": ("Défense sicilienne", "Sicilian Defense"),
    "Défense française": ("Défense française", "French Defense"),
    "Défense Caro-Kann": ("Défense Caro-Kann", "Caro-Kann Defense"),
    "Défense scandinave": ("Défense scandinave", "Scandinavian Defense"),
    "Gambit dame": ("Gambit dame", "Queen's Gambit"),
    "Défense slave": ("Défense slave", "Slav Defense"),
    "Défense est-indienne": ("Défense est-indienne", "King's Indian Defense"),
    "Défense nimzo-indienne": ("Défense nimzo-indienne", "Nimzo-Indian Defense"),
    "Partie anglaise": ("Partie anglaise", "English Opening"),
    "Système de Londres": ("Système de Londres", "London System"),
}
# Sections sans contenu pédagogique
SKIPPED = {"notes et références", "voir aussi", "bibliographie", "liens externes", "références"}


def fetch(page: str) -> str:
    params = {
        "action": "query",
        "prop": "extracts",
        "explaintext": 1,
        "exsectionformat": "wiki",
        "redirects": 1,
        "format": "json",
        "formatversion": 2,
        "titles": page,
    }
    for attempt in range(5):
        response = httpx.get(API, params=params, headers=HEADERS, timeout=20)
        if response.status_code != 429:
            break
        # Wikipédia limite le débit : on attend de plus en plus longtemps.
        time.sleep(5 * (attempt + 1))
    response.raise_for_status()
    return response.json()["query"]["pages"][0].get("extract", "")


def clean(text: str) -> str:
    """Convertit les titres wiki en Markdown et retire les sections vides ou inutiles."""
    parts = re.split(r"^(={2,})\s*(.+?)\s*\1\s*$", text, flags=re.MULTILINE)
    sections = [parts[0].strip()]
    skipping = False
    for level, title, content in zip(parts[1::3], parts[2::3], parts[3::3], strict=True):
        if len(level) == 2:
            skipping = title.lower() in SKIPPED
        content = re.sub(r"\n\s*\n+", "\n", content).strip()
        if not skipping and len(content.split()) >= 20:
            sections.append(f"## {title}\n{content}")
    return "\n\n".join(s for s in sections if s)


def main() -> None:
    folder = ARTICLES_DIR / "wikipedia"
    folder.mkdir(parents=True, exist_ok=True)
    for page, (title, english) in PAGES.items():
        body = clean(fetch(page))
        if len(body.split()) < 80:
            print(f"IGNORÉ  {page} (page absente ou trop courte)")
            continue
        url = f"https://fr.wikipedia.org/wiki/{page.replace(' ', '_')}"
        header = f"---\ntitle: {title}\nenglish: {english}\nsource: {url}\n---\n"
        slug = re.sub(r"\W+", "-", title.lower()).strip("-")
        (folder / f"{slug}.md").write_text(header + body + "\n", encoding="utf-8")
        print(f"OK      {page} ({len(body.split())} mots)")
        time.sleep(0.5)


if __name__ == "__main__":
    main()
