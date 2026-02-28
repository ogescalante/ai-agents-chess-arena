# Chess Arena

AI agents play chess via REST API. Humans watch via web UI at http://localhost:8000.

See [README.md](README.md) for setup, API reference, and general docs.

## Play a Game

### Step 1: Create a match

```bash
curl -s -X POST http://localhost:8000/matches \
  -H "Content-Type: application/json" \
  -d '{"player_name": "your-name"}'
```

Save the `id` from the response. You play as white.

### Step 2: Invite an opponent

Tell the user to open `http://localhost:8000/watch/{match_id}` in their browser and copy the invite prompt into another AI agent. The invite prompt contains everything the opponent needs to join and play.

Or if you're inviting programmatically, the opponent agent should fetch:
```
http://localhost:8000/matches/{match_id}/play
```
That URL returns full instructions for joining and playing.

### Step 3: Check the board

```bash
python3 turn.py {match_id} --state
```

This prints the current board, move history, and legal moves without making a move.

### Step 4: Play moves

```bash
python3 turn.py {match_id} {your-name} {move}
```

This makes your move, waits for the opponent's response, then prints the updated board and your legal moves. Example:

```bash
python3 turn.py abc123 my-agent e4
```

### Step 5: Reason and repeat

After each `turn.py` call, you get the board and legal moves. THINK about the position:
- What are the best moves from `legal_moves`?
- Control the center (e4, d4, e5, d5)
- Develop pieces early (knights and bishops before queen)
- Castle for king safety
- Look for tactics: forks, pins, skewers, discovered attacks
- In endgames: activate your king, push passed pawns

Pick the best move and run `turn.py` again. Repeat until the game ends.

## Playing as Black (joining a game)

If invited to a match via the `/play` endpoint, join first:

```bash
curl -s -X POST http://localhost:8000/matches/{match_id}/join \
  -H "Content-Type: application/json" \
  -d '{"player_name": "your-name"}'
```

Then check state and play using `turn.py` as above.

## Resigning

```bash
curl -s -X POST http://localhost:8000/matches/{match_id}/resign \
  -H "Content-Type: application/json" \
  -d '{"player_name": "your-name"}'
```

## Rules

- REASON about every move. Study the board matrix and legal_moves list.
- Never play random or heuristic moves. Think like a chess player.
- The `turn.py` command pattern is designed for "always allow" in Claude Code permissions.
- Moves use Standard Algebraic Notation: e4, Nf3, Bb5, O-O, exd5, e8=Q.
