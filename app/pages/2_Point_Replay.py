import sys
from pathlib import Path

import streamlit as st

sys.path.append(str(Path(__file__).resolve().parents[2] / "src"))

from court_animation import render_point
from court_positions import point_path
from db import get_connection
from decode_points import decode_point
from match_picker import pick_match
from match_timeline import load_match, match_timeline, parse_points

st.set_page_config(page_title="Point Replay", layout="wide")

SERVE_WORDS = {"wide": "out wide", "body": "into the body", "T": "down the T"}
DEPTH_WORDS = {7: "short", 8: "mid-depth", 9: "deep"}
OUTCOME_BANNERS = {
    "ace": "ACE",
    "unreturnable": "UNRETURNABLE SERVE",
    "winner": "WINNER",
    "unforced error": "UNFORCED ERROR",
    "forced error": "FORCED ERROR",
    "double fault": "DOUBLE FAULT",
}


@st.cache_data
def load_point_data(match_id):
    timeline, details = match_timeline(get_connection(), match_id)
    info, points = load_match(get_connection(), match_id)
    hands = {"player_1": info["pl_1_hand"], "player_2": info["pl_2_hand"]}
    return timeline, details, points, hands


def is_deuce_court(row):
    tiebreak_set = str(row["tbset"]).strip().lower() in ("true", "1")
    in_tiebreak = int(row["gm1"]) == 6 and int(row["gm2"]) == 6 and tiebreak_set
    try:
        server_pts, returner_pts = parse_points(row["pts"], in_tiebreak)
    except (ValueError, KeyError):
        return True
    return (server_pts + returner_pts) % 2 == 0


def clean(value):
    return None if value != value else value


def shot_text(shot, names, hands):
    """A title and a detail line describing one shot."""
    hitter = names[shot["hitter"]]
    receiver = "returner" if shot["hitter"] == "server" else "server"

    if shot["shot"] == "serve":
        title = f"{hitter} · {'1st' if shot['serve_number'] == 1 else '2nd'} serve"
        parts = [SERVE_WORDS.get(shot["direction"], "")]
        if shot["approach"]:
            parts.append("serve and volley")
    else:
        title = f"{hitter} · {shot['shot'].capitalize()}"
        parts = []
        if shot["direction"] == 2:
            parts.append("down the middle")
        elif shot["direction"] in (1, 3):
            to_forehand = (shot["direction"] == 1) == (hands[receiver] != "L")
            last_name = names[receiver].split()[-1]
            parts.append(f"to {last_name}'s {'forehand' if to_forehand else 'backhand'} side")
        if shot["depth"] in DEPTH_WORDS:
            parts.append(DEPTH_WORDS[shot["depth"]])
        if shot["approach"]:
            parts.append("approach shot")

    if shot["ending"] in ("winner", "ace", "unreturnable"):
        parts.append(shot["ending"].upper())
    elif shot["ending"] in ("forced error", "unforced error", "fault"):
        parts.append(shot["ending"] + (f" ({shot['error']})" if shot["error"] else ""))
    return title, " · ".join(p for p in parts if p)


st.title("Point Replay")
st.caption(
    "Watch any charted point play out shot by shot. Shot types, directions, and depths come from the "
    "Match Charting Project. Court positions are approximate zones, and the animation's ball speed is "
    "for viewing only, not measured."
)

player, match_id = pick_match()

try:
    timeline, details, points, raw_hands = load_point_data(match_id)
except Exception:
    st.error("This match's charted data has gaps, so it can't be replayed. Try another match.")
    st.stop()

is_player_1 = player == details["player_1"]
chance = timeline["p1_chance"] if is_player_1 else 1 - timeline["p1_chance"]
timeline = timeline.assign(chance=chance, swing=chance.shift(-1) - chance).iloc[:-1]
points = points.set_index("pt")
timeline = timeline[timeline["point"].isin(points.index)]

timeline["label"] = (
    "Point " + timeline["point"].astype(str)
    + " · Sets " + timeline["sets"] + " · Games " + timeline["games"]
    + " · " + timeline["game_score"].astype(str) + " · " + timeline["server"] + " serving"
)
labels = timeline["label"].tolist()
biggest = int(timeline["swing"].abs().values.argmax())

