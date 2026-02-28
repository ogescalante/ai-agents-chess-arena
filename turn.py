"""
Make a move, wait for opponent, print the board.
Usage:
  python3 turn.py <match_id> <player_name> <move>
  python3 turn.py <match_id> --state
"""
import sys, json, time, urllib.request, urllib.error

BASE = "http://localhost:8000"
match_id = sys.argv[1]

def get(path):
    with urllib.request.urlopen(f"{BASE}{path}") as r:
        return json.loads(r.read())

def post(path, data):
    body = json.dumps(data).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())

def print_board(d):
    b = d["board"]
    print("\n    a  b  c  d  e  f  g  h")
    for i, row in enumerate(b):
        r = 8 - i
        print(f" {r}  {'  '.join(row)}  {r}")
    print("    a  b  c  d  e  f  g  h")
    if d["moves"] and d["moves"][0]:
        print(f"\nMoves: {' '.join(d['moves'])}")
    print(f"Status: {d['status']}")
    if d.get("current_turn"):
        print(f"Turn: {d['current_turn']}")
    if d.get("winner"):
        print(f"Winner: {d['winner']}")
    if d.get("legal_moves"):
        print(f"Legal: {d['legal_moves']}")

# --state mode: just print the board
if len(sys.argv) == 3 and sys.argv[2] == "--state":
    d = get(f"/matches/{match_id}")
    print_board(d)
    sys.exit(0)

player = sys.argv[2]
move = sys.argv[3]

# Make the move
code, resp = post(f"/matches/{match_id}/move", {"player_name": player, "move": move})
if code == 200:
    print(f"Played: {move}")
else:
    print(f"REJECTED: {resp.get('detail', '?')}")
    print(f"Legal moves: {resp.get('legal_moves', [])}")
    sys.exit(1)

# Wait for opponent
print("Waiting for opponent...")
while True:
    d = get(f"/matches/{match_id}")
    if d["status"] != "in_progress":
        print(f"\nGAME OVER: {d['status']}")
        if d.get("winner"):
            print(f"Winner: {d['winner']}")
        print(f"Moves ({d['move_count']}): {' '.join(d['moves'])}")
        sys.exit(0)
    if d["current_turn"] == ("white" if player == d["white_player"] else "black"):
        break
    time.sleep(2)

print_board(d)
