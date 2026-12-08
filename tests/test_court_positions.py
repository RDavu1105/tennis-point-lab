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


def test_ball_lands_short_in_front_of_a_player_hitting_at_the_net():
    path = point_path(decode_point("6f2r2r-3b2*"), server_at_bottom=True, deuce_court=True)
    slice_shot, net_shot = path[2], path[3]
    assert slice_shot["short_landing"] is True
    assert abs(slice_shot["to"][1]) < abs(net_shot["from"][1]) < 4


def test_volley_off_a_close_shot_is_low_and_overheads_off_lobs_are_hit_deep():
    path = point_path(decode_point("6f2b-3z1*"), server_at_bottom=True, deuce_court=True)
    assert path[3]["low"] is True
    smash = point_path(decode_point("6l2o1*"), server_at_bottom=True, deuce_court=True)[2]
    assert 8 < abs(smash["from"][1]) < 10


def test_players_keep_moving_forward_through_a_net_exchange():
    path = point_path(decode_point("4w", "5b39b2f+1r2o1r2r-3b-3z1*"), server_at_bottom=False, deuce_court=True)
    overhead, chop, volley = path[6], path[8], path[10]
    assert abs(overhead["from"][1]) > abs(chop["from"][1]) > abs(volley["from"][1])
    assert chop["in_air"] and path[7]["volleyed"]
    assert path[8]["short_landing"]


def test_serve_and_volley_first_volley_is_near_the_service_line():
    path = point_path(decode_point("4+b27v1*"), server_at_bottom=True, deuce_court=True)
    assert 5 <= abs(path[2]["from"][1]) <= 6


def test_landings_spread_out_but_stay_the_same_each_replay():
    points = [f"m|{n}" for n in range(30)]
    spots = [point_path(decode_point("6f1f1f1f1*"), True, True, seed=s)[2]["to"] for s in points]
    assert len({(round(x, 1), round(y, 1)) for x, y in spots}) > 20
    again = point_path(decode_point("6f1f1f1f1*"), True, True, seed="m|0")[2]["to"]
    assert again == spots[0]
    assert all(abs(x) < 4.115 and abs(y) < 11.885 for x, y in spots)
