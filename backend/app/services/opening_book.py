"""Répertoire d'ouvertures local (jeu de données lichess-org/chess-openings, licence CC0).

Il sert à deux choses :
- nommer une position, ou la dernière position connue d'une partie ;
- fournir des coups théoriques de secours quand l'API Lichess ne répond pas.
"""

import csv
from collections import defaultdict
from functools import lru_cache

import chess

from app.config import DATA_DIR


class OpeningBook:
    def __init__(self, folder=DATA_DIR / "openings"):
        self.names: dict[str, dict] = {}
        # position -> coup UCI -> nombre de lignes répertoriées qui passent par ce coup
        self.continuations: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for path in sorted(folder.glob("*.tsv")):
            with path.open(encoding="utf-8", newline="") as handle:
                for row in csv.DictReader(handle, delimiter="\t"):
                    self._add_line(row)

    def _add_line(self, row: dict) -> None:
        board = chess.Board()
        for token in row["pgn"].split():
            if token.endswith("."):
                continue
            key = board.epd()
            move = board.push_san(token)
            self.continuations[key][move.uci()] += 1
        self.names[board.epd()] = {"eco": row["eco"], "name": row["name"]}

    def name_of(self, board: chess.Board) -> dict | None:
        return self.names.get(board.epd())

    def last_known_opening(self, boards: list[chess.Board]) -> dict | None:
        """Nom le plus précis rencontré en remontant la partie depuis la fin."""
        return next((name for b in reversed(boards) if (name := self.name_of(b))), None)

    def moves_from(self, board: chess.Board, top: int) -> list[dict]:
        lines = self.continuations.get(board.epd(), {})
        ranked = sorted(lines.items(), key=lambda item: -item[1])[:top]
        return [
            {"uci": uci, "san": board.san(chess.Move.from_uci(uci)), "lines": count}
            for uci, count in ranked
        ]


@lru_cache
def get_book() -> OpeningBook:
    return OpeningBook()
