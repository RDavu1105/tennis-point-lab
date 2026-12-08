import hashlib
import random

HALF_LENGTH = 11.885
HALF_WIDTH = 4.115
SERVICE_LINE = 6.40

NET_SHOTS = {"v", "z", "o", "p", "j", "k"}
MID_COURT_SHOTS = {"h", "i"}
DROP_SHOTS = {"u", "y"}
LOBS = {"l", "m"}
OVERHEADS = {"o", "p"}
VOLLEYS = {"v", "z"}
OVERHEAD_DEPTH = 8.0
DEEP_OVERHEAD = 9.0
FIRST_VOLLEY_DEPTH = 5.5
CLOSEST_VOLLEY = 3.0
VOLLEY_STEP = 2.0
FORWARD_LIMIT = 9.5
NET_DEPTH = 3.5
APPROACH_DEPTH = 7.5
SHORT_LANDING = 2.3
PUSHED_DEEP = 10.8

BOUNCE_CARRY = {"serve": 6.0, "u": 1.2, "y": 1.2, "r": 2.5, "s": 2.5, "l": 2.5, "m": 2.5}
DEFAULT_CARRY = 3.5
MAX_DEPTH = 12.8

SERVE_X = {"wide": 3.4, "body": 2.0, "T": 0.4, "unknown": 2.0}
RETURN_DEPTH_Y = {7: 4.5, 8: 7.5, 9: 10.3, 0: 9.0}
RETURN_SPREAD = {7: (3.5, 6.4, 4.5), 8: (6.4, 9.2, 7.5), 9: (9.2, 11.4, 10.3), 0: (6.0, 11.0, 9.0)}


def side_of(hitter, server_at_bottom):
    """-1 if this player is at the bottom of the court, +1 if at the top."""
    server_side = -1 if server_at_bottom else 1
    return server_side if hitter == "server" else -server_side


def shot_random(seed, label):
    """A random number generator for one exact shot.

    The data only says which third of the court a ball went to, so we spread landings around
    realistic spots. Seeding with the match, point and shot means a replay looks the same every time.
    """
    if seed is None:
        return None
    digest = hashlib.md5(f"{seed}|{label}".encode()).hexdigest()
    return random.Random(int(digest[:12], 16))


def pick(rng, low, high, usual):
    """A value between low and high, most often near usual. Without a seed, always usual."""
    if rng is None:
        return usual
    return rng.triangular(low, high, min(max(usual, low), high))


SERVE_SPREAD = {"wide": (3.0, 3.95, 3.4), "body": (1.3, 2.5, 2.0), "T": (0.1, 1.0, 0.4), "unknown": (0.3, 3.8, 2.0)}


def serve_positions(serve, server_side, deuce_court, rng=None):
    """Where the server stands and where the serve lands."""
    returner_side = -server_side
    server_right = -server_side
    returner_right = -returner_side

    stand_x = (0.8 if deuce_court else -0.8) * server_right
    start = (stand_x, server_side * 12.3)

    box_sign = returner_right if deuce_court else -returner_right
    x = pick(rng, *SERVE_SPREAD.get(serve["direction"], SERVE_SPREAD["unknown"])) * box_sign
    y = returner_side * pick(rng, 4.6, 6.25, 5.6)

    if serve["error"] == "net":
        y = 0.0
    elif serve["error"] in ("deep", "wide and deep"):
        y = returner_side * (SERVICE_LINE + pick(rng, 0.15, 1.2, 0.8))
    if serve["error"] in ("wide", "wide and deep"):
        x = (HALF_WIDTH + pick(rng, 0.1, 1.0, 0.6)) * (1 if x >= 0 else -1)
    return start, (x, y)


def rally_target(shot, receiver_side, is_return, rng=None):
    """Where a rally shot lands on the other player's side."""
    receiver_right = -receiver_side
    if shot["direction"] in (1, 3):
        x = pick(rng, 1.9, 3.9, 2.9) * (1 if shot["direction"] == 1 else -1) * receiver_right
    else:
        x = pick(rng, -1.3, 1.3, 0.0)

    if shot.get("push_deep"):
        depth = pick(rng, 10.0, 11.4, PUSHED_DEEP)
    elif is_short(shot):
        depth = pick(rng, 1.5, 4.0, 2.8)
    elif shot["code"] in LOBS:
        depth = pick(rng, 9.5, 11.5, 10.8)
    elif is_return and shot["depth"] in RETURN_SPREAD:
        depth = pick(rng, *RETURN_SPREAD[shot["depth"]])
    elif shot["code"] in VOLLEYS or shot["code"] in MID_COURT_SHOTS:
        depth = pick(rng, 5.5, 10.5, 8.5)
    elif shot["approach"]:
        depth = pick(rng, 8.5, 11.3, 10.0)
    else:
        depth = pick(rng, 7.6, 11.3, 9.3)
    y = receiver_side * depth

    if shot["error"] == "net":
        y = 0.0
    elif shot["error"] in ("deep", "wide and deep"):
        y = receiver_side * (HALF_LENGTH + pick(rng, 0.15, 1.6, 0.9))
    if shot["error"] in ("wide", "wide and deep"):
        x = (HALF_WIDTH + pick(rng, 0.1, 1.2, 0.7)) * (1 if x >= 0 else -1)
    return x, y


