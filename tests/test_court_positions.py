import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from court_positions import point_path
from decode_points import decode_point


def test_serve_lands_on_the_other_side_in_the_right_box():
    deuce = point_path(decode_point("4*"), server_at_bottom=True, deuce_court=True)
    ad = point_path(decode_point("4*"), server_at_bottom=True, deuce_court=False)
    assert deuce[0]["from"][1] < 0 < deuce[0]["to"][1]
    assert deuce[0]["to"][0] * ad[0]["to"][0] < 0


def test_shots_alternate_sides():
    path = point_path(decode_point("6f27b1f3*"), server_at_bottom=True, deuce_court=True)
    landing_sides = [shot["to"][1] > 0 for shot in path]
    assert landing_sides == [True, False, True, False]


def test_ball_in_net_ends_at_the_net():
    path = point_path(decode_point("6f2n@"), server_at_bottom=True, deuce_court=True)
    assert path[-1]["to"][1] == 0.0


def test_player_runs_up_to_a_drop_shot():
    path = point_path(decode_point("6f2u3b2*"), server_at_bottom=True, deuce_court=True)
    drop, reply = path[2], path[3]
    assert abs(drop["to"][1]) < 4
    assert abs(reply["from"][1]) < 5


def test_double_fault_shows_both_serves():
    path = point_path(decode_point("6n", "4d"), server_at_bottom=True, deuce_court=True)
    assert [shot["serve_number"] for shot in path] == [1, 2]
    assert all(shot["fault"] for shot in path)


def test_first_serve_fault_comes_before_the_rally():
    path = point_path(decode_point("6d", "4f2b1*"), server_at_bottom=True, deuce_court=True)
    assert path[0]["fault"] is True
    assert path[1]["serve_number"] == 2
    assert len(path) == 4


def test_drop_volley_lands_short_and_baseline_smash_is_hit_deep():
    path = point_path(decode_point("6b2z^2*"), server_at_bottom=True, deuce_court=True)
    assert abs(path[2]["to"][1]) < 4
    smash = point_path(decode_point("6l1o=2*"), server_at_bottom=True, deuce_court=True)[2]
    assert abs(smash["from"][1]) > 9


def test_ball_goes_straight_to_a_volley_without_bouncing():
    path = point_path(decode_point("4+b27v1*"), server_at_bottom=True, deuce_court=True)
    passing_shot, volley = path[1], path[2]
    assert passing_shot["volleyed"] is True
    assert passing_shot["to"] == volley["from"]


def test_shot_before_an_overhead_is_marked_lofted():
    path = point_path(decode_point("6f2r2o1*"), server_at_bottom=True, deuce_court=True)
    assert path[2]["lofted"] is True
    assert path[2]["volleyed"] is True
