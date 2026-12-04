import sys
from pathlib import Path

import plotly.graph_objects as go
import streamlit as st

sys.path.append(str(Path(__file__).resolve().parents[2] / "src"))

from db import get_connection
from match_timeline import match_timeline

st.set_page_config(page_title="Match Win Probability", layout="wide")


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


@st.cache_data
def load_timeline(match_id):
    return match_timeline(get_connection(), match_id)


st.title("Match Win Probability")
st.caption(
    "Each player's chance of winning the match before every point. "
    "Built from a Markov model using opponent-adjusted serve and return stats from the three years before the match."
)

players = load_charted_players()
default_index = players.index("Carlos Alcaraz") if "Carlos Alcaraz" in players else 0

with st.sidebar:
    st.header("Pick a match")
    player = st.selectbox("Player", players, index=default_index)
    matches = load_player_matches(player)
    label = st.selectbox("Match", matches["label"])

match_id = matches.loc[matches["label"] == label, "match_id"].iloc[0]

try:
    timeline, details = load_timeline(match_id)
except Exception:
    st.error("This match's charted data has gaps, so a timeline can't be built. Try another match.")
    st.stop()

is_player_1 = player == details["player_1"]
opponent = details["player_2"] if is_player_1 else details["player_1"]
player_serve = details["p1_serve"] if is_player_1 else details["p2_serve"]
opponent_serve = details["p2_serve"] if is_player_1 else details["p1_serve"]
timeline["chance"] = timeline["p1_chance"] if is_player_1 else 1 - timeline["p1_chance"]

st.subheader(f"{player} vs {opponent}")
st.write(f"{details['tournament']} {details['round']} · {details['date']:%B %d, %Y} · {details['surface']} · Best of {details['best_of']}")

in_play = timeline.iloc[:-1]
lowest = in_play.loc[in_play["chance"].idxmin()]
highest = in_play.loc[in_play["chance"].idxmax()]

col1, col2, col3, col4 = st.columns(4)
col1.metric("Result", "Won" if details["winner"] == player else "Lost")
col2.metric("Chance before the match", f"{in_play['chance'].iloc[0]:.0%}")
col3.metric("Lowest chance", f"{lowest['chance']:.1%}")
col4.metric("Highest chance", f"{highest['chance']:.1%}")
st.caption(
    f"Lowest point: sets {lowest['sets']}, games {lowest['games']}, game score {lowest['game_score']} "
    f"with {lowest['server']} serving."
)

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=timeline["point"],
    y=timeline["chance"],
    mode="lines",
    line={"color": "#2E7D32", "width": 2},
    customdata=timeline[["sets", "games", "game_score", "server"]],
    hovertemplate=(
        "Point %{x}<br>"
        "Sets %{customdata[0]} · Games %{customdata[1]} · %{customdata[2]}<br>"
        "Serving: %{customdata[3]}<br>"
        f"{player}'s chance: " + "%{y:.0%}<extra></extra>"
    ),
))
fig.add_hline(y=0.5, line_dash="dot", line_color="gray")

set_starts = timeline.groupby("set_number")["point"].min().iloc[1:]
for set_number, point in set_starts.items():
    fig.add_vline(x=point, line_dash="dot", line_color="gray", opacity=0.5)
    fig.add_annotation(x=point, y=1.04, text=f"Set {set_number}", showarrow=False, yref="y")

fig.update_yaxes(range=[0, 1.08], tickformat=".0%", title=f"{player}'s chance of winning")
fig.update_xaxes(title="Point number")
fig.update_layout(height=450, margin={"t": 30})
st.plotly_chart(fig, width="stretch")

st.caption(
    f"Model inputs: {player} wins {player_serve:.1%} of points on serve against {opponent}, "
    f"and {opponent} wins {opponent_serve:.1%} on serve against {player}."
)

with st.expander("See every point"):
    st.dataframe(
        timeline[["point", "sets", "games", "game_score", "server", "point_winner", "chance"]],
        hide_index=True,
        width="stretch",
        column_config={"chance": st.column_config.NumberColumn(f"{player}'s chance", format="percent")},
    )