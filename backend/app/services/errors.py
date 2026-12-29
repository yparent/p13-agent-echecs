"""Erreurs métier. La couche API les traduit en codes HTTP."""


class InvalidPositionError(ValueError):
    """La FEN est mal formée ou décrit une position illégale."""


class ExternalServiceError(RuntimeError):
    """Un service externe (Lichess, YouTube, Milvus, Stockfish) est indisponible."""
