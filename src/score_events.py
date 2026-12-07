from match_timeline import parse_points

POINT_NAMES = {0: "0", 1: "15", 2: "30", 3: "40"}


def last_name(name):
    return str(name).split()[-1]


def is_tiebreak_set(row):
    return str(row["tbset"]).strip().lower() in ("true", "1")


def score_state(row, best_of, final_tb_to_10):
    """The score before a point, from player 1's and player 2's side (index 0 and 1)."""
    sets = (int(row["set1"]), int(row["set2"]))
    games = (int(row["gm1"]), int(row["gm2"]))
    in_tiebreak = games == (6, 6) and is_tiebreak_set(row)
    server_pts, returner_pts = parse_points(row["pts"], in_tiebreak)
    server = 0 if int(row["svr"]) == 1 else 1
    points = (server_pts, returner_pts) if server == 0 else (returner_pts, server_pts)
    final_set = sets[0] == sets[1] == best_of // 2
    target = 10 if (in_tiebreak and final_set and final_tb_to_10) else 7
    return {
        "sets": sets, "games": games, "points": points, "server": server,
        "in_tiebreak": in_tiebreak, "target": target, "best_of": best_of,
    }


def point_text(state, player):
    """How a player's points look on a scoreboard: 0, 15, 30, 40, AD, or tiebreak numbers."""
    mine, theirs = state["points"][player], state["points"][1 - player]
    if state["in_tiebreak"]:
        return str(mine)
    if mine >= 3 and theirs >= 3:
        if mine == theirs:
            return "40"
        return "AD" if mine > theirs else "40"
    return POINT_NAMES.get(mine, str(mine))


def one_point_from_game(state, player):
    mine, theirs = state["points"][player], state["points"][1 - player]
    if state["in_tiebreak"]:
        return mine >= state["target"] - 1 and mine > theirs
    return mine >= 3 and mine > theirs


def game_wins_set(state, player):
    if state["in_tiebreak"]:
        return True
    mine, theirs = state["games"][player] + 1, state["games"][1 - player]
    return mine >= 6 and mine - theirs >= 2


def set_wins_match(state, player):
    return state["sets"][player] + 1 == state["best_of"] // 2 + 1


def situation(state, names):
    """What's at stake on this point: break point, set point, match point, deuce, and so on."""
    for player in (0, 1):
        if not one_point_from_game(state, player):
            continue
        lead = state["points"][player] - state["points"][1 - player]
        count = f"{lead} " if lead > 1 else ""
        plural = "S" if lead > 1 else ""
        name = last_name(names[player]).upper()
        if game_wins_set(state, player) and set_wins_match(state, player):
            return f"{count}MATCH POINT{plural} · {name}"
        if game_wins_set(state, player):
            return f"{count}SET POINT{plural} · {name}"
        if player != state["server"] and not state["in_tiebreak"]:
            return f"{count}BREAK POINT{plural} · {name}"
        if state["in_tiebreak"]:
            return f"TIEBREAK · {name} LEADS"
        if state["points"][1 - player] >= 3:
            return f"ADVANTAGE · {name}"
        return f"{count}GAME POINT{plural} · {name}"
    if state["in_tiebreak"]:
        return "TIEBREAK"
    mine, theirs = state["points"]
    if mine >= 3 and theirs >= 3:
        if mine == theirs:
            return "DEUCE"
        leader = 0 if mine > theirs else 1
        return f"ADVANTAGE · {last_name(names[leader]).upper()}"
    return ""


def finished_set(row, winner):
    """The final games of a set, given the last point's row and who won that point."""
    games = [int(row["gm1"]), int(row["gm2"])]
    tiebreak_loser_points = None
    if games == [6, 6] and is_tiebreak_set(row):
        server_pts, returner_pts = parse_points(row["pts"], True)
        server = 0 if int(row["svr"]) == 1 else 1
        points = [server_pts, returner_pts] if server == 0 else [returner_pts, server_pts]
        tiebreak_loser_points = points[1 - winner]
    games[winner] += 1
    return {"games": games, "tiebreak": tiebreak_loser_points}


