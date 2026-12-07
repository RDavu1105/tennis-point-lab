SHOT_NAMES = {
    "f": "forehand", "b": "backhand",
    "r": "forehand slice", "s": "backhand slice",
    "v": "forehand volley", "z": "backhand volley",
    "o": "overhead", "p": "backhand overhead",
    "u": "forehand drop shot", "y": "backhand drop shot",
    "l": "forehand lob", "m": "backhand lob",
    "h": "forehand half-volley", "i": "backhand half-volley",
    "j": "forehand swinging volley", "k": "backhand swinging volley",
    "t": "trick shot", "q": "unknown shot",
}
SERVE_DIRECTIONS = {"4": "wide", "5": "body", "6": "T", "0": "unknown"}
ERROR_TYPES = {"n": "net", "w": "wide", "d": "deep", "x": "wide and deep", "g": "foot fault", "e": "unknown", "!": "shank"}
SPECIAL_POINTS = {"S": "server", "R": "returner", "P": "returner", "Q": "server"}


def new_shot(code, hitter):
    return {
        "hitter": hitter,
        "code": code,
        "shot": SHOT_NAMES.get(code, "serve"),
        "direction": None,
        "depth": None,
        "approach": False,
        "position": None,
        "stop_volley": False,
        "net_cord": False,
        "error": None,
        "ending": None,
    }


def parse_serve(text):
    """Read the serve at the start of a code. Returns (serve, rest of the text)."""
    i = 0
    while i < len(text) and text[i] == "c":
        i += 1

    serve = new_shot("serve", "server")
    if i < len(text) and text[i] in SERVE_DIRECTIONS:
        serve["direction"] = SERVE_DIRECTIONS[text[i]]
        i += 1
    if i < len(text) and text[i] == "+":
        serve["approach"] = True
        i += 1

    if i < len(text):
        char = text[i]
        if char in ERROR_TYPES:
            serve["error"] = ERROR_TYPES[char]
            serve["ending"] = "fault"
            i += 1
        elif char == "V":
            serve["error"] = "time violation"
            serve["ending"] = "fault"
            i += 1
        elif char == "*":
            serve["ending"] = "ace"
            i += 1
        elif char == "#":
            serve["ending"] = "unreturnable"
            i += 1
    return serve, text[i:]


def parse_rally(text):
    """Read every shot after the serve."""
    shots = []
    for char in text:
        if char in SHOT_NAMES:
            hitter = "returner" if len(shots) % 2 == 0 else "server"
            shots.append(new_shot(char, hitter))
            continue
        if not shots:
            continue
        shot = shots[-1]
        if char.isdigit():
            if shot["direction"] is None and char in "0123":
                shot["direction"] = int(char)
            elif char in "0789":
                shot["depth"] = int(char)
        elif char == "+":
            shot["approach"] = True
        elif char == "-":
            shot["position"] = "net"
        elif char == "=":
            shot["position"] = "baseline"
        elif char == "^":
            shot["stop_volley"] = True
            if shot["code"] in ("v", "z"):
                shot["shot"] = shot["shot"].replace("volley", "drop volley")
        elif char == ";":
            shot["net_cord"] = True
        elif char in ERROR_TYPES:
            shot["error"] = ERROR_TYPES[char]
        elif char == "*":
            shot["ending"] = "winner"
        elif char == "#":
            shot["ending"] = "forced error"
        elif char == "@":
            shot["ending"] = "unforced error"
    return shots


def decode_point(first, second=None):
    """Turn the charted codes for one point into a list of shots and a result."""
    first = "" if first is None else str(first).strip()
    second = "" if second is None else str(second).strip()

    if first in SPECIAL_POINTS:
        return {"serve_number": 1, "shots": [], "outcome": "unknown", "winner": SPECIAL_POINTS[first]}

    serve, rest = parse_serve(first)
    serve_number = 1
    faults = []

    if serve["ending"] == "fault":
        faults.append(serve)
        if not second:
            return {"serve_number": 1, "faults": faults, "shots": [], "outcome": "unknown", "winner": None}
        serve, rest = parse_serve(second)
        serve_number = 2
        if serve["ending"] == "fault":
            faults.append(serve)
            return {"serve_number": 2, "faults": faults, "shots": [], "outcome": "double fault", "winner": "returner"}

    shots = [serve] + parse_rally(rest)
    last = shots[-1]

    if last["ending"] in ("ace", "unreturnable"):
        outcome, winner = last["ending"], "server"
    elif last["ending"] == "winner":
        outcome, winner = "winner", last["hitter"]
    elif last["ending"] in ("forced error", "unforced error"):
        outcome = last["ending"]
        winner = "returner" if last["hitter"] == "server" else "server"
    else:
        outcome, winner = "unknown", None

    return {"serve_number": serve_number, "faults": faults, "shots": shots, "outcome": outcome, "winner": winner}


if __name__ == "__main__":
    examples = [("6f27b1*", None), ("5d", "4s39b3b1w@"), ("4*", None), ("6n", "5x"), ("4+b27v1*", None)]
    for first, second in examples:
        point = decode_point(first, second)
        shots = " -> ".join(
            f"{s['hitter']} {s['shot']}" + (f" ({s['direction']})" if s["direction"] is not None else "")
            for s in point["shots"]
        )
        print(f"{first} | {second}: {point['outcome']}, {point['winner']} wins. {shots}")
