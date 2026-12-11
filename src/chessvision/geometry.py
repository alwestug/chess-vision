"""Tahta geometrisi: köşe sıralama, perspektif düzeltme, karelere bölme.

Bu modül OpenCV'yi yalnızca gerektiğinde içe aktarır; böylece köşe/kare
hesapları (ve testleri) OpenCV olmadan da çalışır.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np

FILES = "abcdefgh"
GRID = 8


def order_corners(points: Sequence[Sequence[float]]) -> np.ndarray:
    """4 köşeyi sol-üst, sağ-üst, sağ-alt, sol-alt sırasına dizer.

    Kullanıcı köşelere hangi sırayla tıklarsa tıklasın sonuç aynıdır.
    """
    pts = np.asarray(points, dtype=np.float32).reshape(-1, 2)
    if pts.shape[0] != 4:
        raise ValueError(f"4 köşe gerekli, {pts.shape[0]} geldi")

    total = pts.sum(axis=1)          # x + y
    diff = pts[:, 0] - pts[:, 1]     # x - y

    tl = pts[int(np.argmin(total))]
    br = pts[int(np.argmax(total))]
    tr = pts[int(np.argmax(diff))]
    bl = pts[int(np.argmin(diff))]
    ordered = np.array([tl, tr, br, bl], dtype=np.float32)

    if len({tuple(p) for p in ordered.tolist()}) != 4:
        raise ValueError("Köşeler çakışıyor; lütfen 4 farklı köşeye tıkla")
    return ordered


def warp_board(frame: np.ndarray, corners: Sequence[Sequence[float]], size: int = 800) -> np.ndarray:
    """Tahtayı kuş bakışı, kare bir görüntüye dönüştürür."""
    import cv2

    src = order_corners(corners)
    dst = np.array(
        [[0, 0], [size - 1, 0], [size - 1, size - 1], [0, size - 1]], dtype=np.float32
    )
    matrix = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(frame, matrix, (size, size))


def cell_bounds(size: int, grid: int = GRID) -> list[tuple[int, int, int, int]]:
    """Kare sınırlarını (y0, y1, x0, x1) satır-öncelikli sırayla döndürür."""
    edges = np.linspace(0, size, grid + 1).round().astype(int)
    bounds = []
    for r in range(grid):
        for c in range(grid):
            bounds.append((int(edges[r]), int(edges[r + 1]), int(edges[c]), int(edges[c + 1])))
    return bounds


def split_cells(board_img: np.ndarray, grid: int = GRID) -> list[list[np.ndarray]]:
    """Kuş bakışı tahta görüntüsünü 8x8 kareye böler.

    Dönen liste ``cells[row][col]`` biçimindedir; (0, 0) ekrandaki sol-üst karedir.
    """
    height, width = board_img.shape[:2]
    if height != width:
        raise ValueError("Tahta görüntüsü kare olmalı")
    bounds = cell_bounds(height, grid)
    cells: list[list[np.ndarray]] = [[] for _ in range(grid)]
    for r in range(grid):
        for c in range(grid):
            y0, y1, x0, x1 = bounds[r * grid + c]
            cells[r].append(board_img[y0:y1, x0:x1])
    return cells


def square_name(row: int, col: int, orientation: str = "white") -> str:
    """Izgara hücresini satranç karesine çevirir (ör. (0, 0) -> 'a8')."""
    if not (0 <= row < GRID and 0 <= col < GRID):
        raise ValueError("row/col 0..7 aralığında olmalı")
    if orientation == "white":
        rank = GRID - row
        file_index = col
    else:
        rank = row + 1
        file_index = GRID - 1 - col
    return f"{FILES[file_index]}{rank}"


def square_coords(name: str, orientation: str = "white") -> tuple[int, int]:
    """Satranç karesini ızgara hücresine çevirir (ör. 'a8' -> (0, 0))."""
    if len(name) != 2 or name[0] not in FILES or name[1] not in "12345678":
        raise ValueError(f"geçersiz kare adı: {name!r}")
    file_index = FILES.index(name[0])
    rank = int(name[1])
    if orientation == "white":
        return GRID - rank, file_index
    return rank - 1, GRID - 1 - file_index
