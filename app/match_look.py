"""How a match looks on TV: the venue (court colors, backdrop, stands, writing on the court)
and what each player wore (kit colors and racket colors).

Venues: each tournament gets its own entry. "checked" says whether we've compared it to TV footage.
Unchecked entries use the colors we're confident about and leave out anything we aren't sure of,
like writing on the court.

Kits: annotations/kits.csv. A row with only player (and maybe year) is their usual setup, mainly the racket.
A row with a tournament is the kit for that tournament. A row with a match_id is a one-off for one match.
More specific rows win.

We draw colors, patterns and shapes only, never brand logos, sponsor names or wordmarks.
"""
import csv
from pathlib import Path

KITS_FILE = Path(__file__).resolve().parent.parent / "annotations" / "kits.csv"

SURFACE_DEFAULTS = {
    "Clay": {"court": "#C0683F", "surround": "#B25E37", "wall": "#2D4A3A", "stands": ["#5A5F66", "#6B7078"]},
    "Grass": {"court": "#5C8F3A", "surround": "#4E7F31", "wall": "#1F4D2B", "stands": ["#2F4F3A", "#3C5E47"]},
    "Hard": {"court": "#3A6EA5", "surround": "#2C5687", "wall": "#1C2C48", "stands": ["#3A4250", "#474F5E"]},
}

