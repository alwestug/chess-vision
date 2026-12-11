"""Hamle çıkarımı testleri: normal hamle, alma, rok, geçerken alma, terfi."""

from __future__ import annotations

import chess
import pytest

from chessvision import tracker


def observe(ucis, fen=chess.STARTING_FEN, orientation="white"):
    """Verilen hamleler oynandıktan sonraki tahtayı ızgara olarak döndürür."""
    board = chess.Board(fen)
    for uci in ucis:
        board.push_uci(uci)
    return tracker.board_to_grid(board, orientation)


def test_board_to_grid_matches_start_position():
    grid = tracker.board_to_grid(chess.Board())
    assert grid[0][0] == "r"
    assert grid[0][4] == "k"
    assert grid[1][0] == "p"
    assert grid[6][0] == "P"
    assert grid[7][4] == "K"
    assert grid[3][3] == "."


def test_board_to_grid_black_orientation_is_flipped():
    grid = tracker.board_to_grid(chess.Board(), "black")
    assert grid[0][0] == "R"      # ekranın sol-üstü h1
    assert grid[0][3] == "K"      # e1
    assert grid[7][3] == "k"      # e8
    assert grid[1][0] == "P"      # h2


def test_mismatches_counts_wrong_squares_only():
    grid = tracker.board_to_grid(chess.Board())
    assert tracker.mismatches(chess.Board(), grid) == 0

    broken = [row[:] for row in grid]
    broken[0][0] = "Q"
    assert tracker.mismatches(chess.Board(), broken) == 1

    unknown = [row[:] for row in grid]
    unknown[0][0] = tracker.UNKNOWN
    assert tracker.mismatches(chess.Board(), unknown) == 0


def test_simple_pawn_move():
    inferrer = tracker.MoveInferrer()
    result = inferrer.infer(observe(["e2e4"]))
    assert result.confident
    assert result.uci == ["e2e4"]
    assert result.san == ["e4"]
    assert result.mismatches == 0


def test_opponent_reply_is_inferred_in_two_plies():
    inferrer = tracker.MoveInferrer(max_plies=2)
    result = inferrer.infer(observe(["e2e4", "e7e5"]))
    assert result.confident
    assert result.uci == ["e2e4", "e7e5"]
    assert result.san == ["e4", "e5"]


def test_accept_advances_position():
    inferrer = tracker.MoveInferrer()
    result = inferrer.infer(observe(["e2e4"]))
    assert inferrer.accept(result)
    assert inferrer.board.fen().startswith("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b")


def test_capture_is_inferred():
    fen = "rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 2"
    inferrer = tracker.MoveInferrer(fen=fen, max_plies=1)
    result = inferrer.infer(observe(["e4d5"], fen=fen))
    assert result.confident
    assert result.uci == ["e4d5"]
    assert result.san == ["exd5"]


def test_castling_is_inferred():
    fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
    inferrer = tracker.MoveInferrer(fen=fen, max_plies=1)
    result = inferrer.infer(observe(["e1g1"], fen=fen))
    assert result.confident
    assert result.uci == ["e1g1"]
    assert result.san == ["O-O"]


def test_en_passant_is_inferred():
    fen = "rnbqkb1r/ppp1pppp/5n2/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3"
    inferrer = tracker.MoveInferrer(fen=fen, max_plies=1)
    result = inferrer.infer(observe(["e5d6"], fen=fen))
    assert result.confident
    assert result.uci == ["e5d6"]
    assert result.san == ["exd6"]


def test_promotion_is_inferred():
    fen = "8/P7/8/8/8/8/8/K6k w - - 0 1"
    inferrer = tracker.MoveInferrer(fen=fen, max_plies=1)
    result = inferrer.infer(observe(["a7a8q"], fen=fen))
    assert result.confident
    assert result.uci == ["a7a8q"]
    assert result.san == ["a8=Q+"]


def test_no_move_yet_is_not_confident():
    """Tahta değişmediyse hiçbir hamle kabul edilmemeli."""
    inferrer = tracker.MoveInferrer()
    result = inferrer.infer(tracker.board_to_grid(chess.Board()))
    assert not result.confident


def test_garbage_observation_is_not_confident():
    garbage = [["Q"] * 8 for _ in range(8)]
    inferrer = tracker.MoveInferrer()
    result = inferrer.infer(garbage)
    assert not result.confident


def test_unknown_squares_are_tolerated():
    inferrer = tracker.MoveInferrer()
    grid = observe(["e2e4"])
    grid[0][0] = tracker.UNKNOWN
    grid[4][4] = tracker.UNKNOWN
    result = inferrer.infer(grid)
    assert result.confident
    assert result.uci == ["e2e4"]


def test_black_view_orientation():
    inferrer = tracker.MoveInferrer()
    result = inferrer.infer(observe(["e2e4"], orientation="black"), orientation="black")
    assert result.confident
    assert result.uci == ["e2e4"]


def test_reset_returns_to_start_position():
    inferrer = tracker.MoveInferrer()
    inferrer.accept(inferrer.infer(observe(["e2e4"])))
    inferrer.reset()
    assert inferrer.board.fen() == chess.STARTING_FEN


def test_inference_bool_and_str():
    inferrer = tracker.MoveInferrer()
    result = inferrer.infer(observe(["d2d4"]))
    assert bool(result) is True
    assert str(result) == "d4"

    empty = tracker.Inference()
    assert bool(empty) is False
    assert str(empty) == "(hamle yok)"


def test_format_move_line_numbers_moves():
    fen = chess.STARTING_FEN
    line = tracker.format_move_line(fen, ["e4", "e5"])
    assert line == "1. e4 e5"

    line = tracker.format_move_line(fen, ["e4"])
    assert line == "1. e4"

    board = chess.Board()
    board.push_san("e4")
    line = tracker.format_move_line(board.fen(), ["e5", "Nf3"])
    assert line == "1... e5 2. Nf3"
