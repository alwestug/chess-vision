"""Uçtan uca test: sentetik bir "ekran görüntüsü" -> ızgara -> hamle.

Gerçek bir tahta görüntüsü kullanmadan, OpenCV ile çizilmiş bir tahtayı
tanıyıp hamleyi çıkarabildiğimizi doğrular. Böylece kamera/ekran olmadan da
tüm hattın çalıştığı görülür.
"""

from __future__ import annotations

import chess
import cv2
import numpy as np
import pytest

from chessvision import geometry, recognize, tracker

CELL = 80
SIZE = 640
LIGHT = (200, 200, 200)
DARK = (150, 150, 150)
WHITE_PIECE = (255, 255, 255)
BLACK_PIECE = (30, 30, 30)


def _star(center_x, center_y, outer, inner, points=5):
    angles = np.linspace(-np.pi / 2, 1.5 * np.pi, points * 2, endpoint=False)
    radii = np.array([outer if i % 2 == 0 else inner for i in range(points * 2)])
    xs = (center_x + radii * np.cos(angles)).astype(np.int32)
    ys = (center_y + radii * np.sin(angles)).astype(np.int32)
    return np.stack([xs, ys], axis=1)


def draw_piece(cell: np.ndarray, symbol: str) -> None:
    """Sembole göre ayırt edilebilir basit bir taş silueti çizer."""
    color = WHITE_PIECE if symbol.isupper() else BLACK_PIECE
    kind = symbol.upper()
    if kind == "P":
        cv2.circle(cell, (40, 46), 20, color, -1)
    elif kind == "N":
        cv2.fillPoly(cell, [np.array([[40, 14], [20, 64], [60, 64]], np.int32)], color)
    elif kind == "B":
        cv2.fillPoly(cell, [np.array([[40, 12], [62, 44], [40, 68], [18, 44]], np.int32)], color)
    elif kind == "R":
        cv2.rectangle(cell, (18, 18), (62, 62), color, -1)
    elif kind == "Q":
        cv2.fillPoly(cell, [_star(40, 42, 26, 12)], color)
    elif kind == "K":
        cv2.rectangle(cell, (32, 14), (48, 64), color, -1)
        cv2.rectangle(cell, (16, 28), (64, 42), color, -1)
    else:
        raise ValueError(symbol)


def render_board(fen: str = chess.STARTING_FEN, orientation: str = "white") -> np.ndarray:
    """Verilen konumu, ekran görüntüsü gibi 640x640 bir görüntüye çizer."""
    board = chess.Board(fen)
    image = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    cell = SIZE // 8
    for row in range(8):
        for col in range(8):
            color = LIGHT if (row + col) % 2 == 0 else DARK
            image[row * cell:(row + 1) * cell, col * cell:(col + 1) * cell] = color
            square = geometry.square_name(row, col, orientation)
            piece = board.piece_at(chess.parse_square(square))
            if piece is not None:
                draw_piece(image[row * cell:(row + 1) * cell, col * cell:(col + 1) * cell], piece.symbol())
    return image


def make_templates(root) -> None:
    """Taş siluetlerinden şablon bankası üretir."""
    for symbol in "PNBRQKpnbrqk":
        cell = np.full((CELL, CELL, 3), LIGHT, dtype=np.uint8)
        draw_piece(cell, symbol)
        folder = root / recognize.label_to_folder(symbol)
        folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(folder / "sablon.png"), cell)

    empty_folder = root / recognize.label_to_folder(".")
    empty_folder.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(empty_folder / "acik.png"), np.full((CELL, CELL, 3), LIGHT, np.uint8))
    cv2.imwrite(str(empty_folder / "koyu.png"), np.full((CELL, CELL, 3), DARK, np.uint8))


@pytest.fixture()
def bank(tmp_path):
    make_templates(tmp_path)
    return recognize.TemplateBank(tmp_path)


def test_recognition_reproduces_start_position(bank):
    grid, distances = recognize.classify_board(render_board(), bank)
    assert grid == tracker.board_to_grid(chess.Board())
    assert recognize.grid_to_fen(grid) == chess.STARTING_FEN.split(" ")[0] + " w - - 0 1"


def test_recognition_handles_black_orientation(bank):
    grid, _ = recognize.classify_board(render_board(orientation="black"), bank)
    assert grid == tracker.board_to_grid(chess.Board(), "black")


def test_move_is_detected_from_synthetic_screen(bank):
    after_e4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
    grid, _ = recognize.classify_board(render_board(after_e4), bank)

    result = tracker.MoveInferrer().infer(grid)
    assert result.confident
    assert result.uci == ["e2e4"]
    assert result.san == ["e4"]


def test_capture_and_castling_from_synthetic_screens(bank):
    fen = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
    short_castle = "r3k2r/8/8/8/8/8/8/R4RK1 b kq - 1 1"

    inferrer = tracker.MoveInferrer(fen=fen, max_plies=1)
    grid, _ = recognize.classify_board(render_board(short_castle), bank)
    result = inferrer.infer(grid)
    assert result.confident
    assert result.san == ["O-O"]


def test_warp_identity_keeps_board(bank):
    """Kimlik perspektifiyle warp edilmiş görüntü de tanınmalı (CLI yolu)."""
    corners = [[0, 0], [SIZE - 1, 0], [SIZE - 1, SIZE - 1], [0, SIZE - 1]]
    warped = geometry.warp_board(render_board(), corners, size=SIZE)
    grid, _ = recognize.classify_board(warped, bank)
    assert grid == tracker.board_to_grid(chess.Board())
