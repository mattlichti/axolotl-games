import random

import pytest

from minesweeper.board import LOST, PLAYING, WON, Board


def make_board(width, height, axolotls):
    board = Board(width, height, len(axolotls))
    board.axolotls = set(axolotls)
    return board


@pytest.mark.parametrize("size", [(9, 9, 10), (16, 16, 40), (30, 16, 99)])
@pytest.mark.parametrize("seed", range(20))
def test_first_reveal_is_safe_and_opens_an_area(size, seed):
    board = Board(*size, rng=random.Random(seed))
    board.reveal((0, 0))
    assert board.state != LOST
    assert len(board.axolotls) == size[2]
    assert {(0, 0), (1, 0), (0, 1), (1, 1)} <= board.revealed


def test_count_includes_diagonals_and_handles_edges():
    board = make_board(3, 3, [(1, 1), (2, 2)])
    assert board.count((0, 0)) == 1
    assert board.count((2, 1)) == 2


def test_flood_stops_at_numbers():
    board = make_board(5, 1, [(3, 0)])
    board.reveal((0, 0))
    assert board.revealed == {(0, 0), (1, 0), (2, 0)}
    assert board.state == PLAYING


def test_revealing_an_axolotl_loses_and_ends_input():
    board = make_board(3, 3, [(1, 1)])
    board.reveal((1, 1))
    assert board.state == LOST
    board.reveal((0, 0))
    board.toggle_flag((0, 0))
    assert board.revealed == {(1, 1)} and not board.flags


def test_revealing_every_safe_cell_wins_and_flags_the_rest():
    board = make_board(4, 1, [(3, 0)])
    board.reveal((0, 0))
    assert board.state == WON
    assert board.flags == {(3, 0)}


def test_flagged_cell_cannot_be_revealed():
    board = make_board(3, 3, [(1, 1)])
    board.toggle_flag((1, 1))
    board.reveal((1, 1))
    assert board.state == PLAYING and not board.revealed


def test_chord_needs_matching_flags():
    board = make_board(3, 3, [(0, 0)])
    board.reveal((1, 1))
    board.reveal((1, 1))
    assert board.revealed == {(1, 1)}
    board.toggle_flag((0, 0))
    board.reveal((1, 1))
    assert board.state == WON


def test_chord_with_wrong_flag_loses():
    board = make_board(3, 3, [(0, 0)])
    board.reveal((1, 1))
    board.toggle_flag((2, 2))
    board.reveal((1, 1))
    assert board.state == LOST