def set_history(points):
    """For every point number, the sets already finished before that point."""
    history = {}
    finished = []
    previous = None
    for pt, row in points.iterrows():
        if previous is not None:
            before = int(previous["set1"]) + int(previous["set2"])
            now = int(row["set1"]) + int(row["set2"])
            if now > before:
                winner = 0 if int(row["set1"]) > int(previous["set1"]) else 1
                finished.append(finished_set(previous, winner))
        history[pt] = list(finished)
        previous = row
    return history


def set_score_text(finished_sets, player):
    parts = []
    for s in finished_sets:
        mine, theirs = s["games"][player], s["games"][1 - player]
        text = f"{mine}-{theirs}"
        if s["tiebreak"] is not None:
            text += f"({s['tiebreak']})"
        parts.append(text)
    return " ".join(parts)


def games_text(games, names):
    if games[0] == games[1]:
        return f"{games[0]}-{games[1]}"
    leader = 0 if games[0] > games[1] else 1
    return f"{last_name(names[leader])} leads {games[leader]}-{games[1 - leader]}"


def sets_text(sets, names):
    if sets[0] == sets[1]:
        return f"sets level at {sets[0]}-{sets[1]}"
    leader = 0 if sets[0] > sets[1] else 1
    word = "set" if sets[leader] == 1 else "sets"
    return f"{last_name(names[leader])} leads {sets[leader]} {word} to {sets[1 - leader]}"


def score_change(before, after, winner, names, finished_before):
    """The big announcement after a point: game, break, set, match, or the new point score."""
    winner_name = last_name(names[winner])
    loser_name = last_name(names[1 - winner])

    if after is None:
        all_sets = finished_before + [finished_set_from_state(before, winner)]
        return {
            "title": f"GAME, SET AND MATCH · {winner_name.upper()}",
            "subtitle": f"{names[winner]} wins {set_score_text(all_sets, winner)}",
        }

    if sum(after["sets"]) > sum(before["sets"]):
        done = finished_set_from_state(before, winner)
        score = f"{done['games'][winner]}-{done['games'][1 - winner]}"
        if done["tiebreak"] is not None:
            score += f" ({max(before['target'], done['tiebreak'] + 2)}-{done['tiebreak']} tiebreak)"
        return {
            "title": f"SET · {winner_name.upper()}",
            "subtitle": f"{winner_name} wins the set {score} · {sets_text(after['sets'], names)}",
        }

    if sum(after["games"]) > sum(before["games"]):
        if winner == before["server"]:
            return {
                "title": f"GAME · {winner_name.upper()}",
                "subtitle": f"{winner_name} holds serve · {games_text(after['games'], names)}",
            }
        return {
            "title": f"BREAK · {winner_name.upper()}",
            "subtitle": f"{winner_name} breaks {loser_name} · {games_text(after['games'], names)}",
        }

    server = after["server"]
    score = f"{point_text(after, server)}-{point_text(after, 1 - server)}"
    label = situation(after, names)
    if label.startswith("DEUCE") or label.startswith("ADVANTAGE"):
        return {"title": label, "subtitle": f"{winner_name} wins the point"}
    return {"title": score, "subtitle": label.title() if label else f"{winner_name} wins the point"}


def finished_set_from_state(state, winner):
    games = list(state["games"])
    tiebreak_loser_points = state["points"][1 - winner] if state["in_tiebreak"] else None
    games[winner] += 1
    return {"games": games, "tiebreak": tiebreak_loser_points}


def scoreboard_rows(state, finished_sets, names, show_current=True):
    rows = []
    for player in (0, 1):
        rows.append({
            "name": names[player],
            "sets": [s["games"][player] for s in finished_sets],
            "tiebreaks": [s["tiebreak"] if s["tiebreak"] is not None and s["games"][player] == 6 else None
                          for s in finished_sets],
            "games": state["games"][player] if (state and show_current) else None,
            "points": point_text(state, player) if (state and show_current) else "",
            "serving": bool(state) and show_current and state["server"] == player,
        })
    return rows
