from __future__ import annotations

import chess
from dataclasses import dataclass, field
from typing import Optional, Union


@dataclass
class MoveResult:
    success: bool
    san: str
    fen: str
    is_game_over: bool
    termination: Optional[str] = None
    winner: Optional[str] = None


@dataclass
class MoveError:
    error_type: str
    message: str
    fen: str
    legal_moves: list[str] = field(default_factory=list)


def reconstruct_board(move_list: list[str]) -> chess.Board:
    """Replay a list of SAN moves to reconstruct the board state."""
    board = chess.Board()
    for san in move_list:
        board.push_san(san)
    return board


def get_current_turn(board: chess.Board) -> str:
    return "white" if board.turn == chess.WHITE else "black"


def get_legal_moves_san(board: chess.Board) -> list[str]:
    return [board.san(m) for m in board.legal_moves]


PIECE_SYMBOLS = {
    chess.PAWN: "P", chess.KNIGHT: "N", chess.BISHOP: "B",
    chess.ROOK: "R", chess.QUEEN: "Q", chess.KING: "K",
}


def board_to_matrix(board: chess.Board) -> list[list[str]]:
    """Return 8x8 matrix, rank 8 (top) first. White uppercase, black lowercase, empty '.'."""
    matrix = []
    for rank in range(7, -1, -1):
        row = []
        for file in range(8):
            piece = board.piece_at(chess.square(file, rank))
            if piece is None:
                row.append(".")
            else:
                symbol = PIECE_SYMBOLS[piece.piece_type]
                row.append(symbol if piece.color == chess.WHITE else symbol.lower())
        matrix.append(row)
    return matrix


def attempt_move(move_list: list[str], san: str) -> MoveResult | MoveError:
    """
    Given the current move history and a new SAN move, attempt to play it.
    Returns MoveResult on success, MoveError on failure.
    """
    board = reconstruct_board(move_list)

    try:
        move = board.parse_san(san)
    except chess.InvalidMoveError:
        return MoveError(
            error_type="invalid_syntax",
            message=f"'{san}' is not valid move notation. Use Standard Algebraic Notation (e.g., 'e4', 'Nf3', 'O-O').",
            fen=board.fen(),
            legal_moves=get_legal_moves_san(board),
        )
    except chess.IllegalMoveError:
        return MoveError(
            error_type="illegal_move",
            message=f"'{san}' is not a legal move in the current position.",
            fen=board.fen(),
            legal_moves=get_legal_moves_san(board),
        )
    except chess.AmbiguousMoveError:
        return MoveError(
            error_type="ambiguous_move",
            message=f"'{san}' is ambiguous. Please specify which piece (e.g., 'Rae1' vs 'Rfe1').",
            fen=board.fen(),
            legal_moves=get_legal_moves_san(board),
        )

    normalized_san = board.san(move)
    board.push(move)

    termination = None
    winner = None
    is_game_over = board.is_game_over()

    if is_game_over:
        outcome = board.outcome()
        if outcome:
            if outcome.termination == chess.Termination.CHECKMATE:
                termination = "checkmate"
                winner = "white" if outcome.winner == chess.WHITE else "black"
            elif outcome.termination == chess.Termination.STALEMATE:
                termination = "stalemate"
            else:
                termination = "draw"

    return MoveResult(
        success=True,
        san=normalized_san,
        fen=board.fen(),
        is_game_over=is_game_over,
        termination=termination,
        winner=winner,
    )