# Matched against the tournament name in the data, first match wins.
VENUES = [
    {
        "match": "Monte Carlo",
        "name": "Court Rainier III",
        "checked": True,
        "checked_from": "TV screenshot of the 2026 final (Tennis TV highlights), sent by Rohan",
        "surface": "Clay",
        "court": "#C8784A", "surround": "#C8784A",
        # Measured from the screenshot: camera about 46 m behind the center of the court and 13 m up,
        # back boards about 7.5 m behind each baseline, side boards about 5 m outside the doubles lines.
        "camera": {"y": -46, "h": 13.2},
        # The TV picture runs from these heights in camera units (measured from the screenshot), so the
        # court sits in the same place in our frame as on TV.
        "frame": {"top": 0.155, "bottom": 0.462},
        "near_front": 18.5,
        "wall_x": 10.4, "wall_y": 19.4, "walkway": 1.6, "back_wall_height": 2.3, "far_stand_z": 2.0, "back_walkway": 0.5,
        "wall": "#1E5B3E", "stand_front": "#1E5B3E", "seat": "#2C5A40", "stairs": "#cfcabd",
        "sky": "#1E5B3E",
        "far_rows": 12, "side_rows": 8, "near_rows": 6, "aisles": [-9.0, 9.0],
        "crowd": ["#f4f1ea", "#ece6d8", "#ffffff", "#d8d2c4", "#1f2a44", "#9db7d5", "#3a3a3a", "#c9b79c",
                  "#6b8fb5", "#f4f1ea", "#2b2b2b", "#e8e0cf"],
        "hats": 0.14, "empty_seats": 0.04,
        "umpire_side": "right", "umpire_x": 7.4, "chair": "#1E6B45", "hood": "#1E6B45",
        "umpire_shirt": "#1f2a44", "umpire_pants": "#cbbd9f", "umpire_hair": "#2b1d14",
        "ball_kid": "#2E7D4F", "ball_kid_shorts": "#1E4D33", "ball_kid_cap": "#2E7D4F", "ball_kid_stripes": "#ffffff",
        "net": {"panel": "#C8102E", "posts": "#1E5B3E"},
        "net_kids": [],
        "chair_kids": [[8.2, 0.95], [8.35, -0.85]],
        "back_kids": [[-9.4, 18.9], [8.0, 18.95]],
        # MONTE above CARLO in straight white letters, on the near half only, halfway between the net
        # and the service line, with a gap of about 0.6 m from each doubles line.
        "court_text": [{"lines": ["MONTE", "CARLO"], "spots": [[-6.95, -3.6], [6.95, -3.6]], "width": 1.7, "stretch": 0.85, "gap": 0.2,
                        "color": "rgba(255,250,240,0.93)"}],
        "props": [
            # left side: green box beside the net, small dark boxes on the clay
            {"type": "box", "x": -8.1, "y": -0.4, "w": 0.8, "d": 0.8, "h": 0.9, "color": "#1E6B45"},
            {"type": "box", "x": -9.1, "y": 0.6, "w": 0.55, "d": 0.3, "h": 0.14, "color": "#1B3B2B"},
            {"type": "box", "x": -9.3, "y": -1.2, "w": 0.55, "d": 0.3, "h": 0.14, "color": "#1B3B2B"},
            # left walkway: two TV camera operators (navy kit, caps, headphones), photographers with white lenses,
            # a red table, and a checkered ball on its box near the far corner
            {"type": "tv_camera", "x": -10.9, "y": -1.2, "outside": True,
             "kit": {"shirt": "#1f2a44", "pants": "#1b1f2a", "cap": "#1f2a44"}},
            {"type": "tv_camera", "x": -11.0, "y": 2.6, "outside": True,
             "kit": {"shirt": "#1f2a44", "pants": "#1b1f2a", "cap": "#1f2a44"}},
            {"type": "photographers", "x": -11.2, "from": 4.6, "to": 15.0, "outside": True},
            {"type": "table", "x": -11.7, "y": 0.9, "w": 0.7, "d": 1.1, "color": "#c0182a", "outside": True},
            {"type": "sphere", "x": -11.5, "y": 15.6, "r": 0.34, "color": "#d7262e", "checker": "#ffffff",
             "stand": "#1E6B45", "stand_w": 1.1, "stand_h": 0.6, "outside": True},
            # back: camera platform on the left, the clock box on the ground on the right next to the ball kid,
            # and a cameraman with a shoulder camera in the right corner
            {"type": "camera", "x": -11.9, "y": 20.3, "outside": True,
             "kit": {"shirt": "#1f2a44", "pants": "#1b1f2a", "cap": "#1f2a44"}},
            {"type": "standing", "x": -12.9, "y": 20.0, "shirt": "#1b1b1b", "hair": "#8a8a8a", "outside": True},
            {"type": "clock", "x": 9.2, "y": 19.15, "w": 1.6, "h": 1.1},
            {"type": "tv_camera", "x": 11.2, "y": 19.0, "kit": {"shirt": "#1f2a44", "pants": "#1b1f2a", "cap": "#1f2a44"}},
            # right side: the bench area sits on a darker tarp. Nearest the camera, the player bench with a bag,
            # folded towels and a racket leaning on the front. Behind it, two green coolers with white lids, and
            # behind those, the giant yellow balls on low dark stands.
            {"type": "tarp", "x0": 10.5, "x1": 11.6, "y0": -2.4, "y1": 2.6, "color": "#1d3a2a"},
            {"type": "sphere", "x": 10.85, "y": 2.1, "r": 0.31, "color": "#e3e21c", "stand": "#20262b", "stand_w": 0.5, "stand_h": 0.62},
            {"type": "sphere", "x": 11.0, "y": 0.5, "r": 0.31, "color": "#e3e21c", "stand": "#20262b", "stand_w": 0.5, "stand_h": 0.3},
            {"type": "cooler", "x": 10.0, "y": 1.3, "color": "#1E6B45", "lid": "#f2f2f2"},
            {"type": "cooler", "x": 10.1, "y": -0.1, "color": "#1E6B45", "lid": "#f2f2f2"},
            {"type": "bench", "x": 9.0, "y": -3.7, "length": 1.4, "color": "#1E6B45", "bag": "#1f2a44", "towel": "#ffffff",
             "racket": {"racket_frame": "#1a1a1a", "racket_accent": "#f2f2f2", "strings": "#c8c8c8", "grip": "#ffffff"}},
            # right walkway: officials seated in suits, and the second checkered ball on its box
            {"type": "standing", "x": 11.6, "y": 4.3, "shirt": "#22262e", "pants": "#22262e", "hair": "#6b6b6b", "outside": True},
            {"type": "sphere", "x": 11.4, "y": 6.9, "r": 0.34, "color": "#d7262e", "checker": "#ffffff",
             "stand": "#1E6B45", "stand_w": 1.2, "stand_h": 0.65, "outside": True},
        ],
    },
    {
        "match": "Roland Garros",
        "name": "Court Philippe-Chatrier",
        "checked": False,
        "surface": "Clay",
        "court": "#C4653A", "surround": "#BA5D35",
        "wall": "#0F4A2C", "wall_text": "ROLAND GARROS",
        "stands": ["#2E5E44", "#3A6B50"],
        "court_text": [],
    },
    {
        "match": "Wimbledon",
        "name": "Centre Court",
        "checked": False,
        "surface": "Grass",
        "court": "#5E9440", "surround": "#55893A",
        "wall": "#1B4A2A", "wall_text": "",
        "stands": ["#2C4A36", "#355541"],
        "court_text": [],
    },
    {
        "match": "US Open",
        "name": "Arthur Ashe Stadium",
        "checked": False,
        "surface": "Hard",
        "court": "#3C638E", "surround": "#4E7D4E",
        "wall": "#14223F", "wall_text": "US OPEN",
        "stands": ["#1E2D4D", "#26375B"],
        "court_text": [],
    },
    {
        "match": "Australian Open",
        "name": "Rod Laver Arena",
        "checked": False,
        "surface": "Hard",
        "court": "#2F7BC0", "surround": "#1F4F8A",
        "wall": "#13305C", "wall_text": "AUSTRALIAN OPEN",
        "stands": ["#2A3F63", "#33496F"],
        "court_text": [],
    },
]


