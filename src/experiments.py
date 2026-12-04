from itertools import product
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from serve_stats import DB_PATH, DEFAULT_SERVE
from win_probability import match_win_prob, set_win_prob, tiebreak_win_prob, win_probability

RESULTS_DIR = Path(__file__).resolve().parent.parent / "data" / "results"
START_DATE = "2012-01-01"
SPLIT_DATE = "2021-01-01"

WINDOWS = [365, 730, 1095]
CUSHIONS = [250, 500, 1000, 2000]
OTHER_SURFACE_WEIGHTS = [0.0, 0.25, 0.5, 0.75, 1.0]

BASELINE = {"window": 730, "cushion": 500, "other_weight": 0.0}


def rolling_sql(window_days):
    frame = f"RANGE BETWEEN INTERVAL {window_days} DAYS PRECEDING AND INTERVAL 1 DAY PRECEDING"
    return f"""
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
        ),
        daily AS (
            SELECT
                player, surface, date,
                SUM(serve_pts) AS sp, SUM(serve_won) AS sw,
                SUM(return_pts) AS rp, SUM(return_won) AS rw
            FROM long
            WHERE serve_pts > 0 AND return_pts > 0
            GROUP BY player, surface, date
        ),
        daily_all AS (
            SELECT player, date, SUM(sp) AS sp, SUM(sw) AS sw, SUM(rp) AS rp, SUM(rw) AS rw
            FROM daily
            GROUP BY player, date
        ),
        player_surface AS (
            SELECT player, surface, date,
                SUM(sp) OVER w AS sp, SUM(sw) OVER w AS sw,
                SUM(rp) OVER w AS rp, SUM(rw) OVER w AS rw
            FROM daily
            WINDOW w AS (PARTITION BY player, surface ORDER BY date {frame})
        ),
        player_all AS (
            SELECT player, date,
                SUM(sp) OVER w AS sp, SUM(sw) OVER w AS sw,
                SUM(rp) OVER w AS rp, SUM(rw) OVER w AS rw
            FROM daily_all
            WINDOW w AS (PARTITION BY player ORDER BY date {frame})
        ),
        tour_surface AS (
            SELECT surface, date, SUM(sp) OVER w AS sp, SUM(sw) OVER w AS sw
            FROM (SELECT surface, date, SUM(sp) AS sp, SUM(sw) AS sw FROM daily GROUP BY surface, date)
            WINDOW w AS (PARTITION BY surface ORDER BY date {frame})
        ),
        tour_all AS (
            SELECT date, SUM(sp) OVER w AS sp, SUM(sw) OVER w AS sw
            FROM (SELECT date, SUM(sp) AS sp, SUM(sw) AS sw FROM daily GROUP BY date)
            WINDOW w AS (ORDER BY date {frame})
        )
        SELECT
            m.tourney_date AS date, m.best_of, m.winner_rank, m.loser_rank,
            ts.sp AS tour_s_pts, ts.sw AS tour_s_won,
            ta.sp AS tour_a_pts, ta.sw AS tour_a_won,
            ws.sp AS w_s_sp, ws.sw AS w_s_sw, ws.rp AS w_s_rp, ws.rw AS w_s_rw,
            wa.sp AS w_a_sp, wa.sw AS w_a_sw, wa.rp AS w_a_rp, wa.rw AS w_a_rw,
            ls.sp AS l_s_sp, ls.sw AS l_s_sw, ls.rp AS l_s_rp, ls.rw AS l_s_rw,
            la.sp AS l_a_sp, la.sw AS l_a_sw, la.rp AS l_a_rp, la.rw AS l_a_rw
        FROM matches m
        LEFT JOIN player_surface ws
            ON ws.player = m.winner_name AND ws.surface = m.surface AND ws.date = m.tourney_date
        LEFT JOIN player_all wa
            ON wa.player = m.winner_name AND wa.date = m.tourney_date
        LEFT JOIN player_surface ls
            ON ls.player = m.loser_name AND ls.surface = m.surface AND ls.date = m.tourney_date
        LEFT JOIN player_all la
            ON la.player = m.loser_name AND la.date = m.tourney_date
        LEFT JOIN tour_surface ts
            ON ts.surface = m.surface AND ts.date = m.tourney_date
        LEFT JOIN tour_all ta
            ON ta.date = m.tourney_date
        WHERE m.tourney_date >= DATE '{START_DATE}'
          AND m.tourney_level IN ('G', 'M', 'A', 'F')
          AND m.surface IN ('Hard', 'Clay', 'Grass')
          AND m.score IS NOT NULL
          AND NOT regexp_matches(m.score, 'RET|W/O|DEF|Def|ABD|unfinished')
    """


