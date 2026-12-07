import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from score_events import score_change, score_state, situation

NAMES = ["Jannik Sinner", "Carlos Alcaraz"]


def row(set1=0, set2=0, gm1=0, gm2=0, pts="0-0", svr=1, tbset=True):
    return {"set1": set1, "set2": set2, "gm1": gm1, "gm2": gm2, "pts": pts, "svr": svr, "tbset": tbset}


def state(**kwargs):
    return score_state(row(**kwargs), best_of=5, final_tb_to_10=True)


def test_break_point_for_the_returner():
    assert situation(state(pts="30-40", svr=1), NAMES) == "BREAK POINT · ALCARAZ"
    assert situation(state(pts="0-40", svr=1), NAMES) == "3 BREAK POINTS · ALCARAZ"


def test_deuce_and_advantage():
    assert situation(state(pts="40-40"), NAMES) == "DEUCE"
    assert situation(state(pts="AD-40", svr=2), NAMES) == "ADVANTAGE · ALCARAZ"


def test_set_point_and_match_point():
    assert situation(state(gm1=5, gm2=3, pts="40-15"), NAMES) == "2 SET POINTS · SINNER"
    assert situation(state(set1=2, gm1=5, gm2=4, pts="40-30"), NAMES) == "MATCH POINT · SINNER"


def test_point_score_moves_from_30_30_to_40_30():
    before, after = state(pts="30-30"), state(pts="40-30")
    change = score_change(before, after, 0, NAMES, [])
    assert change["title"] == "40-30"
    assert change["subtitle"] == "Game Point · Sinner"


def test_hold_and_break():
    hold = score_change(state(gm1=4, gm2=4, pts="40-15"), state(gm1=5, gm2=4, svr=2), 0, NAMES, [])
    assert hold["title"] == "GAME · SINNER"
    assert "holds serve" in hold["subtitle"] and "Sinner leads 5-4" in hold["subtitle"]
    brk = score_change(state(gm1=3, gm2=3, pts="30-40"), state(gm1=3, gm2=4, svr=2), 1, NAMES, [])
    assert brk["title"] == "BREAK · ALCARAZ"


def test_set_and_match():
    won_set = score_change(state(gm1=5, gm2=4, pts="40-30"), state(set1=1, svr=2), 0, NAMES, [])
    assert won_set["title"] == "SET · SINNER"
    assert "6-4" in won_set["subtitle"]
    match = score_change(state(set1=2, set2=2, gm1=6, gm2=6, pts="2-9", svr=1), None, 1, NAMES,
                         [{"games": [6, 4], "tiebreak": None}, {"games": [7, 6], "tiebreak": 4},
                          {"games": [4, 6], "tiebreak": None}, {"games": [6, 7], "tiebreak": 3}])
    assert match["title"] == "GAME, SET AND MATCH · ALCARAZ"
    assert match["subtitle"].endswith("4-6 6-7(4) 6-4 7-6(3) 7-6(2)")
