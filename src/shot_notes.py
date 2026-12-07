"""Special shots the 18 shot codes can't describe: fakes, sidespin, slides, chops, pushed half volleys.

They come from two places:
1. The charter's own note on the point (the "notes" column in the Match Charting Project).
2. Our own file, annotations/shot_notes.csv, for shots we confirmed by watching the video.

Every tag keeps its source, so the app can say where it came from.
"""
import csv
import re
from pathlib import Path

NOTES_FILE = Path(__file__).resolve().parent.parent / "annotations" / "shot_notes.csv"

TAGS = {"slide", "sidespin", "fake_drop", "disguise", "chop", "push_deep", "tweener", "behind_back"}

TAG_WORDS = {
    "slide": "sliding",
    "sidespin": "with sidespin",
    "fake_drop": "faked a drop shot",
    "disguise": "disguised",
    "chop": "chopped",
    "push_deep": "pushed deep",
    "tweener": "tweener",
    "behind_back": "behind the back",
}

SHOT_LETTERS = "fbrsvzopuylmhijktq"
# A shot code written in brackets, like (r1), (z^1*), (m-3) or (f2n). It has to close right away,
# so words in brackets like "(this has become...)" don't count.
CODE_IN_NOTE = re.compile(rf"\(([{SHOT_LETTERS}])[+\-=^;]*([1-3])?[0-9nwdxge!*#@]*\)")


def tags_in_text(text):
    """Find special-shot tags in a charter's note."""
    lower = text.lower()
    tags = set()
    if re.search(r"\bslid(e|es|ing)\b", lower):
        tags.add("slide")
    if re.search(r"side ?spin", lower):
        tags.add("sidespin")
    # "fake" and "drop" within a few words of each other, and not "was not a fake ..."
    fake_drop = re.search(r"fake.{0,15}drop|drop.{0,15}fake", lower)
    if fake_drop and not re.search(r"\bnot (a |an )?.{0,12}$", lower[:fake_drop.start()]):
        tags.add("fake_drop")
    elif re.search(r"disguis", lower):
        tags.add("disguise")
    if "tweener" in lower:
        tags.add("tweener")
    if re.search(r"behind[- ]the[- ]back", lower):
        tags.add("behind_back")
    return tags


def shot_named_in_note(text, rally_shots):
    """Which shot a note is about, if it names one like "(r1)". Returns a 1-based shot number or None.

    rally_shots is the list of shots that went in play, serve first. Only an exact single match
    counts, so a note never gets attached to the wrong shot.
    """
    for letter, direction in CODE_IN_NOTE.findall(text.lower()):
        matches = [
            number for number, shot in enumerate(rally_shots, start=1)
            if shot["code"] == letter and (not direction or shot["direction"] == int(direction))
        ]
        if len(matches) == 1:
            return matches[0]
    return None


def is_real_note(note):
    """Skip notes that are only a serve speed ("150") or a let ("Let on 6.")."""
    if not note or note != note:
        return False
    text = str(note).strip()
    return bool(text) and not text.isdigit() and not text.lower().startswith("let on")


def load_video_notes(path=NOTES_FILE):
    """Our own notes from watching match video, keyed by (match_id, point)."""
    notes = {}
    if not path.exists():
        return notes
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            tags = {t.strip() for t in row["tags"].split("|") if t.strip() in TAGS}
            key = (row["match_id"], int(row["point"]))
            notes.setdefault(key, []).append({
                "shot": int(row["shot"]),
                "tags": tags,
                "note": row.get("note", ""),
                "source": row.get("source", "video"),
            })
    return notes


def point_notes(match_id, point, charter_note, rally_shots, video_notes):
    """All special-shot tags for one point.

    Returns (per_shot, notes_to_show). per_shot maps a 1-based shot number to
    {"tags": set, "source": "charter" or "video"}. notes_to_show is a list of (source, text).
    """
    per_shot = {}
    shown = []

    if is_real_note(charter_note):
        text = str(charter_note).strip()
        shown.append(("Charter's note", text))
        tags = tags_in_text(text)
        number = shot_named_in_note(text, rally_shots)
        if tags and number:
            per_shot[number] = {"tags": set(tags), "source": "charter"}

    for item in video_notes.get((match_id, int(point)), []):
        if not 1 <= item["shot"] <= len(rally_shots):
            continue
        entry = per_shot.setdefault(item["shot"], {"tags": set(), "source": "video"})
        entry["tags"] |= item["tags"]
        entry["source"] = "video"
        if item["note"]:
            shown.append((f"Added from video ({item['source']})", f"Shot {item['shot']}: {item['note']}"))
    return per_shot, shown


def apply_tags(decoded, per_shot):
    """Copy the tags onto the decoded shots, so court positions and the animation can use them."""
    for number, entry in per_shot.items():
        shot = decoded["shots"][number - 1]
        shot["tags"] = sorted(entry["tags"])
        shot["tag_source"] = entry["source"]
        if "push_deep" in entry["tags"]:
            shot["push_deep"] = True
    return decoded
