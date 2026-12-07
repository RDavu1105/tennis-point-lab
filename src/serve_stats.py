from datetime import date, timedelta
from pathlib import Path

import duckdb

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "clean" / "tennis.duckdb"

WINDOW_DAYS = 1095
CUSHION = 500
OTHER_SURFACE_WEIGHT = 0.25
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
      AND date >= $start
      AND date < $end
"""


def _sum_points(con, start, end, surface=None, player=None):
    sql = POINTS_SQL
    params = {"start": start, "end": end}
    if surface is not None:
        sql += " AND surface = $surface"
        params["surface"] = surface
    if player is not None:
        sql += " AND player = $player"
        params["player"] = player
    row = con.cursor().execute(sql, params).fetchone()
    return [value or 0 for value in row]


def tour_averages(con, surface, end, days=WINDOW_DAYS):
    """Tour average serve % on this surface and on all other surfaces."""
    start = end - timedelta(days=days)
    s_pts, s_won, _, _ = _sum_points(con, start, end, surface=surface)
    a_pts, a_won, _, _ = _sum_points(con, start, end)

    avg_surface = s_won / s_pts if s_pts else DEFAULT_SERVE
    other_pts = a_pts - s_pts
    avg_other = (a_won - s_won) / other_pts if other_pts else avg_surface
    return avg_surface, avg_other


def _edge(won_s, pts_s, avg_s, won_all, pts_all, avg_other):
    """Points above average per point, blending same-surface and other-surface points."""
    won_o = won_all - won_s
    pts_o = pts_all - pts_s
    surface_part = won_s - pts_s * avg_s
    other_part = won_o - pts_o * avg_other
    return (surface_part + OTHER_SURFACE_WEIGHT * other_part) / (pts_s + OTHER_SURFACE_WEIGHT * pts_o + CUSHION)


def player_rates(con, player, surface, end, days=WINDOW_DAYS):
    start = end - timedelta(days=days)
    avg_serve, avg_other = tour_averages(con, surface, end, days)

    s_sp, s_sw, s_rp, s_rw = _sum_points(con, start, end, surface=surface, player=player)
    a_sp, a_sw, a_rp, a_rw = _sum_points(con, start, end, player=player)

    serve_edge = _edge(s_sw, s_sp, avg_serve, a_sw, a_sp, avg_other)
    return_edge = _edge(s_rw, s_rp, 1 - avg_serve, a_rw, a_rp, 1 - avg_other)

    return {
        "serve": avg_serve + serve_edge,
        "return": (1 - avg_serve) + return_edge,
        "serve_points": int(s_sp),
        "avg_serve": avg_serve,
    }


def matchup_serve_probs(con, player_a, player_b, surface, end, days=WINDOW_DAYS):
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
        stats = player_rates(con, "Carlos Alcaraz", surface, end)
        print(
            f"Alcaraz on {surface}: wins {stats['serve']:.1%} on serve, "
            f"{stats['return']:.1%} on return "
            f"(tour average on serve: {stats['avg_serve']:.1%}, "
            f"{stats['serve_points']} serve points)"
        )

    pa, pb = matchup_serve_probs(con, "Carlos Alcaraz", "Jannik Sinner", "Hard", end)
    print(f"\nAlcaraz vs Sinner on hard: Alcaraz wins {pa:.1%} on serve, Sinner wins {pb:.1%} on serve")