st.subheader(f"{details['player_1']} vs {details['player_2']}")
st.write(f"{details['tournament']} {details['round']} · {details['date']:%B %d, %Y} · {details['surface']}")

point_key = f"point_{match_id}"
if st.session_state.get(point_key) not in labels:
    st.session_state[point_key] = labels[biggest]


def move(step):
    position = labels.index(st.session_state[point_key])
    new_position = max(0, min(len(labels) - 1, position + step))
    st.session_state[point_key] = labels[new_position]


label = st.selectbox("Point (starts on the point that swung the match the most)", labels, key=point_key)
position = labels.index(label)
is_first = position == 0
is_last = position == len(labels) - 1

prev_col, count_col, next_col = st.columns([1, 2, 1])
prev_col.button("◀ Previous point", on_click=move, args=(-1,), disabled=is_first, key="prev_top")
count_col.markdown(f"<div style='text-align: center; padding-top: 6px;'>Point {position + 1} of {len(labels)}</div>",
                   unsafe_allow_html=True)
next_col.button("Next point ▶", on_click=move, args=(1,), disabled=is_last, key="next_top")
chosen = timeline.iloc[labels.index(label)]
row = points.loc[chosen["point"]]

server_is_p1 = int(row["svr"]) == 1
names = {
    "server": details["player_1"] if server_is_p1 else details["player_2"],
    "returner": details["player_2"] if server_is_p1 else details["player_1"],
}
hands = {
    "server": raw_hands["player_1"] if server_is_p1 else raw_hands["player_2"],
    "returner": raw_hands["player_2"] if server_is_p1 else raw_hands["player_1"],
}
decoded = decode_point(clean(row["first_serve"]), clean(row["second_serve"]))
path = point_path(decoded, server_at_bottom=server_is_p1, deuce_court=is_deuce_court(row))

if not path:
    st.warning("This point wasn't fully charted, so there's nothing to replay.")
    st.stop()

after = chosen["chance"] + chosen["swing"]
winner_name = names[decoded["winner"]] if decoded["winner"] else "Unknown"

col1, col2, col3 = st.columns(3)
col1.metric("Point won by", winner_name)
col2.metric("How it ended", decoded["outcome"].capitalize())
col3.metric(f"{player}'s chance", f"{after:.0%}", f"{chosen['swing'] * 100:+.1f} points")

rally_length = sum(1 for shot in path if not shot["fault"])
shots_for_animation = []
rally_number = 0
for shot in path:
    title, detail = shot_text(shot, names, hands)
    if shot["fault"]:
        counter = f"{'1ST' if shot['serve_number'] == 1 else '2ND'} SERVE"
    else:
        rally_number += 1
        counter = f"SHOT {rally_number} OF {rally_length}"
    shots_for_animation.append({
        "hitter": shot["hitter"],
        "code": shot["code"],
        "error": shot["error"],
        "approach": shot["approach"],
        "fault": shot["fault"],
        "counter": counter,
        "from": list(shot["from"]),
        "to": list(shot["to"]),
        "title": title,
        "detail": detail,
    })

banner = OUTCOME_BANNERS.get(decoded["outcome"], "POINT OVER")
last_error = path[-1]["error"]
if decoded["outcome"] in ("forced error", "unforced error", "double fault") and last_error:
    banner += f" · {last_error.upper()}"

render_point({
    "surface": details["surface"],
    "names": names,
    "sides": {"server": -1 if server_is_p1 else 1, "returner": 1 if server_is_p1 else -1},
    "score": f"Set {chosen['set_number']} · Sets {chosen['sets']} · Games {chosen['games']} · {chosen['game_score']}",
    "shots": shots_for_animation,
    "outcome_banner": banner,
    "winner_banner": f"{winner_name} wins the point · {player} now {after:.0%} to win",
})

st.button("Next point ▶", on_click=move, args=(1,), disabled=is_last, key="next_bottom")

with st.expander("Shot by shot"):
    for i, shot in enumerate(shots_for_animation, start=1):
        st.write(f"{i}. **{shot['title']}**" + (f" · {shot['detail']}" if shot["detail"] else ""))