def load_window(con, window_days):
    df = con.cursor().execute(rolling_sql(window_days)).df()
    return df.fillna({col: 0 for col in df.columns if col.startswith(("w_", "l_"))})


def edge(won_s, pts_s, avg_s, won_all, pts_all, avg_other, cushion, other_weight):
    """How far above or below average a player is, blending same-surface and other-surface points."""
    won_o = won_all - won_s
    pts_o = pts_all - pts_s
    surface_part = won_s - pts_s * avg_s
    other_part = won_o - pts_o * avg_other
    return (surface_part + other_weight * other_part) / (pts_s + other_weight * pts_o + cushion)


def predict(df, cushion, other_weight):
    avg_s = (df["tour_s_won"] / df["tour_s_pts"]).fillna(DEFAULT_SERVE)
    avg_other = ((df["tour_a_won"] - df["tour_s_won"]) / (df["tour_a_pts"] - df["tour_s_pts"])).fillna(avg_s)

    w_serve = edge(df["w_s_sw"], df["w_s_sp"], avg_s, df["w_a_sw"], df["w_a_sp"], avg_other, cushion, other_weight)
    w_return = edge(df["w_s_rw"], df["w_s_rp"], 1 - avg_s, df["w_a_rw"], df["w_a_rp"], 1 - avg_other, cushion, other_weight)
    l_serve = edge(df["l_s_sw"], df["l_s_sp"], avg_s, df["l_a_sw"], df["l_a_sp"], avg_other, cushion, other_weight)
    l_return = edge(df["l_s_rw"], df["l_s_rp"], 1 - avg_s, df["l_a_rw"], df["l_a_rp"], 1 - avg_other, cushion, other_weight)

    p_winner_serve = (avg_s + w_serve - l_return).round(3)
    p_loser_serve = (avg_s + l_serve - w_return).round(3)
    best_of = np.where(df["best_of"] == 5, 5, 3)

    for function in (match_win_prob, set_win_prob, tiebreak_win_prob):
        function.cache_clear()

    return np.array([
        win_probability(pw, pl, best_of=bo)
        for pw, pl, bo in zip(p_winner_serve, p_loser_serve, best_of)
    ])


def score(p_winner):
    return {
        "brier": ((1 - p_winner) ** 2).mean(),
        "log_loss": -np.log(np.clip(p_winner, 1e-6, 1)).mean(),
        "accuracy": (p_winner > 0.5).mean(),
    }


def main():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    results = []
    data = {}

    for window in WINDOWS:
        print(f"Loading rolling stats for a {window}-day window...")
        df = load_window(con, window)
        is_train = df["date"] < pd.Timestamp(SPLIT_DATE)
        data[window] = (df, is_train)
        train = df[is_train]

        for cushion, other_weight in product(CUSHIONS, OTHER_SURFACE_WEIGHTS):
            scores = score(predict(train, cushion, other_weight))
            results.append({"window": window, "cushion": cushion, "other_weight": other_weight, **scores})
            print(f"  cushion {cushion:>4}, other-surface weight {other_weight:.2f}: "
                  f"Brier {scores['brier']:.4f}, log loss {scores['log_loss']:.4f}")

    results = pd.DataFrame(results).sort_values("log_loss")
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results.to_csv(RESULTS_DIR / "experiments.csv", index=False)

    best = results.iloc[0][["window", "cushion", "other_weight"]].to_dict()
    best["window"] = int(best["window"])
    print("\nTop 5 settings on the training years (2012-2020):")
    print(results.head(5).to_string(index=False))

    print(f"\nFinal check on the test years ({SPLIT_DATE[:4]} onward), which were never used for tuning:")
    for name, settings in [("Old settings", BASELINE), ("Best settings", best)]:
        df, is_train = data[settings["window"]]
        test = df[~is_train]
        scores = score(predict(test, settings["cushion"], settings["other_weight"]))
        print(f"  {name:<14} window {settings['window']}, cushion {settings['cushion']:.0f}, "
              f"other-surface weight {settings['other_weight']:.2f} -> "
              f"accuracy {scores['accuracy']:.1%}, Brier {scores['brier']:.4f}, log loss {scores['log_loss']:.4f}")

    df, is_train = data[BASELINE["window"]]
    test = df[~is_train].dropna(subset=["winner_rank", "loser_rank"])
    print(f"  Higher-ranked player won {(test['winner_rank'] < test['loser_rank']).mean():.1%} of test matches")


if __name__ == "__main__":
    main()