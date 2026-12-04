from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from experiments import load_window, predict
from serve_stats import CUSHION, DB_PATH, OTHER_SURFACE_WEIGHT, WINDOW_DAYS

RESULTS_DIR = Path(__file__).resolve().parent.parent / "data" / "results"


def build_predictions(con):
    df = load_window(con, WINDOW_DAYS)
    df["p_winner"] = predict(df, CUSHION, OTHER_SURFACE_WEIGHT)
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
    print(f"Settings: {WINDOW_DAYS}-day window, cushion {CUSHION}, other-surface weight {OTHER_SURFACE_WEIGHT}")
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