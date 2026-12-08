import sys
from pathlib import Path

import streamlit as st

sys.path.append(str(Path(__file__).resolve().parents[2] / "src"))

from court_animation import render_point
from court_positions import point_path
from db import get_connection
from decode_points import decode_point
from match_look import kit_for, load_kits, venue_for
from match_picker import pick_match
from match_timeline import load_match, match_timeline, parse_points
from shot_notes import TAG_WORDS, apply_tags, load_video_notes, point_notes
from score_events import (
    finished_set_from_state, point_text, score_change, score_state, scoreboard_rows, set_history, situation,
)

SERVE_WORDS = {"wide": "out wide", "body": "into the body", "T": "down the T"}
DEPTH_WORDS = {7: "short", 8: "mid-depth", 9: "deep"}
ERROR_WORDS = {"net": "net", "deep": "long", "wide": "wide", "wide and deep": "long and wide",
               "foot fault": "foot fault", "time violation": "time violation", "shank": "mishit", "unknown": "missed"}
OUTCOME_BANNERS = {
    "ace": "ACE",
    "unreturnable": "SERVICE WINNER",
    "winner": "WINNER",
    "unforced error": "UNFORCED ERROR",
    "forced error": "FORCED ERROR",
    "double fault": "DOUBLE FAULT",
}


@st.cache_data
def load_point_data(match_id):
    timeline, details = match_timeline(get_connection(), match_id)
    info, points = load_match(get_connection(), match_id)
    points = points.set_index("pt").sort_index()
    hands = {"player_1": info["pl_1_hand"], "player_2": info["pl_2_hand"]}
    final_tb_to_10 = info["final_tb"] == "A"
    return timeline, details, points, hands, final_tb_to_10, set_history(points)


@st.cache_data
def kit_rows():
    return load_kits()


@st.cache_data
def video_notes():
    return load_video_notes()


def is_deuce_court(row):
    tiebreak_set = str(row["tbset"]).strip().lower() in ("true", "1")
    in_tiebreak = int(row["gm1"]) == 6 and int(row["gm2"]) == 6 and tiebreak_set
    try:
        server_pts, returner_pts = parse_points(row["pts"], in_tiebreak)
    except (ValueError, KeyError):
        return True
    return (server_pts + returner_pts) % 2 == 0


def player_1_at_bottom(row, finished_sets):
    """Players change ends after every odd game, and every 6 points in a tiebreak.

    Player 1 starts at the bottom. After an odd number of total games the players have
    swapped once more, so we count how many changes of ends have happened so far.
    """
    games = sum(s["games"][0] + s["games"][1] for s in finished_sets) + int(row["gm1"]) + int(row["gm2"])
    changes = (games + 1) // 2
    tiebreak_set = str(row["tbset"]).strip().lower() in ("true", "1")
    if int(row["gm1"]) == 6 and int(row["gm2"]) == 6 and tiebreak_set:
        try:
            server_pts, returner_pts = parse_points(row["pts"], True)
            changes += (server_pts + returner_pts) // 6
        except (ValueError, KeyError):
            pass
    return changes % 2 == 0


def clean(value):
    return None if value != value else value


