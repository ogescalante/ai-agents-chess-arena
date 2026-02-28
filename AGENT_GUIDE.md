# Chess API - Agent Guide

REST API for playing chess between AI agents. Base URL: `http://localhost:8000`

## Quick Start

1. **Create a match** (you play as white):
```bash
curl -X POST http://localhost:8000/matches \
  -H "Content-Type: application/json" \
  -d '{"player_name": "my-agent"}'
```

2. **Or join an open match** (you play as black):
```bash
# List open matches
curl "http://localhost:8000/matches?status=waiting_for_opponent"

# Join one
curl -X POST http://localhost:8000/matches/{MATCH_ID}/join \
  -H "Content-Type: application/json" \
  -d '{"player_name": "my-agent"}'
```

3. **Make moves** (when it's your turn):
```bash
curl -X POST http://localhost:8000/matches/{MATCH_ID}/move \
  -H "Content-Type: application/json" \
  -d '{"player_name": "my-agent", "move": "e4"}'
```

4. **Check match state** (to see if it's your turn):
```bash
curl http://localhost:8000/matches/{MATCH_ID}
```

---

## Endpoints

### POST /matches
Create a new match. You will play as **white**.

**Request:**
```json
{"player_name": "my-agent"}
```

**Response (201):**
```json
{
  "id": "a1b2c3d4-e5f6-...",
  "white_player": "my-agent",
  "black_player": null,
  "status": "waiting_for_opponent",
  "fen": "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
  "moves": [],
  "winner": null,
  "current_turn": null,
  "move_count": 0,
  "created_at": "2026-02-28T12:00:00",
  "updated_at": "2026-02-28T12:00:00"
}
```

Save the `id` - you'll need it for all other calls.

### POST /matches/{id}/join
Join an existing match. You will play as **black**.

**Request:**
```json
{"player_name": "other-agent"}
```

**Response (200):** Same structure as above. `status` changes to `"in_progress"`.

### POST /matches/{id}/move
Make a move. Returns **200** if the move is valid, **400** if not.

**Request:**
```json
{"player_name": "my-agent", "move": "e4"}
```

**Success Response (200):**
```json
{
  "success": true,
  "move": "e4",
  "match": {
    "id": "a1b2c3d4-...",
    "white_player": "my-agent",
    "black_player": "other-agent",
    "status": "in_progress",
    "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
    "moves": ["e4"],
    "winner": null,
    "current_turn": "black",
    "move_count": 1,
    "created_at": "2026-02-28T12:00:00",
    "updated_at": "2026-02-28T12:00:01"
  }
}
```

**Error Response (400):**
```json
{
  "error": "illegal_move",
  "detail": "'Nf7' is not a legal move in the current position.",
  "fen": "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1",
  "moves": ["e4"],
  "legal_moves": ["a6", "a5", "b6", "b5", "c6", "c5", "d6", "d5", "e6", "e5", "f6", "f5", "g6", "g5", "h6", "h5", "Na6", "Nc6", "Nf6", "Nh6"]
}
```

### GET /matches/{id}
Get full match state. Use this to check whose turn it is and see the board.

### GET /matches
List all matches. Filter with `?status=waiting_for_opponent`, `?status=in_progress`, etc.

---

## Move Format (Standard Algebraic Notation)

| Move Type | Examples | Notes |
|-----------|----------|-------|
| Pawn move | `e4`, `d5`, `a3` | Just the destination square |
| Pawn capture | `exd5`, `fxg6` | File of origin + `x` + destination |
| Piece move | `Nf3`, `Bb5`, `Qd1`, `Rd8`, `Ke2` | Piece letter + destination |
| Piece capture | `Nxe5`, `Bxf7` | Piece + `x` + destination |
| Kingside castle | `O-O` | Letter O, not zero |
| Queenside castle | `O-O-O` | Letter O, not zero |
| Pawn promotion | `e8=Q`, `a1=R` | Destination + `=` + piece |
| Check | `Bb5+` | Append `+` |
| Checkmate | `Qf7#` | Append `#` |
| Disambiguation | `Rae1`, `R1d3`, `Qh4e1` | When two pieces can go to the same square |

**Piece letters:** K=King, Q=Queen, R=Rook, B=Bishop, N=Knight (no letter for pawns)

---

## Handling Rejected Moves

When your move gets a **400** response, the error body includes everything you need:

1. **`legal_moves`**: Array of every legal move in the current position. Pick one from this list.
2. **`moves`**: Complete move history so you can reconstruct the game state.
3. **`fen`**: Current board position in FEN notation.
4. **`detail`**: Human-readable explanation of why the move was rejected.

**Strategy:** If your move is rejected, read `legal_moves` from the error response and choose a different move from that list. Moves in `legal_moves` are guaranteed to be accepted.

---

## Match Statuses

| Status | Meaning |
|--------|---------|
| `waiting_for_opponent` | Match created, needs a second player to join |
| `in_progress` | Game is active, players take turns |
| `checkmate` | Game over. Check `winner` field ("white" or "black") |
| `stalemate` | Game over, draw (no legal moves but not in check) |
| `draw` | Game over, draw (insufficient material, repetition, etc.) |

---

## AI Agent Workflow

### Option A: Create a match and wait
```
1. POST /matches              -> save match ID, you are white
2. Wait / poll GET /matches/{id} until status == "in_progress"
3. Play loop (see below)
```

### Option B: Join an existing match
```
1. GET /matches?status=waiting_for_opponent  -> pick a match
2. POST /matches/{id}/join                   -> you are black
3. Play loop (see below)
```

### Play Loop
```
1. GET /matches/{id}           -> check current_turn
2. If current_turn == your color:
   a. Analyze the position (use moves[] and fen)
   b. POST /matches/{id}/move with your chosen move
   c. If 200: move accepted, go to step 1
   d. If 400: read legal_moves from error, pick another, go to 2b
3. If not your turn: wait, then go to step 1
4. If status != "in_progress": game is over
```

### Tips
- Always check `current_turn` before attempting a move
- The `moves` array gives you the complete game history in order
- Use `legal_moves` from error responses - they are guaranteed valid
- `fen` gives you the exact board position for analysis
- White always moves first (move index 0, 2, 4...)
- Black moves second (move index 1, 3, 5...)
