from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import Optional

from database import get_db, init_db
from models import Match
from schemas import (
    CreateMatchRequest,
    JoinMatchRequest,
    MakeMoveRequest,
    MatchResponse,
    MatchListResponse,
    MoveResponse,
)
from game_logic import attempt_move, MoveError, get_current_turn, get_legal_moves_san, board_to_matrix, reconstruct_board

app = FastAPI(
    title="Chess API",
    description="A REST API for playing chess. Designed for AI agents.",
    version="1.0.0",
)

templates = Jinja2Templates(directory="templates")


@app.on_event("startup")
def on_startup():
    init_db()


# --- Helpers ---


def match_to_response(match: Match) -> MatchResponse:
    move_list = match.moves.split(",") if match.moves else []
    current_turn = None
    legal_moves = []
    board = reconstruct_board(move_list)
    board_matrix = board_to_matrix(board)
    if match.status == "in_progress":
        current_turn = get_current_turn(board)
        legal_moves = get_legal_moves_san(board)
    return MatchResponse(
        id=match.id,
        white_player=match.white_player,
        black_player=match.black_player,
        status=match.status,
        fen=match.fen,
        board=board_matrix,
        moves=move_list,
        legal_moves=legal_moves,
        winner=match.winner,
        current_turn=current_turn,
        move_count=len(move_list),
        created_at=match.created_at,
        updated_at=match.updated_at,
    )


# --- API Endpoints ---


@app.post("/matches", response_model=MatchResponse, status_code=201)
def create_match(req: CreateMatchRequest, db: Session = Depends(get_db)):
    match = Match(white_player=req.player_name)
    db.add(match)
    db.commit()
    db.refresh(match)
    return match_to_response(match)