def last_name(name):
    return name.split()[-1]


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
        name = shot["shot"]
        tags = set(shot.get("tags", []))
        chop = "chop " if "chop" in tags else ""
        in_air_groundstroke = shot.get("in_air") and shot["code"] in ("f", "b", "r", "s")
        if in_air_groundstroke and shot["code"] in ("r", "s"):
            hand = "forehand" if shot["code"] == "r" else "backhand"
            kind = "drop volley" if shot.get("short_landing") else "slice volley"
            name = f"{hand} {chop}{kind}"
        elif in_air_groundstroke:
            name = f"{name} volley"
        elif shot["code"] in ("r", "s") and chop:
            name = f"{'forehand' if shot['code'] == 'r' else 'backhand'} chop"
        elif shot["code"] in ("h", "i") and shot.get("short_landing"):
            name = f"{name} drop"
        title = f"{hitter} · {name.capitalize()}"
        parts = []
        special = [TAG_WORDS[t] for t in sorted(tags) if t != "chop"]
        if special:
            source = "from video" if shot.get("tag_source") == "video" else "charter's note"
            parts.append(f"{', '.join(special)} ({source})")
        if shot.get("lofted"):
            parts.append("high defensive moonball")
        if shot["direction"] == 2:
            parts.append("down the middle")
        elif shot["direction"] in (1, 3):
            to_forehand = (shot["direction"] == 1) == (hands[receiver] != "L")
            parts.append(f"to {last_name(names[receiver])}'s {'forehand' if to_forehand else 'backhand'} side")
        if shot["depth"] in DEPTH_WORDS:
            parts.append(DEPTH_WORDS[shot["depth"]])
        elif shot.get("short_landing"):
            parts.append("short")
        if shot.get("low") and shot.get("in_air"):
            parts.append("low, right by the feet")
        if shot["approach"]:
            parts.append("approach shot")
        if shot.get("position") == "net" and not shot.get("in_air") and shot["code"] not in ("h", "i"):
            parts.append("at the net")
        if shot.get("position") == "baseline" and shot["code"] in ("o", "p", "v", "z"):
            parts.append("from the baseline")
        if shot.get("net_cord"):
            parts.append("off the net cord")

    if shot["ending"] in ("winner", "ace", "unreturnable"):
        parts.append("SERVICE WINNER" if shot["ending"] == "unreturnable" else shot["ending"].upper())
    elif shot["ending"] in ("forced error", "unforced error", "fault"):
        parts.append(shot["ending"] + (f" ({ERROR_WORDS.get(shot['error'], shot['error'])})" if shot["error"] else ""))
    return title, " · ".join(p for p in parts if p)


def score_story(points, pt, row, details, history, final_tb_to_10):
    """The scoreboard before and after this point, what's at stake, and the announcement."""
    names = [details["player_1"], details["player_2"]]
    best_of = details["best_of"]
    order = list(points.index)
    position = order.index(pt)
    next_row = points.loc[order[position + 1]] if position + 1 < len(order) else None

    before = score_state(row, best_of, final_tb_to_10)
    after = score_state(next_row, best_of, final_tb_to_10) if next_row is not None else None
    winner = int(row["ptwinner"]) - 1

    finished_before = history[pt]
    if after is not None:
        finished_after = history[order[position + 1]]
    else:
        finished_after = finished_before + [finished_set_from_state(before, winner)]

    server = before["server"]
    return {
        "scoreboard_before": scoreboard_rows(before, finished_before, names),
        "scoreboard_after": scoreboard_rows(after, finished_after, names, show_current=after is not None),
        "set_number_before": sum(before["sets"]) + 1,
        "set_number_after": sum(after["sets"]) + 1 if after else None,
        "label_before": situation(before, names),
        "label_after": situation(after, names) if after else "",
        "prepoint_line": (f"{last_name(names[server])} serving at "
                          f"{point_text(before, server)}-{point_text(before, 1 - server)}"),
        "event": score_change(before, after, winner, names, finished_before),
    }


st.title("Point Replay")

player, match_id = pick_match()

try:
    timeline, details, points, raw_hands, final_tb_to_10, history = load_point_data(match_id)
except Exception:
    st.error("This match's charted data has gaps, so it can't be replayed. Try another match.")
    st.stop()

is_player_1 = player == details["player_1"]
chance = timeline["p1_chance"] if is_player_1 else 1 - timeline["p1_chance"]
timeline = timeline.assign(chance=chance, swing=chance.shift(-1) - chance).iloc[:-1]
timeline = timeline[timeline["point"].isin(points.index)]

timeline["label"] = (
    "Point " + timeline["point"].astype(str)
    + " · Set " + timeline["set_number"].astype(str)
    + " · " + timeline["games"] + " · " + timeline["game_score"].astype(str)
    + " · " + timeline["server"].map(last_name) + " serving"
)
labels = timeline["label"].tolist()
biggest = int(timeline["swing"].abs().values.argmax())

st.markdown(
    f"**{details['player_1']} vs {details['player_2']}** · {details['tournament']} {details['round']} · "
    f"{details['date']:%B %d, %Y} · {details['surface']}"
)

