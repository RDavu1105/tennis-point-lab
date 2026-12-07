import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from decode_points import decode_point


def test_rally_winner():
    point = decode_point("6f27b1*")
    assert point["outcome"] == "winner"
    assert point["winner"] == "server"
    assert [s["shot"] for s in point["shots"]] == ["serve", "forehand", "backhand"]


def test_return_direction_and_depth():
    point = decode_point("6f37b1*")
    ret = point["shots"][1]
    assert ret["direction"] == 3
    assert ret["depth"] == 7


def test_fault_then_second_serve_rally():
    point = decode_point("5d", "4s39b3b1w@")
    assert point["serve_number"] == 2
    assert point["faults"][0]["error"] == "deep"
    assert point["outcome"] == "unforced error"
    assert point["winner"] == "server"


def test_ace_and_double_fault():
    assert decode_point("4*")["outcome"] == "ace"
    double = decode_point("6n", "5x")
    assert double["outcome"] == "double fault"
    assert double["winner"] == "returner"


def test_forced_error_by_returner():
    point = decode_point("6f#")
    assert point["outcome"] == "forced error"
    assert point["winner"] == "server"


def test_serve_and_volley_flag():
    point = decode_point("4+b27v1*")
    assert point["shots"][0]["approach"] is True
    assert point["shots"][2]["shot"] == "forehand volley"


def test_stop_volley_and_court_position_codes():
    point = decode_point("6b2z^2*")
    volley = point["shots"][2]
    assert volley["stop_volley"] is True
    assert volley["shot"] == "backhand drop volley"
    smash = decode_point("6l1o=2*")["shots"][2]
    assert smash["position"] == "baseline"
    assert decode_point("6f;1*")["shots"][1]["net_cord"] is True
