from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    fen: str = Field(
        max_length=100,
        examples=["r1bqkbnr/pppp1ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3"],
    )
    moves: list[str] = Field(
        default=[],
        max_length=300,
        description="Coups joués depuis le début, en UCI. Sert à nommer l'ouverture.",
        examples=[["e2e4", "e7e5", "g1f3", "b8c6", "f1b5"]],
    )
    question: str = Field(default="", max_length=500, examples=["Pourquoi jouer Fb5 ?"])
