import math
import random

import pytest

from pinball.table import (DIVIDER, LAUNCH_X, LAUNCH_Y, LEFT, LETTER_POINTS, RIGHT, START_BALLS, WORD,
                   WORD_POINTS, Ball, Table)

FRAME = 1 / 60


def make_table(seed=0):
    return Table(random.Random(seed))


def run(table, seconds):
    for _ in range(round(seconds / FRAME)):
        table.update(FRAME)


def launch(table, charge_time):
    table.press_plunger()
    run(table, charge_time)
    table.release_plunger()


def place(table, x, y, vx=0.0, vy=0.0):
    ball = Ball(x, y, vx, vy)
    ball.launched = True
    table.balls = [ball]
    return ball


def test_ball_waits_on_plunger():
    table = make_table()
    run(table, 2)
    assert (table.waiting_ball.x, table.waiting_ball.y) == (LAUNCH_X, LAUNCH_Y)


@pytest.mark.parametrize("charge_time", [0.3, 0.6, 1.5])
def test_launch_reaches_playfield(charge_time):
    table = make_table()
    launch(table, charge_time)
    run(table, 1.5)
    assert table.balls[0].launched
    assert table.balls[0].x < DIVIDER


def test_weak_launch_rolls_back_to_plunger():
    table = make_table()
    launch(table, 0)
    run(table, 5)
    assert table.waiting_ball


def test_flipper_hits_ball_up_the_table():
    table = make_table()
    ball = place(table, 205, 640)
    table.flippers[0].held = True
    run(table, 0.1)
    assert ball.vy < -500


@pytest.mark.parametrize("seed", range(10))
def test_unattended_game_ends_with_balls_in_bounds(seed):
    table = make_table(seed)
    for _ in range(60 * 180):
        if table.waiting_ball:
            launch(table, 0.3 + seed * 0.07)
        table.update(FRAME)
        for ball in table.balls:
            assert LEFT < ball.x < RIGHT and ball.y > 10
            assert math.isfinite(ball.vx + ball.vy)
    assert table.over


def test_quick_drain_is_saved_once():
    table = make_table()
    table.save_used, table.save_left = True, 5
    place(table, 244, 735, vy=300)
    run(table, 0.2)
    assert table.balls_left == START_BALLS and table.waiting_ball
    place(table, 244, 735, vy=300)
    run(table, 0.2)
    assert table.balls_left == START_BALLS - 1


def test_losing_one_of_two_balls_keeps_playing():
    table = make_table()
    lost = place(table, 244, 760)
    survivor = place(table, 244, 400)
    table.balls.append(lost)
    table.update(FRAME)
    assert table.balls == [survivor]
    assert table.balls_left == START_BALLS


def test_spelling_word_adds_ball_and_multiplier():
    table = make_table()
    place(table, 244, 400)
    for i in range(len(WORD)):
        table.light(i, (0, 0))
    assert table.score == len(WORD) * LETTER_POINTS + WORD_POINTS
    assert table.multiplier == 2
    assert len(table.balls) == 2
    assert not table.lit
