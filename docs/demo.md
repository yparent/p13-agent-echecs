# Scénarios de démonstration

Les positions se chargent d'un clic sous l'échiquier, dans « Partir d'une ouverture ».

| Scénario | Coups | À montrer |
|---|---|---|
| Partie espagnole | 1.e4 e5 2.Cf3 Cc6 3.Fb5 | Nom de l'ouverture, coups théoriques, article |
| Partie italienne | 1.e4 e5 2.Cf3 Cc6 3.Fc4 | Un clic sur un coup théorique le joue |
| Défense sicilienne | 1.e4 c5 | Jouer les deux coups à la souris |
| Gambit dame | 1.d4 d5 2.c4 | Poser la question « Peut-on garder le pion c4 ? » |
| Hors théorie | bouton « Hors théorie » | Stockfish remplace Lichess : score et meilleur coup |

## Par l'API

Sous Windows PowerShell, utiliser `curl.exe`, ou la page http://localhost:8000/docs.

```bash
curl http://localhost:8000/api/v1/status

# Coups théoriques après 1.e4 c5
curl "http://localhost:8000/api/v1/moves/rnbqkbnr/pp1ppppp/8/2p5/4P3/8/PPPP1PPP/RNBQKBNR%20w%20KQkq%20-%200%202"

# Évaluation de la position initiale
curl "http://localhost:8000/api/v1/evaluate/rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR%20w%20KQkq%20-%200%201"

# Recherche dans les articles
curl "http://localhost:8000/api/v1/vector-search?q=attaque%20de%20minorit%C3%A9"

# FEN invalide : erreur 400
curl -i "http://localhost:8000/api/v1/moves/abc"
```

## Montrer que les données survivent

```bash
docker compose down
docker compose up -d
docker compose logs ingest   # « Collection déjà remplie »
curl http://localhost:8000/api/v1/agent/history   # les analyses précédentes sont là
```