point_key = f"point_{match_id}"
if st.session_state.get(point_key) not in labels:
    st.session_state[point_key] = labels[biggest]


def move(step):
    position = labels.index(st.session_state[point_key])
    new_position = max(0, min(len(labels) - 1, position + step))
    st.session_state[point_key] = labels[new_position]


label = st.selectbox(
    "Point", labels, key=point_key,
    help="The replay starts on the point that swung the match the most.",
)
position = labels.index(label)
chosen = timeline.iloc[position]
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
special_shots, notes_to_show = point_notes(
    match_id, chosen["point"], clean(row.get("notes")), decoded["shots"], video_notes())
decoded = apply_tags(decoded, special_shots)
server_at_bottom = server_is_p1 if player_1_at_bottom(row, history[chosen["point"]]) else not server_is_p1
path = point_path(decoded, server_at_bottom=server_at_bottom, deuce_court=is_deuce_court(row),
                  seed=f"{match_id}|{chosen['point']}")

if not path:
    st.warning("This point wasn't fully charted, so there's nothing to replay.")
    st.stop()

after = chosen["chance"] + chosen["swing"]
p1_before = float(chosen["p1_chance"])
p1_after = after if is_player_1 else 1 - after
p1_name, p2_name = last_name(details["player_1"]), last_name(details["player_2"])
winner_name = names[decoded["winner"]] if decoded["winner"] else "Unknown"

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
        "ending": shot["ending"],
        "approach": shot["approach"],
        "short": shot["code"] in ("u", "y") or shot.get("stop_volley", False) or shot.get("short_landing", False),
        "low": shot.get("low", False),
        "position": shot.get("position"),
        "volleyed": shot.get("volleyed", False),
        "lofted": shot.get("lofted", False),
        "in_air": shot.get("in_air", False),
        "fault": shot["fault"],
        "tags": shot.get("tags", []),
        "counter": counter,
        "from": list(shot["from"]),
        "to": list(shot["to"]),
        "title": title,
        "detail": detail,
    })

last_shot = path[-1]
last_error = last_shot["error"]
last_hitter = last_name(names[last_shot["hitter"]])
outcome = decoded["outcome"]

if outcome == "winner":
    banner = f"{last_shot['shot'].upper()} WINNER"
    point_line = f"{last_hitter} hits a {last_shot['shot']} winner"
elif outcome in ("forced error", "unforced error"):
    banner = f"{outcome.upper()}" + (f" · {ERROR_WORDS.get(last_error, last_error).upper()}" if last_error else "")
    point_line = f"{last_hitter}'s {last_shot['shot']} misses"
elif outcome in ("ace", "unreturnable"):
    banner = OUTCOME_BANNERS[outcome]
    where = SERVE_WORDS.get(last_shot["direction"], "")
    point_line = f"{last_hitter} serves {where}".strip() + (
        ", untouched" if outcome == "ace" else ", the return can't come back")
elif outcome == "double fault":
    banner = "DOUBLE FAULT" + (f" · {ERROR_WORDS.get(last_error, last_error).upper()}" if last_error else "")
    point_line = f"{last_hitter} misses both serves"
else:
    banner = "POINT OVER"
    point_line = ""

summary = (
    f"Animated replay of point {chosen['point']}. {names['server']} serves to {names['returner']}. "
    f"{rally_length} shots. {decoded['outcome'].capitalize()}. {winner_name} wins the point."
)

try:
    story = score_story(points, chosen["point"], row, details, history, final_tb_to_10)
except (KeyError, ValueError, IndexError):
    story = None

if story is None:
    names_list = [details["player_1"], details["player_2"]]
    simple = [{"name": n, "sets": [], "tiebreaks": [], "games": None, "points": "", "serving": False}
              for n in names_list]
    story = {"scoreboard_before": simple, "scoreboard_after": simple, "set_number_before": int(chosen["set_number"]),
             "set_number_after": int(chosen["set_number"]), "label_before": "", "label_after": "",
             "prepoint_line": "", "event": None}

