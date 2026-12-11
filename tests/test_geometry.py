"""Tahta geometrisi testleri."""

from __future__ import annotations

import numpy as np
import pytest

from chessvision import geometry


def test_order_corners_shuffled_input():
    points = [[500, 520], [100, 100], [100, 520], [500, 100]]  # karışık sıra
    ordered = geometry.order_corners(points).tolist()
    assert ordered == [[100.0, 100.0], [500.0, 100.0], [500.0, 520.0], [100.0, 520.0]]


def test_order_corners_requires_four_points():
    with pytest.raises(ValueError):
        geometry.order_corners([[0, 0], [10, 0], [10, 10]])


def test_order_corners_rejects_duplicates():
    with pytest.raises(ValueError):
        geometry.order_corners([[0, 0], [0, 0], [10, 10], [0, 10]])


@pytest.mark.parametrize("orientation", ["white", "black"])
def test_square_name_coords_roundtrip(orientation):
    for row in range(8):
        for col in range(8):
            name = geometry.square_name(row, col, orientation)
            assert geometry.square_coords(name, orientation) == (row, col)


def test_square_names_white_view():
    assert geometry.square_name(0, 0, "white") == "a8"
    assert geometry.square_name(7, 0, "white") == "a1"
    assert geometry.square_name(7, 7, "white") == "h1"


def test_square_names_black_view():
    assert geometry.square_name(0, 0, "black") == "h1"
    assert geometry.square_name(0, 7, "black") == "a1"
    assert geometry.square_name(7, 7, "black") == "a8"


def test_split_cells_keeps_order():
    """Her kareye benzersiz renk koyup sırasının korunduğunu doğrular."""
    size, grid = 80, 8
    board = np.zeros((size, size, 3), dtype=np.uint8)
    colors = {}
    for row in range(grid):
        for col in range(grid):
            color = (row * 10 + 5, col * 10 + 5, 128)
            colors[(row, col)] = color
            board[row * 10:(row + 1) * 10, col * 10:(col + 1) * 10] = color

    cells = geometry.split_cells(board)
    for (row, col), color in colors.items():
        cell = cells[row][col]
        assert cell.shape[:2] == (10, 10)
        assert tuple(int(v) for v in cell[5, 5]) == color


def test_warp_board_axis_aligned_is_identity():
    board = np.zeros((80, 80, 3), dtype=np.uint8)
    board[10:20, 10:20] = (255, 0, 0)
    corners = [[0, 0], [79, 0], [79, 79], [0, 79]]
    warped = geometry.warp_board(board, corners, size=80)
    assert warped.shape == (80, 80, 3)
    assert tuple(int(v) for v in warped[15, 15]) == (255, 0, 0)


def test_cell_bounds_cover_whole_image():
    bounds = geometry.cell_bounds(64)
    assert len(bounds) == 64
    assert bounds[0] == (0, 8, 0, 8)
    assert bounds[-1] == (56, 64, 56, 64)
