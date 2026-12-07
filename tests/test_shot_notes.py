import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from court_positions import point_path
from decode_points import decode_point
from shot_notes import apply_tags, load_video_notes, point_notes, tags_in_text


def test_charter_words_become_tags():
    assert tags_in_text("Sliding defensive one-handed backhand lob by VP (m2)") == {"slide"}
    assert tags_in_text("ST's forehand slice (r1) was a drop shot fakeout attempt") == {"fake_drop"}
    assert tags_in_text("Heavy sidespin drop-volley winner (z^1*)") == {"sidespin"}


def test_note_is_attached_to_the_shot_it_names():
    decoded = decode_point("6f2r1f3*")
    per_shot, shown = point_notes("m", 1, "ST's forehand slice (r1) was a drop shot fakeout attempt",
                                  decoded["shots"], {})
    assert per_shot == {3: {"tags": {"fake_drop"}, "source": "charter"}}
    assert shown[0][0] == "Charter's note"


def test_serve_speeds_and_lets_are_not_notes():
    decoded = decode_point("6f2f3*")
    assert point_notes("m", 1, "150", decoded["shots"], {}) == ({}, [])
    assert point_notes("m", 1, "Let on 6.", decoded["shots"], {}) == ({}, [])


def test_pushed_half_volley_lands_deep():
    decoded = decode_point("6f2h1f3*")
    plain = point_path(decoded, server_at_bottom=True, deuce_court=True)
    pushed = point_path(apply_tags(decode_point("6f2h1f3*"), {3: {"tags": {"push_deep"}, "source": "video"}}),
                        server_at_bottom=True, deuce_court=True)
    assert abs(pushed[2]["to"][1]) > abs(plain[2]["to"][1])


def test_video_notes_file_has_alcaraz_chop():
    notes = load_video_notes()
    key = ("20260412-M-Monte_Carlo_Masters-F-Carlos_Alcaraz-Jannik_Sinner", 98)
    assert notes[key][0]["shot"] == 8 and notes[key][0]["tags"] == {"chop"}


def test_not_a_fake_is_not_tagged():
    assert "fake_drop" not in tags_in_text("the slice forehand (r2) was not a fakeout drop shot or anything")
    assert tags_in_text("Fake-out drop shot to slice by RF (s-1*)") == {"fake_drop"}
