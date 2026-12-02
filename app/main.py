from pathlib import Path

import duckdb
import plotly.express as px
import requests
import streamlit as st

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "clean" / "tennis.duckdb"
DB_URL = "https://github.com/RDavu1105/tennis-point-lab/releases/download/data-v1/tennis.duckdb"

LEVEL_NAMES = {
    "G": "Grand Slam",
    "M": "Masters 1000",
    "A": "ATP Tour",
    "F": "Tour Finals",
    "D": "Davis Cup",
    "O": "Olympics",
}

st.set_page_config(page_title="Tennis Point Lab", layout="wide")


def download_database():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp_path = DB_PATH.with_suffix(".part")
    with requests.get(DB_URL, stream=True, timeout=60) as response:
        response.raise_for_status()
        with open(temp_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
    temp_path.rename(DB_PATH)


@st.cache_resource(show_spinner="Downloading the database (first launch only)...")
def get_connection():
    if not DB_PATH.exists():
        download_database()
    return duckdb.connect(str(DB_PATH), read_only=True)


@st.cache_data
def load_players():
    sql = """
        SELECT name
        FROM (
            SELECT winner_name AS name FROM matches
            UNION ALL
            SELECT loser_name AS name FROM matches
        )
        GROUP BY name
        HAVING COUNT(*) >= 20
        ORDER BY name
    """
    return get_connection().cursor().execute(sql).df()["name"].tolist()


@st.cache_data
def load_matches(player):
    sql = """
        SELECT
            tourney_date AS date,
            tourney_name AS tournament,
            tourney_level AS level,
            surface,
            round,
            CASE WHEN winner_name = $player THEN loser_name ELSE winner_name END AS opponent,
            CASE WHEN winner_name = $player THEN loser_rank ELSE winner_rank END AS opponent_rank,
            score,
            winner_name = $player AS won
        FROM matches
        WHERE winner_name = $player OR loser_name = $player
        ORDER BY tourney_date DESC
    """
    df = get_connection().cursor().execute(sql, {"player": player}).df()
    df["level"] = df["level"].map(LEVEL_NAMES).fillna(df["level"])
    df["year"] = df["date"].dt.year
    df["result"] = df["won"].map({True: "Win", False: "Loss"})
    return df


st.title("Tennis Point Lab")
st.caption("Career explorer for every ATP player. Data by Jeff Sackmann / Tennis Abstract (CC BY-NC-SA 4.0).")
last_date = get_connection().cursor().execute("SELECT MAX(tourney_date) FROM matches").fetchone()[0]
st.caption(f"Match data includes tournaments starting through {last_date:%B %d, %Y}.")

players = load_players()
default_index = players.index("Carlos Alcaraz") if "Carlos Alcaraz" in players else 0

with st.sidebar:
    st.header("Filters")
    player = st.selectbox("Player", players, index=default_index)
    matches = load_matches(player)

    first_year = int(matches["year"].min())
    last_year = int(matches["year"].max())
    if first_year < last_year:
        years = st.slider("Years", first_year, last_year, (first_year, last_year))
    else:
        years = (first_year, last_year)

    surface_options = sorted(matches["surface"].dropna().unique())
    surfaces = st.multiselect("Surface", surface_options, default=surface_options)

    level_options = sorted(matches["level"].dropna().unique())
    levels = st.multiselect("Tournament level", level_options, default=level_options)

filtered = matches[
    matches["year"].between(years[0], years[1])
    & matches["surface"].isin(surfaces)
    & matches["level"].isin(levels)
]

if filtered.empty:
    st.warning("No matches fit these filters. Try widening them.")
    st.stop()

played = len(filtered)
wins = int(filtered["won"].sum())
titles = int(((filtered["round"] == "F") & filtered["won"] & (filtered["level"] != "Davis Cup")).sum())

col1, col2, col3, col4 = st.columns(4)
col1.metric("Matches", played)
col2.metric("Record", f"{wins}-{played - wins}")
col3.metric("Win rate", f"{wins / played:.0%}")
col4.metric("Titles", titles)

left, right = st.columns(2)

with left:
    st.subheader("Win rate by surface")
    by_surface = filtered.groupby("surface")["won"].agg(["mean", "count"]).reset_index()
    by_surface.columns = ["surface", "win_rate", "matches"]
    fig = px.bar(by_surface, x="surface", y="win_rate", text="matches", range_y=[0, 1])
    fig.update_traces(texttemplate="%{text} matches", textposition="outside")
    fig.update_yaxes(tickformat=".0%", title="Win rate")
    st.plotly_chart(fig, width="stretch")

with right:
    st.subheader("Wins and losses by year")
    by_year = filtered.groupby(["year", "result"]).size().reset_index(name="matches")
    fig = px.bar(
        by_year, x="year", y="matches", color="result",
        color_discrete_map={"Win": "#2E7D32", "Loss": "#C62828"},
    )
    fig.update_xaxes(dtick=1, title="")
    st.plotly_chart(fig, width="stretch")

st.subheader("Most played opponents")
h2h = filtered.groupby("opponent")["won"].agg(["count", "sum"]).reset_index()
h2h.columns = ["Opponent", "Played", "Won"]
h2h["Lost"] = h2h["Played"] - h2h["Won"]
h2h["Win rate"] = (h2h["Won"] / h2h["Played"]).map("{:.0%}".format)
st.dataframe(
    h2h.sort_values("Played", ascending=False).head(10),
    hide_index=True, width="stretch",
)

st.subheader("All matches")
st.dataframe(
    filtered[["date", "tournament", "level", "surface", "round", "opponent", "opponent_rank", "result", "score"]],
    hide_index=True, width="stretch",
    column_config={"date": st.column_config.DateColumn("Date", format="MMM D, YYYY")},
)