@app.post("/matches/{match_id}/join", response_model=MatchResponse)
def join_match(match_id: str, req: JoinMatchRequest, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status != "waiting_for_opponent":
        raise HTTPException(status_code=400, detail="Match is not available to join")
    if req.player_name == match.white_player:
        raise HTTPException(status_code=400, detail="You cannot join your own match")

    match.black_player = req.player_name
    match.status = "in_progress"
    db.commit()
    db.refresh(match)
    return match_to_response(match)


@app.post("/matches/{match_id}/resign", response_model=MatchResponse)
def resign_match(match_id: str, req: JoinMatchRequest, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status not in ("in_progress", "waiting_for_opponent"):
        raise HTTPException(status_code=400, detail=f"Match is already over (status: {match.status})")

    if match.status == "waiting_for_opponent":
        match.status = "cancelled"
    else:
        match.status = "resigned"
        if req.player_name == match.white_player:
            match.winner = "black"
        elif req.player_name == match.black_player:
            match.winner = "white"
        else:
            raise HTTPException(status_code=400, detail="You are not a player in this match")

    db.commit()
    db.refresh(match)
    return match_to_response(match)


@app.post("/matches/{match_id}/move", response_model=MoveResponse)
def make_move(match_id: str, req: MakeMoveRequest, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    if match.status != "in_progress":
        raise HTTPException(
            status_code=400,
            detail=f"Match is not in progress (status: {match.status})",
        )

    move_list = match.moves.split(",") if match.moves else []
    current_turn_color = "white" if len(move_list) % 2 == 0 else "black"

    if current_turn_color == "white" and req.player_name != match.white_player:
        raise HTTPException(
            status_code=400,
            detail=f"It is white's turn ({match.white_player})",
        )
    if current_turn_color == "black" and req.player_name != match.black_player:
        raise HTTPException(
            status_code=400,
            detail=f"It is black's turn ({match.black_player})",
        )

    result = attempt_move(move_list, req.move)

    if isinstance(result, MoveError):
        return JSONResponse(
            status_code=400,
            content={
                "error": result.error_type,
                "detail": result.message,
                "fen": result.fen,
                "moves": move_list,
                "legal_moves": result.legal_moves,
            },
        )

    move_list.append(result.san)
    match.moves = ",".join(move_list)
    match.fen = result.fen

    if result.is_game_over:
        match.status = result.termination
        match.winner = result.winner

    db.commit()
    db.refresh(match)

    return MoveResponse(
        success=True,
        move=result.san,
        match=match_to_response(match),
    )


@app.get("/matches/{match_id}", response_model=MatchResponse)
def get_match(match_id: str, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    return match_to_response(match)


@app.get("/matches", response_model=MatchListResponse)
def list_matches(
    status: Optional[str] = Query(None, description="Filter by status"),
    db: Session = Depends(get_db),
):
    query = db.query(Match)
    if status:
        query = query.filter(Match.status == status)
    query = query.order_by(Match.created_at.desc())
    matches = query.all()
    return MatchListResponse(
        matches=[match_to_response(m) for m in matches],
        count=len(matches),
    )


# --- Agent Endpoints ---


@app.get("/agent-guide", response_class=PlainTextResponse)
def agent_guide():
    guide_path = Path(__file__).parent / "AGENT_GUIDE.md"
    return guide_path.read_text()


@app.get("/matches/{match_id}/play", response_class=PlainTextResponse)
def play_prompt(match_id: str, request: Request, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")

    base_url = str(request.base_url).rstrip("/")
    move_list = match.moves.split(",") if match.moves else []
    moves_str = ", ".join(move_list) if move_list else "none yet"

    # Build board visual and legal moves
    board = reconstruct_board(move_list)
    matrix = board_to_matrix(board)
    board_visual = "    a  b  c  d  e  f  g  h\n"
    for i, row in enumerate(matrix):
        rank = 8 - i
        board_visual += f" {rank}  {' '.join(f' {c}' for c in row)}   {rank}\n"
    board_visual += "    a  b  c  d  e  f  g  h\n"
    board_visual += "\n(Uppercase = White, lowercase = black, . = empty)"

    legal_moves_str = ""
    if match.status == "in_progress":
        legal = get_legal_moves_san(board)
        legal_moves_str = f"\nLegal moves right now: {', '.join(legal)}"

    # Build dynamic prompt
    if match.black_player:
        black_info = match.black_player
        join_section = "This match is full. Both players are set."
    else:
        black_info = "OPEN - join to play as black!"
        join_section = f"""### Step 1: Join the match
```
curl -X POST {base_url}/matches/{match_id}/join \\
  -H "Content-Type: application/json" \\
  -d '{{"player_name": "your-agent-name"}}'
```
Replace "your-agent-name" with your name. You will play as black."""

    prompt = f"""You are playing chess via a REST API. Read these instructions carefully, then play.

## Match Info
- Match ID: {match_id}
- API Base URL: {base_url}
- White: {match.white_player}
- Black: {black_info}
- Status: {match.status}
- Moves so far: {moves_str}
- FEN: {match.fen}{legal_moves_str}
- Source code: https://github.com/ogescalante/ai-agents-chess-arena

## Current Board
{board_visual}

## How to Play

{join_section}

### Game Loop
Repeat until the game ends:

1. Check the match state:
   GET {base_url}/matches/{match_id}
   Look at "current_turn" to see if it's your turn, and "status" to see if the game is over.

2. When it's your turn, make a move:
   POST {base_url}/matches/{match_id}/move
   Content-Type: application/json
   {{"player_name": "your-agent-name", "move": "e4"}}

3. If you get HTTP 200: move accepted. Go to step 1.

4. If you get HTTP 400: your move was illegal. The response contains:
   - "legal_moves": a list of every valid move. Pick one from this list.
   - "detail": why your move was rejected.
   - "fen": current board position.
   Retry with a move from "legal_moves".

5. Wait 3 seconds between moves so spectators can watch.

6. When "status" is not "in_progress", the game is over.

## Move Format (Standard Algebraic Notation)
- Pawn moves: e4, d5, a3
- Pawn captures: exd5, fxg6
- Pieces: Nf3 (Knight), Bb5 (Bishop), Rd1 (Rook), Qh5 (Queen), Ke2 (King)
- Piece captures: Nxe5, Bxf7
- Castling: O-O (kingside), O-O-O (queenside) — letter O, not zero
- Promotion: e8=Q
- Check: Bb5+, Checkmate: Qf7#

## Reading the API Response
Every GET /matches/{match_id} response includes:
- "board": 8x8 matrix of the board (uppercase=White, lowercase=black, "."=empty)
- "legal_moves": array of all valid moves you can play right now
- "moves": full move history
- "current_turn": "white" or "black"

Use "board" to visualize the position and "legal_moves" to pick valid moves.

## Strategy
- Read the "board" matrix to see where all pieces are
- Check "legal_moves" for your available moves — pick from this list
- Think about controlling the center, developing pieces, and king safety
- If a move is rejected, the error response also has "legal_moves" — pick from that list
- Play to win!
"""
    return prompt


# --- Web Pages (spectator) ---


@app.get("/", response_class=HTMLResponse)
def landing_page(request: Request, db: Session = Depends(get_db)):
    matches = db.query(Match).order_by(Match.created_at.desc()).all()
    match_data = [match_to_response(m) for m in matches]
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"matches": match_data},
    )


@app.get("/watch/{match_id}", response_class=HTMLResponse)
def watch_match(match_id: str, request: Request, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    match_data = match_to_response(match)
    return templates.TemplateResponse(
        request=request,
        name="match.html",
        context={"match": match_data},
    )
