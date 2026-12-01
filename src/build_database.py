import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CHART = RAW / "tennis_MatchChartingProject"
ATP = RAW / "sackmann_archive" / "atp"
SLAM = RAW / "sackmann_archive" / "slam_pointbypoint"
DB_PATH = ROOT / "data" / "clean" / "tennis.duckdb"


def clean_columns(df):
    df = df.rename(columns={"1st": "first_serve", "2nd": "second_serve"})
    new_names = []
    for col in df.columns:
        name = re.sub(r"[^0-9a-zA-Z]+", "_", col).strip("_").lower()
        new_names.append(name)
    df.columns = new_names
    return df


def read_many(files):
    tables = [pd.read_csv(f, low_memory=False) for f in files]
    return pd.concat(tables, ignore_index=True)


def load_atp_matches():
    files = sorted(ATP.glob("atp_matches_[0-9][0-9][0-9][0-9].csv"))
    df = clean_columns(read_many(files))
    df["tourney_date"] = pd.to_datetime(df["tourney_date"].astype(str), format="%Y%m%d", errors="coerce")
    df["tour"] = "ATP"
    return df


def load_charted_matches():
    df = clean_columns(pd.read_csv(CHART / "charting-m-matches.csv"))
    df["date"] = pd.to_datetime(df["date"].astype(str), format="%Y%m%d", errors="coerce")
    df["tour"] = "ATP"
    return df


def load_charted_points():
    files = sorted(CHART.glob("charting-m-points-*.csv"))
    df = clean_columns(read_many(files))
    df["tour"] = "ATP"
    return df


def slam_tour(match_ids):
    match_number = match_ids.astype(str).str.split("-").str[-1]
    tour = match_number.str[0].map({"1": "ATP", "2": "WTA"})
    tour.loc[match_number.str.startswith("MS")] = "ATP"
    tour.loc[match_number.str.startswith("WS")] = "WTA"
    return tour


def load_slam_matches():
    files = sorted(SLAM.glob("*-matches.csv"))
    df = clean_columns(read_many(files))
    df["tour"] = slam_tour(df["match_id"])
    return df


def load_slam_points():
    files = sorted(SLAM.glob("*-points.csv"))
    df = clean_columns(read_many(files))
    df["tour"] = slam_tour(df["match_id"])
    return df


def save_table(con, name, df):
    for col in df.select_dtypes(include="object").columns:
        df[col] = df[col].astype("string")
    con.register("temp_df", df)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM temp_df")
    con.unregister("temp_df")
    print(f"Saved {name}: {len(df):,} rows")


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))

    save_table(con, "matches", load_atp_matches())
    save_table(con, "charted_matches", load_charted_matches())
    save_table(con, "charted_points", load_charted_points())
    save_table(con, "slam_matches", load_slam_matches())
    save_table(con, "slam_points", load_slam_points())

    con.close()
    print("Database saved to", DB_PATH)


if __name__ == "__main__":
    main()