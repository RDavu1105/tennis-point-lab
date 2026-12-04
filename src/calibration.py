from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from serve_stats import CUSHION, DEFAULT_SERVE, DB_PATH
from win_probability import match_win_prob, set_win_prob, tiebreak_win_prob, win_probability

RESULTS_DIR = Path(__file__).resolve().parent.parent / "data" / "results"
START_DATE = "2012-01-01"
WINDOW_DAYS = 730

ROLLING_SQL = f"""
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
    player_rolling AS (
        SELECT
            player, surface, date,
            SUM(sp) OVER w AS serve_pts,
            SUM(sw) OVER w AS serve_won,
            SUM(rp) OVER w AS return_pts,
            SUM(rw) OVER w AS return_won
        FROM daily
        WINDOW w AS (
            PARTITION BY player, surface
            ORDER BY date
            RANGE BETWEEN INTERVAL {WINDOW_DAYS} DAYS PRECEDING AND INTERVAL 1 DAY PRECEDING
        )
    ),
    tour_daily AS (
        SELECT surface, date, SUM(sp) AS sp, SUM(sw) AS sw
        FROM daily
        GROUP BY surface, date
    ),
    tour_rolling AS (
        SELECT
            surface, date,
            SUM(sp) OVER w AS tour_serve_pts,
            SUM(sw) OVER w AS tour_serve_won
        FROM tour_daily
        WINDOW w AS (
            PARTITION BY surface
            ORDER BY date
            RANGE BETWEEN INTERVAL {WINDOW_DAYS} DAYS PRECEDING AND INTERVAL 1 DAY PRECEDING
        )
    )
    SELECT
        m.tourney_date AS date, m.surface, m.best_of,
        m.winner_name, m.loser_name, m.winner_rank, m.loser_rank,
        t.tour_serve_pts, t.tour_serve_won,
        w.serve_pts AS w_serve_pts, w.serve_won AS w_serve_won,
        w.return_pts AS w_return_pts, w.return_won AS w_return_won,
        l.serve_pts AS l_serve_pts, l.serve_won AS l_serve_won,
        l.return_pts AS l_return_pts, l.return_won AS l_return_won
    FROM matches m
    LEFT JOIN player_rolling w
        ON w.player = m.winner_name AND w.surface = m.surface AND w.date = m.tourney_date
    LEFT JOIN player_rolling l
        ON l.player = m.loser_name AND l.surface = m.surface AND l.date = m.tourney_date
    LEFT JOIN tour_rolling t
        ON t.surface = m.surface AND t.date = m.tourney_date
    WHERE m.tourney_date >= DATE '{START_DATE}'
      AND m.tourney_level IN ('G', 'M', 'A', 'F')
      AND m.surface IN ('Hard', 'Clay', 'Grass')
      AND m.score IS NOT NULL
      AND NOT regexp_matches(m.score, 'RET|W/O|DEF|Def|ABD|unfinished')
"""


def clear_model_memory():
    for function in (match_win_prob, set_win_prob, tiebreak_win_prob):
        function.cache_clear()


def cushioned(won, played, average):
    return (won.fillna(0) + CUSHION * average) / (played.fillna(0) + CUSHION)


def build_predictions(con):
    df = con.cursor().execute(ROLLING_SQL).df()

    avg_serve = (df["tour_serve_won"] / df["tour_serve_pts"]).fillna(DEFAULT_SERVE)
    avg_return = 1 - avg_serve

    w_serve = cushioned(df["w_serve_won"], df["w_serve_pts"], avg_serve)
    w_return = cushioned(df["w_return_won"], df["w_return_pts"], avg_return)
    l_serve = cushioned(df["l_serve_won"], df["l_serve_pts"], avg_serve)
    l_return = cushioned(df["l_return_won"], df["l_return_pts"], avg_return)

    df["p_winner_serve"] = (w_serve - (l_return - avg_return)).round(3)
    df["p_loser_serve"] = (l_serve - (w_return - avg_return)).round(3)
    df["best_of"] = np.where(df["best_of"] == 5, 5, 3)

    chances = []
    for i, (pw, pl, bo) in enumerate(zip(df["p_winner_serve"], df["p_loser_serve"], df["best_of"])):
        if i % 5000 == 0:
            clear_model_memory()
        chances.append(win_probability(pw, pl, best_of=bo))
    df["p_winner"] = chances
    return df


def summarize(df):
    n = len(df)
    model_accuracy = (df["p_winner"] > 0.5).mean()

    ranked = df.dropna(subset=["winner_rank", "loser_rank"])
    rank_accuracy = (ranked["winner_rank"] < ranked["loser_rank"]).mean()

    brier = ((1 - df["p_winner"]) ** 2).mean()
    log_loss = -np.log(df["p_winner"].clip(1e-6, 1)).mean()

    favorite_chance = np.maximum(df["p_winner"], 1 - df["p_winner"])
    favorite_won = df["p_winner"] > 0.5
    bins = pd.cut(favorite_chance, bins=np.arange(0.5, 1.0001, 0.05), include_lowest=True)

    table = (
        pd.DataFrame({"bin": bins, "predicted": favorite_chance, "won": favorite_won})
        .groupby("bin", observed=True)
        .agg(matches=("won", "size"), predicted=("predicted", "mean"), actual=("won", "mean"))
        .reset_index()
    )
    table["bin"] = table["bin"].astype(str)

    summary = {
        "matches": n,
        "model_accuracy": model_accuracy,
        "rank_accuracy": rank_accuracy,
        "brier_score": brier,
        "log_loss": log_loss,
    }
    return summary, table


def main():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    print("Building predictions for every match since", START_DATE, "...")
    df = build_predictions(con)
    summary, table = summarize(df)

    print(f"\nMatches tested: {summary['matches']:,}")
    print(f"Model picked the winner:          {summary['model_accuracy']:.1%}")
    print(f"Higher-ranked player won:         {summary['rank_accuracy']:.1%}")
    print(f"Brier score (lower is better):    {summary['brier_score']:.4f}")
    print(f"Log loss (lower is better):       {summary['log_loss']:.4f}")

    print("\nCalibration: when the model gave the favorite this chance, how often did they win?")
    print(table.to_string(index=False, formatters={
        "predicted": "{:.1%}".format,
        "actual": "{:.1%}".format,
    }))

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(RESULTS_DIR / "calibration_bins.csv", index=False)
    pd.DataFrame([summary]).to_csv(RESULTS_DIR / "calibration_summary.csv", index=False)
    print("\nSaved results to", RESULTS_DIR)


if __name__ == "__main__":
    main()