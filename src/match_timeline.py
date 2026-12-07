import pandas as pd

from serve_stats import WINDOW_DAYS, matchup_serve_probs
from win_probability import win_probability

GAME_POINTS = {"0": 0, "15": 1, "30": 2, "40": 3, "AD": 4}
SLAMS = {"Australian Open", "Roland Garros", "Wimbledon", "US Open"}


def parse_points(pts, in_tiebreak):
    """Turn a score like '30-40' or '5-3' into (server points, returner points)."""
    server, returner = str(pts).split("-")
    if in_tiebreak:
        return int(server), int(returner)
    return GAME_POINTS[server], GAME_POINTS[returner]


def load_match(con, match_id):
    info = con.cursor().execute(
        "SELECT * FROM charted_matches WHERE match_id = $id", {"id": match_id}
    ).df().iloc[0]
    points = con.cursor().execute(
        "SELECT * FROM charted_points WHERE match_id = $id ORDER BY pt", {"id": match_id}
    ).df()
    return info, points


def match_timeline(con, match_id, days=WINDOW_DAYS):
    """Player 1's chance of winning the match before every point."""
    info, points = load_match(con, match_id)
    player_1, player_2 = info["player_1"], info["player_2"]
    if pd.notna(info["best_of"]) and str(info["best_of"]) in ("3", "5"):
        best_of = int(info["best_of"])
    else:
        best_of = 5 if info["tournament"] in SLAMS else 3
    sets_needed = best_of // 2 + 1
    final_set_tb_to_10 = info["final_tb"] == "A"

    p1, p2 = matchup_serve_probs(con, player_1, player_2, info["surface"], info["date"].date(), days)

    rows = []
    for point in points.itertuples():
        if pd.isna(point.pts) or pd.isna(point.gm1) or pd.isna(point.gm2):
            continue

        sets_1, sets_2 = int(point.set1), int(point.set2)
        if max(sets_1, sets_2) >= sets_needed:
            continue
        games_1, games_2 = int(point.gm1), int(point.gm2)
        p1_serving = int(point.svr) == 1
        tiebreak_set = str(point.tbset).strip().lower() in ("true", "1")
        in_tiebreak = games_1 == 6 and games_2 == 6 and tiebreak_set

        try:
            server_pts, returner_pts = parse_points(point.pts, in_tiebreak)
        except (ValueError, KeyError):
            continue

        if p1_serving:
            points_1, points_2 = server_pts, returner_pts
        else:
            points_1, points_2 = returner_pts, server_pts

        if not tiebreak_set and min(games_1, games_2) >= 5:
            shift = min(games_1, games_2) - 5
            games_1 -= shift
            games_2 -= shift

        final_set = sets_1 == sets_2 == best_of // 2
        tiebreak_to = 10 if (in_tiebreak and final_set and final_set_tb_to_10) else 7

        chance = win_probability(
            p1, p2, sets_1, sets_2, games_1, games_2, points_1, points_2,
            p1_serving, best_of, tiebreak_to,
        )

        rows.append({
            "point": int(point.pt),
            "sets": f"{int(point.set1)}-{int(point.set2)}",
            "games": f"{int(point.gm1)}-{int(point.gm2)}",
            "game_score": point.pts,
            "server": player_1 if p1_serving else player_2,
            "point_winner": player_1 if int(point.ptwinner) == 1 else player_2,
            "set_number": sets_1 + sets_2 + 1,
            "p1_chance": chance,
        })

    timeline = pd.DataFrame(rows)
    match_winner = timeline["point_winner"].iloc[-1]
    final_row = {
        "point": timeline["point"].iloc[-1] + 1,
        "sets": "Final", "games": "", "game_score": "", "server": "",
        "point_winner": "", "set_number": timeline["set_number"].iloc[-1],
        "p1_chance": 1.0 if match_winner == player_1 else 0.0,
    }
    timeline = pd.concat([timeline, pd.DataFrame([final_row])], ignore_index=True)

    details = {
        "player_1": player_1,
        "player_2": player_2,
        "p1_serve": p1,
        "p2_serve": p2,
        "winner": match_winner,
        "tournament": info["tournament"],
        "round": info["round"],
        "date": info["date"],
        "surface": info["surface"],
        "best_of": best_of,
    }
    return timeline, details
