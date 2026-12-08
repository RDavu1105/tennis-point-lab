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
        # back wall about 7.5 m behind each baseline, side walls about 5 m outside the doubles lines.
        "camera": {"y": -46, "h": 13.2},
        "wall_x": 10.4, "wall_y": 19.4,
        "wall": "#1E5B3E", "wall_text": "",
        "stands": ["#2E5A43", "#37664D"],
        "crowd": ["#f4f1ea", "#e9e4d8", "#d8d2c4", "#1f2a44", "#9db7d5", "#ffffff", "#3a3a3a", "#c9b79c", "#6b8fb5"],
        "umpire_side": "right", "chair": "#1E6B45", "ball_kid": "#2E7D4F",
        # MONTE above CARLO, heavy italic white letters, on the near half only, halfway between the net
        # and the service line, just outside each doubles line.
        "court_text": [{"lines": ["MONTE", "CARLO"], "spots": [[-6.7, -3.6], [6.7, -3.6]], "height": 0.62,
                        "style": "italic", "color": "rgba(255,250,240,0.92)"}],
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