def is_short(shot):
    return shot["code"] in DROP_SHOTS or shot.get("stop_volley", False)


def baseline_depth(shot, previous_shot, previous_landing_y):
    """Depth for a shot hit after the bounce: where the last ball bounced plus how far it carried."""
    landing_depth = abs(previous_landing_y)
    if shot["code"] in MID_COURT_SHOTS:
        return min(landing_depth + 0.4, MAX_DEPTH)
    carry = 1.2 if is_short(previous_shot) else BOUNCE_CARRY.get(previous_shot["code"], DEFAULT_CARRY)
    return min(landing_depth + carry, MAX_DEPTH)


def contact_depth(shot, previous_shot, previous_landing_y, own_last_depth):
    """How far from the net a player hits the ball, and whether they take it out of the air.

    own_last_depth is how far from the net this player was on their last shot, so players
    who are already moving forward keep moving forward instead of jumping back to a fixed spot.
    """
    position = shot.get("position")
    code = shot["code"]
    coming_from_back = own_last_depth >= FORWARD_LIMIT

    if position == "baseline":
        return baseline_depth(shot, previous_shot, previous_landing_y), False
    if code in OVERHEADS:
        depth = DEEP_OVERHEAD if previous_shot["code"] in LOBS else OVERHEAD_DEPTH
        return depth, True
    if code in NET_SHOTS or (position == "net" and not coming_from_back):
        if coming_from_back:
            return FIRST_VOLLEY_DEPTH, True
        return max(CLOSEST_VOLLEY, own_last_depth - VOLLEY_STEP), True
    if position == "net":
        return NET_DEPTH, False
    return baseline_depth(shot, previous_shot, previous_landing_y), False


def point_path(decoded, server_at_bottom, deuce_court, seed=None):
    """Every serve and shot in the point, with where it was hit from and where it landed."""
    faults = decoded.get("faults", [])
    shots = decoded["shots"]
    server_side = side_of("server", server_at_bottom)
    path = []

    for number, fault in enumerate(faults, start=1):
        start, landing = serve_positions(fault, server_side, deuce_court, shot_random(seed, f"fault{number}"))
        path.append({**fault, "from": start, "to": landing, "serve_number": number, "fault": True})

    if not shots:
        return path

    start, landing = serve_positions(shots[0], server_side, deuce_court, shot_random(seed, "serve"))
    path.append({**shots[0], "from": start, "to": landing, "serve_number": len(faults) + 1, "fault": False})

    last_depth = {"server": 12.3, "returner": 12.7}
    if shots[0]["approach"]:
        last_depth["server"] = APPROACH_DEPTH

    for i, shot in enumerate(shots[1:], start=1):
        hitter_side = side_of(shot["hitter"], server_at_bottom)
        previous = path[-1]
        previous_landing = previous["to"]
        depth, in_air = contact_depth(shot, previous, previous_landing[1], last_depth[shot["hitter"]])
        last_depth[shot["hitter"]] = min(depth, APPROACH_DEPTH) if shot["approach"] else depth
        hit_from = (previous_landing[0], hitter_side * depth)
        landing = rally_target(shot, -hitter_side, is_return=(i == 1), rng=shot_random(seed, i))
        path.append({**shot, "from": hit_from, "to": landing, "fault": False, "in_air": in_air})

    for index, (current, following) in enumerate(zip(path, path[1:])):
        if current["fault"]:
            continue
        if following["code"] in OVERHEADS and current["code"] not in LOBS:
            current["lofted"] = True

        if following.get("in_air"):
            current["to"] = (following["from"][0], following["from"][1])
            current["volleyed"] = True
            if following["code"] not in OVERHEADS and abs(current["from"][1]) < 7:
                current["low"] = True
                following["low"] = True
        elif following.get("position") == "net" and not current.get("push_deep"):
            side = 1 if current["to"][1] > 0 else -1
            depth = pick(shot_random(seed, f"short{index}"), 1.6, 3.2, SHORT_LANDING)
            current["to"] = (current["to"][0], side * depth)
            current["short_landing"] = True
    return path
