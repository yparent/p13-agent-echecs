# Entraîneur d'ouvertures d'échecs

POC d'agent IA pour la Fédération Française des Échecs (projet 13, OpenClassrooms). Un jeune joueur déplace les pièces sur l'échiquier. L'agent reconnaît l'ouverture, donne les coups des maîtres, explique les plans et propose des vidéos. Quand la partie sort de la théorie, Stockfish prend le relais.

![Capture de l'application](docs/capture.png)

## Démarrer

Il faut [Docker Desktop](https://www.docker.com/products/docker-desktop/) avec au moins 8 Go de mémoire allouée, et environ 10 Go de disque libre.

```bash
git clone https://github.com/yparent/p13-agent-echecs.git
cd p13-agent-echecs
cp .env.example .env          # Windows PowerShell : Copy-Item .env.example .env
docker compose up --build -d
docker compose logs -f ingest # attendre « morceaux indexés », puis Ctrl+C
```

Ouvrir ensuite http://localhost:4200. La documentation interactive de l'API est sur http://localhost:8000/docs.

Le premier lancement télécharge les images et le modèle de recherche (environ 1,2 Go). Pour essayer sans ce téléchargement, mettre `EMBEDDING_PROVIDER=hashing` dans `.env` : la recherche fonctionne alors par mots communs et elle est nettement moins bonne.

Pour arrêter : `docker compose down`. Les données restent dans les volumes. `docker compose down -v` les efface.

## Les clés

L'application démarre sans aucune clé. Chaque clé ajoute une fonction. Après une modification de `.env`, relancer `docker compose up -d`.

| Variable | Sans la clé | Où l'obtenir |
|---|---|---|
| `LICHESS_TOKEN` | Lichess répond parfois sans jeton. S'il refuse : coups du répertoire local, sans statistiques | [Jeton Lichess](https://lichess.org/account/oauth/token), aucune permission à cocher |
| `YOUTUBE_API_KEY` | Un simple lien de recherche YouTube | [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) |
| `LLM_MODEL` et `ANTHROPIC_API_KEY` | Un gabarit rédige la réponse | [Console Claude](https://platform.claude.com/), puis `LLM_MODEL=anthropic:claude-haiku-5-5` |

http://localhost:8000/api/v1/status indique ce qui est actif, sans afficher les clés. Le fichier `.env` est exclu de Git.

## Comment ça marche

```mermaid
flowchart LR
  N[Navigateur] --> F[Angular + nginx<br/>port 4200]
  F -->|/api| A[FastAPI + LangGraph<br/>port 8000]
  A --> L[API Lichess]
  A --> S[Stockfish]
  A --> V[(Milvus<br/>articles vectorisés)]
  A --> Y[API YouTube]
  A --> M[(MongoDB<br/>historique, cache vidéos)]
```

Le graphe de l'agent :

```mermaid
flowchart TD
  D((début)) --> T[find_theory]
  T -->|dans la théorie| K[retrieve_knowledge]
  T -->|hors théorie| E[evaluate : Stockfish]
  E --> K
  K --> V[find_videos]
  V -->|LLM configuré| C[coach]
  V -->|sans LLM| G[template]
  C -->|a besoin d'une donnée| O[tools]
  O --> C
  C -->|échec du LLM| G
  C --> X((fin))
  G --> X
```

La collecte des données suit un ordre fixe, car la règle « Lichess d'abord, Stockfish ensuite » vient du cahier des charges et doit s'appliquer à chaque fois. Le LLM intervient après. Il rédige, et peut appeler lui-même les outils pour répondre à une question. Il est limité à quatre tours.

### Les outils de l'agent

Quand il lui manque une information, le LLM choisit un ou plusieurs de ces quatre outils. Il se décide en lisant leur description, dans [`tools.py`](backend/app/agent/tools.py).

```mermaid
flowchart LR
  J([Position et question<br/>du joueur]) --> P[Collecte à ordre fixe<br/>théorie, moteur si besoin,<br/>articles, vidéos]
  P -->|données réunies| C{{LLM : Claude<br/>4 tours au maximum}}
  C --> R([Réponse au joueur])

  C <-->|coups des maîtres ?| T1[get_theory_moves]
  C <-->|ce coup est-il bon ?| T2[evaluate_position]
  C <-->|quelle est l'idée ?| T3[search_opening_knowledge]
  C <-->|une vidéo ?| T4[search_opening_videos]

  T1 --> S1[Lichess<br/>ou répertoire local]
  T2 --> S2[Stockfish]
  T3 --> S3[(Milvus<br/>12 articles)]
  T4 --> S4[YouTube]

  classDef llm fill:#2d6650,stroke:#1a332b,color:#ffffff
  classDef outil fill:#e6eee9,stroke:#2d6650,color:#1a332b
  classDef source fill:#f5e8c7,stroke:#b8860b,color:#1a332b
  class C llm
  class T1,T2,T3,T4 outil
  class S1,S2,S3,S4 source
```

| Outil | Ce qu'il reçoit | Ce qu'il renvoie |
|---|---|---|
| `get_theory_moves` | Une position FEN | Les coups joués par les maîtres et leurs statistiques |
| `evaluate_position` | Une position FEN | Le score de Stockfish, le meilleur coup et la suite calculée |
| `search_opening_knowledge` | Une question | Les quatre passages d'articles les plus proches |
| `search_opening_videos` | Le nom anglais d'une ouverture | Des vidéos YouTube |

Au quatrième tour, le LLM n'a plus d'outils et doit conclure. MongoDB n'est pas un outil de l'agent : le programme y range l'historique et le cache.

Si Lichess ne répond pas, l'agent consulte le [répertoire d'ouvertures de Lichess](https://github.com/lichess-org/chess-openings), copié dans le dépôt. L'interface le signale.

| Dossier | Contenu |
|---|---|
| `backend/app/api` | Routes et validation |
| `backend/app/agent` | Graphe, outils, consignes du LLM |
| `backend/app/services` | Un fichier par source : Lichess, Stockfish, Milvus, YouTube, MongoDB |
| `backend/data` | Articles et répertoire d'ouvertures |
| `backend/scripts` | Indexation et mesure de la recherche |
| `frontend/src/app` | Interface |
| `frontend/projects/ngx-chess-board` | Échiquier fourni par OpenClassrooms |

## L'API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/v1/healthcheck` | Le service répond |
| GET | `/api/v1/status` | État des bases et des clés |
| GET | `/api/v1/moves/{fen}` | Coups théoriques |
| GET | `/api/v1/evaluate/{fen}` | Évaluation Stockfish |
| GET | `/api/v1/vector-search?q=…` | Recherche dans les articles |
| GET | `/api/v1/videos/{opening}` | Vidéos YouTube |
| POST | `/api/v1/agent/analyze` | Analyse complète par l'agent |
| GET | `/api/v1/agent/history` | Dernières analyses (MongoDB) |
| GET | `/api/v1/agent/graph` | Schéma du graphe |

Une FEN invalide renvoie une erreur 400, un service externe indisponible une erreur 503. Les positions de démonstration et les commandes `curl` sont dans [docs/demo.md](docs/demo.md).

## Tests

```bash
# Backend (Python 3.12, Stockfish installé : brew install stockfish ou apt install stockfish)
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows : .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest && ruff check .

# Frontend (Node 22, Chrome installé)
cd frontend
npm ci && npm test

# Pertinence de la recherche, services démarrés
docker compose exec api python -m scripts.evaluate_rag
```

Les tests du backend simulent Lichess, YouTube, Milvus et le LLM. Stockfish est réel.

La recherche est mesurée sur 13 questions qui ne nomment pas l'ouverture. Avec Qwen3-Embedding-0.6B, le bon article arrive en premier 8 fois sur 13 et dans les trois premiers 12 fois sur 13. Avec le mode `hashing`, c'est 4 et 8 fois.

## Ajouter des articles

Déposer un fichier Markdown dans `backend/data/articles`, puis :

```bash
docker compose build api
docker compose run --rm ingest python -m scripts.ingest --force
```

`python -m scripts.fetch_wikipedia` récupère aussi les articles d'ouvertures de Wikipédia (licence CC BY-SA, à citer). Wikipédia limite le débit : si le script s'arrête sur une erreur 429, le relancer plus tard.

## Limites connues

- Douze ouvertures ont un article. Pour les autres, l'agent donne le nom et les coups, sans explication.
- Le LLM peut encore se tromper sur les échecs. Il reçoit les coups légaux, le classement des coups et le jugement de Stockfish, mais personne ne vérifie ses phrases. Un entraîneur doit relire avant tout usage avec des enfants.
- Les vidéos sont trouvées par le nom de l'ouverture, pas par la position affichée. La note de faisabilité étudie ce point.
- YouTube autorise 100 recherches par jour. Les résultats sont gardés en cache dans MongoDB.
- Il n'y a ni compte utilisateur ni limitation de débit : c'est un POC local, à ne pas exposer sur Internet.

## Sources et licences

- Échiquier : [ngx-chess-board](https://github.com/grzegorz103/ngx-chess-board), licence MIT, version fournie par OpenClassrooms.
- Répertoire d'ouvertures : [lichess-org/chess-openings](https://github.com/lichess-org/chess-openings), CC0.
- Articles : fiches rédigées pour ce projet avec l'aide d'une IA. Elles n'ont pas été relues par un entraîneur.
