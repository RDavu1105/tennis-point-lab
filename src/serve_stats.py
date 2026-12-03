from datetime import date, timedelta
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "clean" / "tennis.duckdb"

CUSHION = 500
DEFAULT_SERVE = 0.64

POINTS_SQL = """
    WITH long AS (
        SELECT
            tourney_date AS date, surface, winner_name AS player,
            w_svpt AS serve_pts, w_1stwon + w_2ndwon AS serve_won,
            l_svpt AS return_pts, l_svpt - (l_1stwon + l_2ndwon) AS return_won
        FROM matches
        UNION ALL
        SELECT
            tourney_date, surface, loser_name,
            l_svpt, l_1stwon + l_2ndwon,
            w_svpt, w_svpt - (w_1stwon + w_2ndwon)
        FROM matches
    )
    SELECT
        SUM(serve_pts) AS serve_pts,
        SUM(serve_won) AS serve_won,
        SUM(return_pts) AS return_pts,
        SUM(return_won) AS return_won
    FROM long
    WHERE serve_pts > 0
      AND return_pts > 0
      AND surface = $surface
      AND date >= $start
      AND date < $end
"""


def _sum_points(con, surface, start, end, player=None):
    sql = POINTS_SQL
    params = {"surface": surface, "start": start, "end": end}
    if player is not None:
        sql += " AND player = $player"
        params["player"] = player
    return con.cursor().execute(sql, params).fetchone()


def tour_average(con, surface, end, days=365):
    start = end - timedelta(days=days)
    serve_pts, serve_won, _, _ = _sum_points(con, surface, start, end)
    if not serve_pts:
        return DEFAULT_SERVE
    return serve_won / serve_pts


def player_rates(con, player, surface, end, days=365):
    start = end - timedelta(days=days)
    avg_serve = tour_average(con, surface, end, days)
    avg_return = 1 - avg_serve

    serve_pts, serve_won, return_pts, return_won = _sum_points(con, surface, start, end, player)
    serve_pts = serve_pts or 0
    serve_won = serve_won or 0
    return_pts = return_pts or 0
    return_won = return_won or 0

    serve_rate = (serve_won + CUSHION * avg_serve) / (serve_pts + CUSHION)
    return_rate = (return_won + CUSHION * avg_return) / (return_pts + CUSHION)

    return {
        "serve": serve_rate,
        "return": return_rate,
        "serve_points": int(serve_pts),
        "avg_serve": avg_serve,
    }


def matchup_serve_probs(con, player_a, player_b, surface, end, days=365):
    a = player_rates(con, player_a, surface, end, days)
    b = player_rates(con, player_b, surface, end, days)
    avg_serve = a["avg_serve"]
    avg_return = 1 - avg_serve

    pa = a["serve"] - (b["return"] - avg_return)
    pb = b["serve"] - (a["return"] - avg_return)
    return pa, pb


if __name__ == "__main__":
    con = duckdb.connect(str(DB_PATH), read_only=True)
    end = date(2026, 5, 31)

    for surface in ["Hard", "Clay", "Grass"]:
        stats = player_rates(con, "Carlos Alcaraz", surface, end, days=730)
        print(
            f"Alcaraz on {surface}: wins {stats['serve']:.1%} on serve, "
            f"{stats['return']:.1%} on return "
            f"(tour average on serve: {stats['avg_serve']:.1%}, "
            f"{stats['serve_points']} serve points)"
        )

    pa, pb = matchup_serve_probs(con, "Carlos Alcaraz", "Jannik Sinner", "Hard", end, days=730)
    print(f"\nAlcaraz vs Sinner on hard: Alcaraz wins {pa:.1%} on serve, Sinner wins {pb:.1%} on serve")