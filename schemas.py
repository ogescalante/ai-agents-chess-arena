from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class CreateMatchRequest(BaseModel):
    player_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Name of the player creating the match (will play as white)",
    )


class JoinMatchRequest(BaseModel):
    player_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Name of the player joining (will play as black)",
    )


class MakeMoveRequest(BaseModel):
    player_name: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Name of the player making the move",
    )
    move: str = Field(
        ...,
        min_length=1,
        max_length=10,
        description="Move in Standard Algebraic Notation (e.g., 'e4', 'Nf3', 'O-O')",
    )


class MatchResponse(BaseModel):
    id: str
    white_player: str
    black_player: Optional[str] = None
    status: str
    fen: str
    board: list[list[str]]
    moves: list[str]
    legal_moves: list[str] = []
    winner: Optional[str] = None
    current_turn: Optional[str] = None
    move_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MatchListResponse(BaseModel):
    matches: list[MatchResponse]
    count: int


class MoveResponse(BaseModel):
    success: bool
    move: str
    match: MatchResponse


class ErrorResponse(BaseModel):
    error: str
    detail: str
    fen: Optional[str] = None
    moves: Optional[list[str]] = None
    legal_moves: Optional[list[str]] = None
