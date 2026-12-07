from functools import lru_cache


@lru_cache(maxsize=None)
def game_win_prob(p, a=0, b=0):
    """Chance the server wins the game.

    p: chance the server wins any one point on serve
    a, b: points won so far by the server and the returner (0, 1, 2, 3 = 0, 15, 30, 40)
    """
    if a >= 4 and a - b >= 2:
        return 1.0
    if b >= 4 and b - a >= 2:
        return 0.0
    if a >= 3 and b >= 3 and a == b:
        return p**2 / (p**2 + (1 - p) ** 2)
    return p * game_win_prob(p, a + 1, b) + (1 - p) * game_win_prob(p, a, b + 1)


@lru_cache(maxsize=None)
def tiebreak_win_prob(pa, pb, a=0, b=0, a_served_first=True, points_to_win=7):
    """Chance player A wins a tiebreak.

    pa, pb: chance A and B win a point on their own serve
    a, b: tiebreak points won so far by A and B
    a_served_first: True if A served the first point of the tiebreak
    points_to_win: 7 for a normal tiebreak, 10 for a Grand Slam final-set tiebreak
    """
    if a >= points_to_win and a - b >= 2:
        return 1.0
    if b >= points_to_win and b - a >= 2:
        return 0.0
    if a >= points_to_win - 1 and b >= points_to_win - 1 and a == b:
        win_both = pa * (1 - pb)
        lose_both = (1 - pa) * pb
        return win_both / (win_both + lose_both)
    first_server_serves = (a + b) % 4 in (0, 3)
    a_serves = first_server_serves == a_served_first
    p = pa if a_serves else 1 - pb
    return p * tiebreak_win_prob(pa, pb, a + 1, b, a_served_first, points_to_win) + (1 - p) * tiebreak_win_prob(
        pa, pb, a, b + 1, a_served_first, points_to_win
    )


@lru_cache(maxsize=None)
def set_win_prob(pa, pb, a=0, b=0, a_serving=True):
    """Chance player A wins the set.

    a, b: games won so far in this set by A and B
    a_serving: True if A serves the next game
    """
    if a == 7:
        return 1.0
    if b == 7:
        return 0.0
    if a >= 6 and a - b >= 2:
        return 1.0
    if b >= 6 and b - a >= 2:
        return 0.0
    if a == 6 and b == 6:
        return tiebreak_win_prob(pa, pb, 0, 0, a_serving)
    if a_serving:
        g = game_win_prob(pa)
    else:
        g = 1 - game_win_prob(pb)
    return g * set_win_prob(pa, pb, a + 1, b, not a_serving) + (1 - g) * set_win_prob(
        pa, pb, a, b + 1, not a_serving
    )


@lru_cache(maxsize=None)
def match_win_prob(pa, pb, a=0, b=0, best_of=3):
    """Chance player A wins the match from the start of a new set.

    a, b: sets won so far by A and B
    """
    sets_needed = best_of // 2 + 1
    if a >= sets_needed:
        return 1.0
    if b >= sets_needed:
        return 0.0
    s = (set_win_prob(pa, pb, 0, 0, True) + set_win_prob(pa, pb, 0, 0, False)) / 2
    return s * match_win_prob(pa, pb, a + 1, b, best_of) + (1 - s) * match_win_prob(
        pa, pb, a, b + 1, best_of
    )


def win_probability(
    pa, pb,
    sets_a=0, sets_b=0,
    games_a=0, games_b=0,
    points_a=0, points_b=0,
    a_serving=True,
    best_of=3,
    tiebreak_to=7,
):
    """Chance player A wins the match from the current score, before the next point."""
    if games_a == 6 and games_b == 6:
        current_is_first_server = (points_a + points_b) % 4 in (0, 3)
        a_served_first = a_serving == current_is_first_server
        set_prob = tiebreak_win_prob(pa, pb, points_a, points_b, a_served_first, tiebreak_to)
    else:
        if a_serving:
            g = game_win_prob(pa, points_a, points_b)
        else:
            g = 1 - game_win_prob(pb, points_b, points_a)
        set_prob = g * set_win_prob(pa, pb, games_a + 1, games_b, not a_serving) + (1 - g) * set_win_prob(
            pa, pb, games_a, games_b + 1, not a_serving
        )
    return set_prob * match_win_prob(pa, pb, sets_a + 1, sets_b, best_of) + (1 - set_prob) * match_win_prob(
        pa, pb, sets_a, sets_b + 1, best_of
    )


if __name__ == "__main__":
    print("Hold serve at 65%:", round(game_win_prob(0.65), 3))
    print("Equal players, start:", round(win_probability(0.65, 0.65), 3))
    print("66% vs 62%, best of 5:", round(win_probability(0.66, 0.62, best_of=5), 3))
    print("Serving for the match at 40-0:", round(win_probability(0.65, 0.65, 1, 0, 5, 4, 3, 0, True), 3))