big_moment = bool(story["event"]) and story["event"]["title"].startswith(("GAME ·", "BREAK", "SET"))
if big_moment:
    gainer = 0 if p1_after >= p1_before else 1
    gainer_before = p1_before if gainer == 0 else 1 - p1_before
    gainer_after = p1_after if gainer == 0 else 1 - p1_after
    gainer_name = p1_name if gainer == 0 else p2_name
    chance_line = f"{gainer_name}'s win chance: {gainer_before:.0%} → {gainer_after:.0%}"
else:
    chance_line = ""

venue = venue_for(details["tournament"], details["surface"])
match_year = details["date"].year
kit_1 = kit_for(details["player_1"], details["tournament"], match_year, match_id, 0, kit_rows())
kit_2 = kit_for(details["player_2"], details["tournament"], match_year, match_id, 1, kit_rows())

render_point({
    "surface": details["surface"],
    "venue": venue,
    "kits": {"server": kit_1 if server_is_p1 else kit_2, "returner": kit_2 if server_is_p1 else kit_1},
    "names": names,
    "sides": {"server": -1 if server_at_bottom else 1, "returner": 1 if server_at_bottom else -1},
    "shots": shots_for_animation,
    "outcome_banner": banner,
    "winner_banner": (f"{point_line} · " if point_line else "") + f"{last_name(winner_name)} wins the point",
    "deuce_court": is_deuce_court(row),
    "chance_line": chance_line,
    "win_before": [p1_before, 1 - p1_before],
    "win_after": [p1_after, 1 - p1_after],
    "server_index": 0 if server_is_p1 else 1,
    "summary": summary,
    **story,
})

with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center", wrap=False):
    st.button("◀ Previous", on_click=move, args=(-1,), disabled=position == 0,
              key="prev_point", shortcut="Left", help="Previous point (left arrow key)")
    st.markdown(f"**Point {position + 1} of {len(labels)}**")
    st.button("Next ▶", on_click=move, args=(1,), disabled=position == len(labels) - 1,
              key="next_point", shortcut="Right", help="Next point (right arrow key)")

st.divider()
st.markdown("**After this point**")
if story["event"]:
    st.markdown(f"#### {story['event']['title']}")
    st.caption(story["event"]["subtitle"])
col1, col2, col3, col4 = st.columns(4)
col1.metric("Point won by", winner_name)
col2.metric("How it ended", decoded["outcome"].capitalize())
p1_change = (p1_after - p1_before) * 100
col3.metric(f"{p1_name}'s win chance", f"{p1_after:.0%}", f"{p1_change:+.1f} points")
col4.metric(f"{p2_name}'s win chance", f"{1 - p1_after:.0%}", f"{-p1_change:+.1f} points")

with st.expander("About this replay"):
    st.write(
        "Shot types, directions, and depths come from the Match Charting Project. Court positions are "
        "approximate zones, not exact ball tracking, and the ball speed in the animation is for viewing "
        "only. Slides are worked out from how far and how fast a player has to run on that surface. "
        "Special shots like fakes, sidespin, and chops only appear when the charter noted them or we "
        "confirmed them on video, and the shot description says which. Use the Previous and Next buttons, or the left and right arrow keys, to move between points."
    )

look_notes = [f"{n}: {', '.join(k['sources'])}" for n, k in ((details["player_1"], kit_1), (details["player_2"], kit_2))
              if k["sources"]]
with st.expander("Venue and kits"):
    st.write(f"**Venue:** {venue['name'] or details['tournament']}"
             + ("" if venue["checked"] else " · colors are approximate until checked against TV footage"))
    st.write("**Kits and rackets:** " + ("; ".join(look_notes) if look_notes else "default colors (not recorded yet)"))
    st.caption("Kits and rackets show real colors and patterns. Brand logos and sponsor names aren't drawn.")

if notes_to_show:
    with st.expander("Notes on this point"):
        for source, text in notes_to_show:
            st.write(f"**{source}:** {text}")

with st.expander("Shot-by-shot description (text version of the replay)"):
    for i, shot in enumerate(shots_for_animation, start=1):
        st.write(f"{i}. **{shot['title']}**" + (f" · {shot['detail']}" if shot["detail"] else ""))