def venue_for(tournament, surface):
    """The look of the court and stadium for this tournament, or a plain one for the surface."""
    name = (tournament or "").strip().lower()
    for venue in VENUES:
        if venue["match"].lower() in name:
            return venue
    base = SURFACE_DEFAULTS.get(surface, SURFACE_DEFAULTS["Hard"])
    return {"match": "", "name": "", "checked": False, "surface": surface, "wall_text": (tournament or "").upper(),
            "court_text": [], **base}


KIT_FIELDS = ["shirt", "shirt_accent", "pattern", "shorts", "socks", "shoes", "headwear", "headwear_color",
              "wristband", "racket_frame", "racket_accent", "strings", "grip", "racket_design"]

FALLBACK_KITS = [
    {"shirt": "#F5F5F5", "shirt_accent": "#D0D0D0", "pattern": "solid", "shorts": "#1F3B73", "socks": "#FFFFFF",
     "shoes": "#FFFFFF", "headwear": "none", "headwear_color": "", "wristband": "#FFFFFF",
     "racket_frame": "#222222", "racket_accent": "#888888", "strings": "#DDDDDD", "grip": "#FFFFFF",
     "racket_design": ""},
    {"shirt": "#FF7F50", "shirt_accent": "#C85A33", "pattern": "solid", "shorts": "#2B2B2B", "socks": "#FFFFFF",
     "shoes": "#FFFFFF", "headwear": "none", "headwear_color": "", "wristband": "#FFFFFF",
     "racket_frame": "#222222", "racket_accent": "#888888", "strings": "#DDDDDD", "grip": "#FFFFFF",
     "racket_design": ""},
]


def load_kits(path=KITS_FILE):
    rows = []
    if path.exists():
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
    return rows


def _year_matches(cell, year):
    """A year cell can be blank (any year), one year (2026) or a range (2024-2026)."""
    cell = (cell or "").strip()
    if not cell:
        return True
    if "-" in cell:
        start, end = cell.split("-", 1)
        return int(start) <= year <= int(end)
    return int(cell) == year


def kit_for(player, tournament, year, match_id, player_index, rows):
    """Fallback colors, then the player's usual setup, then the tournament kit, then one match.

    Players usually wear the same kit for a whole tournament (often a whole swing), so most rows only
    need player + tournament + year. match_id is only for a one-off change inside a tournament.
    """
    kit = dict(FALLBACK_KITS[player_index])
    sources = []
    tournament = (tournament or "").strip().lower()

    def level(row):
        if row["player"] != player or not _year_matches(row.get("year"), year):
            return None
        if row.get("match_id"):
            return 3 if row["match_id"] == match_id else None
        if row.get("tournament"):
            return 2 if row["tournament"].strip().lower() == tournament else None
        return 1

    matching = sorted((lvl, i, row) for i, row in enumerate(rows) if (lvl := level(row)))
    for _, _, row in matching:
        kit.update({k: row[k] for k in KIT_FIELDS if row.get(k)})
        if row.get("source"):
            sources.append(row["source"])
    kit["sources"] = sources
    return kit
