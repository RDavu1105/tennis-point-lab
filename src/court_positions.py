HALF_LENGTH = 11.885
HALF_WIDTH = 4.115
SERVICE_LINE = 6.40

NET_SHOTS = {"v", "z", "o", "p", "j", "k"}
MID_COURT_SHOTS = {"h", "i"}
DROP_SHOTS = {"u", "y"}
LOBS = {"l", "m"}
OVERHEADS = {"o", "p"}

BOUNCE_CARRY = {"serve": 6.0, "u": 1.2, "y": 1.2, "r": 2.5, "s": 2.5, "l": 2.5, "m": 2.5}
DEFAULT_CARRY = 3.5
MAX_DEPTH = 12.8

SERVE_X = {"wide": 3.4, "body": 2.0, "T": 0.4, "unknown": 2.0}
RETURN_DEPTH_Y = {7: 4.5, 8: 7.5, 9: 10.3, 0: 9.0}


def side_of(hitter, server_at_bottom):
    """-1 if this player is at the bottom of the court, +1 if at the top."""
    server_side = -1 if server_at_bottom else 1
    return server_side if hitter == "server" else -server_side


def serve_positions(serve, server_side, deuce_court):
    """Where the server stands and where the serve lands."""
    returner_side = -server_side
    server_right = -server_side
    returner_right = -returner_side

    stand_x = (0.8 if deuce_court else -0.8) * server_right
    start = (stand_x, server_side * 12.3)

    box_sign = returner_right if deuce_court else -returner_right
    x = SERVE_X.get(serve["direction"], 2.0) * box_sign
    y = returner_side * 5.6

    if serve["error"] == "net":
        y = 0.0
    elif serve["error"] in ("deep", "wide and deep"):
        y = returner_side * (SERVICE_LINE + 0.8)
    if serve["error"] in ("wide", "wide and deep"):
        x = (HALF_WIDTH + 0.6) * (1 if x >= 0 else -1)
    return start, (x, y)


def rally_target(shot, receiver_side, is_return):
    """Where a rally shot lands on the other player's side."""
    receiver_right = -receiver_side
    x_by_direction = {1: 2.9 * receiver_right, 2: 0.0, 3: -2.9 * receiver_right}
    x = x_by_direction.get(shot["direction"], 0.0)

    if is_short(shot):
        depth = 2.8
    elif shot["code"] in LOBS:
        depth = 10.8
    elif is_return and shot["depth"] in RETURN_DEPTH_Y:
        depth = RETURN_DEPTH_Y[shot["depth"]]
    else:
        depth = 9.3
    y = receiver_side * depth

    if shot["error"] == "net":
        y = 0.0
    elif shot["error"] in ("deep", "wide and deep"):
        y = receiver_side * (HALF_LENGTH + 0.9)
    if shot["error"] in ("wide", "wide and deep"):
        x = (HALF_WIDTH + 0.7) * (1 if x >= 0 else -1)
    return x, y


def is_short(shot):
    return shot["code"] in DROP_SHOTS or shot.get("stop_volley", False)


def contact_y(shot, hitter_side, previous_shot, previous_landing_y):
    """How far from the net the player hits the ball, based on where the last ball bounced."""
    position = shot.get("position")
    if position == "net" or (shot["code"] in NET_SHOTS and position != "baseline"):
        return hitter_side * 3.5
    landing_depth = abs(previous_landing_y)
    if shot["code"] in MID_COURT_SHOTS:
        return hitter_side * min(landing_depth + 0.4, MAX_DEPTH)
    carry = 1.2 if is_short(previous_shot) else BOUNCE_CARRY.get(previous_shot["code"], DEFAULT_CARRY)
    return hitter_side * min(landing_depth + carry, MAX_DEPTH)


def point_path(decoded, server_at_bottom, deuce_court):
    """Every serve and shot in the point, with where it was hit from and where it landed."""
    faults = decoded.get("faults", [])
    shots = decoded["shots"]
    server_side = side_of("server", server_at_bottom)
    path = []

    for number, fault in enumerate(faults, start=1):
        start, landing = serve_positions(fault, server_side, deuce_court)
        path.append({**fault, "from": start, "to": landing, "serve_number": number, "fault": True})

    if not shots:
        return path

    start, landing = serve_positions(shots[0], server_side, deuce_court)
    path.append({**shots[0], "from": start, "to": landing, "serve_number": len(faults) + 1, "fault": False})

    for i, shot in enumerate(shots[1:], start=1):
        hitter_side = side_of(shot["hitter"], server_at_bottom)
        previous = path[-1]
        previous_landing = previous["to"]
        hit_from = (previous_landing[0], contact_y(shot, hitter_side, previous, previous_landing[1]))
        landing = rally_target(shot, -hitter_side, is_return=(i == 1))
        path.append({**shot, "from": hit_from, "to": landing, "fault": False})

    for current, following in zip(path, path[1:]):
        if following["code"] in OVERHEADS and current["code"] not in LOBS and not current["fault"]:
            current["lofted"] = True
        hit_in_the_air = following["code"] in NET_SHOTS and following.get("position") != "baseline"
        if hit_in_the_air and not current["fault"]:
            current["to"] = (following["from"][0], following["from"][1])
            current["volleyed"] = True
    return path
