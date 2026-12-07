import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent / "src"))

from win_probability import game_win_prob, win_probability


def test_equal_players_start_at_50_percent():
    assert win_probability(0.65, 0.65) == pytest.approx(0.5)


def test_hold_serve_matches_hand_math():
    assert game_win_prob(0.65) == pytest.approx(0.83, abs=0.01)
    assert game_win_prob(0.65, 3, 2) == pytest.approx(0.92, abs=0.01)
    assert game_win_prob(0.65, 2, 3) == pytest.approx(0.50, abs=0.01)


def test_better_server_is_favored():
    assert win_probability(0.68, 0.62) > 0.5


def test_best_of_five_helps_the_better_player():
    assert win_probability(0.66, 0.62, best_of=5) > win_probability(0.66, 0.62, best_of=3)


def test_match_point_is_close_to_100_percent():
    chance = win_probability(0.65, 0.65, sets_a=1, games_a=5, games_b=4, points_a=3, points_b=0, a_serving=True)
    assert chance > 0.95


def test_both_players_add_up_to_100_percent():
    a = win_probability(0.66, 0.61, 1, 0, 3, 4, 2, 3, a_serving=False, best_of=3)
    b = win_probability(0.61, 0.66, 0, 1, 4, 3, 3, 2, a_serving=True, best_of=3)
    assert a + b == pytest.approx(1.0)


def test_tiebreak_both_players_add_up_to_100_percent():
    a = win_probability(0.66, 0.61, 0, 0, 6, 6, 4, 5, a_serving=True)
    b = win_probability(0.61, 0.66, 0, 0, 6, 6, 5, 4, a_serving=False)
    assert a + b == pytest.approx(1.0)


def test_ten_point_tiebreak_is_not_over_at_seven():
    chance = win_probability(0.65, 0.65, 2, 2, 6, 6, 7, 5, a_serving=True, best_of=5, tiebreak_to=10)
    assert 0.5 < chance < 1.0
