import streamlit as st

from db import get_connection


@st.cache_data
def load_charted_players():
    sql = """
        SELECT name
        FROM (
            SELECT player_1 AS name FROM charted_matches
            UNION ALL
            SELECT player_2 AS name FROM charted_matches
        )
        GROUP BY name
        HAVING COUNT(*) >= 5
        ORDER BY name
    """
    return get_connection().cursor().execute(sql).df()["name"].tolist()


@st.cache_data
def load_player_matches(player):
    sql = """
        SELECT
            match_id, date, tournament, round,
            CASE WHEN player_1 = $player THEN player_2 ELSE player_1 END AS opponent
        FROM charted_matches
        WHERE (player_1 = $player OR player_2 = $player) AND date IS NOT NULL
        ORDER BY date DESC
    """
    df = get_connection().cursor().execute(sql, {"player": player}).df()
    df["label"] = (
        df["date"].dt.strftime("%b %d, %Y") + " · "
        + df["tournament"].fillna("") + " " + df["round"].fillna("")
        + " vs " + df["opponent"].fillna("")
    )
    return df


def pick_match():
    """Sidebar player and match pickers. Returns (player, match_id)."""
    players = load_charted_players()
    default_index = players.index("Carlos Alcaraz") if "Carlos Alcaraz" in players else 0

    with st.sidebar:
        st.header("Pick a match")
        player = st.selectbox("Player", players, index=default_index)
        matches = load_player_matches(player)
        label = st.selectbox("Match", matches["label"])

    match_id = matches.loc[matches["label"] == label, "match_id"].iloc[0]
    return player, match_id
