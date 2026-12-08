import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "app"))

from match_look import kit_for, load_kits, venue_for

MC_FINAL = "20260412-M-Monte_Carlo_Masters-F-Carlos_Alcaraz-Jannik_Sinner"


def test_each_tournament_gets_its_own_venue():
    assert venue_for("Monte Carlo Masters", "Clay")["court_text"][0]["lines"] == ["MONTE", "CARLO"]
    assert venue_for("Wimbledon", "Grass")["name"] == "Centre Court"
    assert venue_for("Australian Open ", "Hard")["name"] == "Rod Laver Arena"


def test_unknown_tournament_uses_a_plain_court_for_its_surface():
    venue = venue_for("Some Challenger", "Clay")
    assert venue["court_text"] == [] and venue["court"].startswith("#")


def test_tournament_kit_applies_to_every_match_that_year():
    rows = load_kits()
    final = kit_for("Carlos Alcaraz", "Monte Carlo Masters", 2026, MC_FINAL, 0, rows)
    early_round = kit_for("Carlos Alcaraz", "Monte Carlo Masters", 2026, "some-r32-match", 0, rows)
    assert final["shirt"] == early_round["shirt"] == "#1D2A4F"
    assert final["racket_frame"] == "#F2D21B"
    other_year = kit_for("Carlos Alcaraz", "Monte Carlo Masters", 2025, "x", 0, rows)
    assert other_year["shirt"] != "#1D2A4F" and other_year["racket_frame"] == "#F2D21B"


def test_one_match_row_beats_the_tournament_row():
    rows = [
        {"player": "A", "year": "2026", "tournament": "Rome Masters", "match_id": "", "shirt": "#111111"},
        {"player": "A", "year": "2026", "tournament": "", "match_id": "final", "shirt": "#222222"},
    ]
    assert kit_for("A", "Rome Masters", 2026, "final", 0, rows)["shirt"] == "#222222"
    assert kit_for("A", "Rome Masters", 2026, "sf", 0, rows)["shirt"] == "#111111"
