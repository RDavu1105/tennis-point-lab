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