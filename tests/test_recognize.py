"""Taş tanıma testleri (sentetik görüntülerle, dış veri gerektirmez)."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from chessvision import recognize


def _blank(color=(120, 120, 120)):
    return np.full((48, 48, 3), color, dtype=np.uint8)


def _with_disk(color, radius=14):
    image = _blank()
    cv2.circle(image, (24, 24), radius, color, -1)
    return image


def _with_square(color):
    image = _blank()
    cv2.rectangle(image, (12, 12), (36, 36), color, -1)
    return image


def _write_templates(root):
    for label, image in {
        "P": _with_disk((240, 240, 240)),
        "p": _with_disk((20, 20, 20)),
        "N": _with_square((240, 240, 240)),
    }.items():
        folder = root / recognize.label_to_folder(label)
        folder.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(folder / "ornek.png"), image)


def test_normalize_cell_returns_unit_vector():
    feature, energy = recognize.normalize_cell(_with_disk((250, 250, 250)))
    assert feature.shape == (32 * 32,)
    assert abs(float(np.linalg.norm(feature)) - 1.0) < 1e-4
    assert energy > 0.0


def test_normalize_cell_flat_square_has_low_energy():
    _, energy = recognize.normalize_cell(_blank())
    assert energy < 0.01


def test_label_folder_mapping_is_windows_safe():
    assert recognize.label_to_folder("P") == "wP"
    assert recognize.label_to_folder("p") == "bP"
    assert recognize.label_to_folder(".") == "bos"
    assert recognize.folder_to_label("bos") == "."
    assert recognize.folder_to_label("wQ") == "Q"
    assert recognize.folder_to_label("bilinmeyen") is None


def test_template_bank_classifies_similar_pieces(tmp_path):
    _write_templates(tmp_path)
    bank = recognize.TemplateBank(tmp_path)

    assert bank.counts() == {"N": 1, "P": 1, "p": 1}

    label, distance = bank.classify(_with_disk((250, 250, 250), radius=13))
    assert label == "P"
    assert distance < 0.3

    label, _ = bank.classify(_with_disk((25, 25, 25), radius=13))
    assert label == "p"

    label, _ = bank.classify(_with_square((245, 245, 245)))
    assert label == "N"


def test_template_bank_marks_empty_square(tmp_path):
    _write_templates(tmp_path)
    empty_folder = tmp_path / recognize.label_to_folder(".")
    empty_folder.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(empty_folder / "bos.png"), _blank())

    bank = recognize.TemplateBank(tmp_path)
    label, distance = bank.classify(_blank((150, 150, 150)))
    assert label == recognize.EMPTY
    assert distance == 0.0


def test_template_bank_returns_unknown_when_far(tmp_path):
    _write_templates(tmp_path)
    bank = recognize.TemplateBank(tmp_path, unknown_distance=0.001)
    label, distance = bank.classify(_with_disk((250, 250, 250), radius=13))
    assert label == recognize.UNKNOWN
    assert distance > 0.001


def test_empty_bank_returns_unknown(tmp_path):
    bank = recognize.TemplateBank(tmp_path)
    assert len(bank) == 0
    assert not bank
    label, _ = bank.classify(_with_disk((250, 250, 250)))
    assert label == recognize.UNKNOWN


def test_grid_to_fen_and_ascii():
    grid = [[recognize.EMPTY] * 8 for _ in range(8)]
    grid[0][0] = "r"
    grid[0][7] = "r"
    grid[7][4] = "K"
    grid[6][0] = "P"

    fen = recognize.grid_to_fen(grid)
    assert fen == "r6r/8/8/8/8/8/P7/4K3 w - - 0 1"

    text = recognize.ascii_grid(grid)
    assert "8 | r . . . . . . r |" in text
    assert "1 | . . . . K . . . |" in text


def test_classify_board_builds_8x8_grids():
    class FakeBank:
        def classify(self, cell):
            return recognize.EMPTY, 0.0

    labels, distances = recognize.classify_board(np.zeros((64, 64, 3), np.uint8), FakeBank())
    assert len(labels) == len(distances) == 8
    assert all(len(row) == 8 for row in labels)
    assert labels[0][0] == recognize.EMPTY


def test_piece_at_respects_orientation():
    grid = [[recognize.EMPTY] * 8 for _ in range(8)]
    grid[0][0] = "K"  # sol-üst
    assert recognize.piece_at(grid, "a8", "white") == "K"
    assert recognize.piece_at(grid, "h1", "black") == "K"
