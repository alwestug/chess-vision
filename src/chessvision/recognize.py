"""Kare görüntüsünden taş tanıma.

Yöntem: her kare 32x32'ye indirilir, kendi arka planından (köşe yamaları)
çıkarılır ve birim vektöre normalize edilir. Böylece tahta teması (açık/koyu
kare rengi) sonucu etkilemez. Tanıma, toplanan şablonlara en yakın komşu
(correlation) ile yapılır.

`data/templates/` altındaki klasör adları:
    wP wN wB wR wQ wK  -> beyaz taşlar
    bP bN bB bR bQ bK  -> siyah taşlar
    bos                -> boş kare

(Windows dosya sistemi büyük/küçük harfe duyarsız olduğu için "P" ve "p"
ayrı klasör olamaz; bu yüzden w/b öneki kullanılır.)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import geometry
from .config import TEMPLATES_DIR

EMPTY = "."
UNKNOWN = "?"

PIECE_LABELS = ["P", "N", "B", "R", "Q", "K", "p", "n", "b", "r", "q", "k"]
ALL_LABELS = PIECE_LABELS + [EMPTY]

# etiket <-> klasör adı eşlemesi
_LABEL_TO_FOLDER = {**{s: "w" + s for s in "PNBRQK"}, **{s.lower(): "b" + s for s in "PNBRQK"}, EMPTY: "bos"}
_FOLDER_TO_LABEL = {v: k for k, v in _LABEL_TO_FOLDER.items()}

_LABEL_HELP = "P N B R Q K (beyaz) / p n b r q k (siyah) / . (boş)"

# Arka plandan "belirgin" sayılan parlaklık farkı (0..1). Ekran görüntüsü
# gürültüsünün üstünde, taşların çoğunu yakalayacak kadar düşük.
CONTRAST_DELTA = 0.08


def label_to_folder(label: str) -> str:
    """Etiketi git'e uygun klasör adına çevirir ('P' -> 'wP')."""
    if label not in _LABEL_TO_FOLDER:
        raise ValueError(f"geçersiz etiket: {label!r}. Geçerli: {_LABEL_HELP}")
    return _LABEL_TO_FOLDER[label]


def folder_to_label(folder: str) -> str | None:
    """Klasör adını etikete çevirir ('wP' -> 'P'); tanınmayan klasörde ``None``."""
    return _FOLDER_TO_LABEL.get(folder)


def analyze_cell(cell: np.ndarray, size: int = 32) -> tuple[np.ndarray, float, float]:
    """Kareyi sabit boyutlu, arka plandan arındırılmış birim vektöre çevirir.

    Returns:
        (feature, energy, coverage):
        ``feature`` 1 boyutlu birim vektör, ``energy`` ortalama sapma,
        ``coverage`` arka plandan belirgin şekilde sapan piksel oranı
        (boş kare tespiti bunu kullanır; taş rengiyle ölçeklenmez).
    """
    import cv2

    if cell is None or cell.size == 0:
        return np.zeros(size * size, dtype=np.float32), 0.0, 0.0

    img = cv2.resize(cell, (size, size), interpolation=cv2.INTER_AREA)
    if img.ndim == 2:
        gray = img.astype(np.float32)
    else:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gray /= 255.0

    band = max(2, size // 8)
    patches = [gray[:band, :band], gray[:band, -band:], gray[-band:, :band], gray[-band:, -band:]]
    background = float(np.median([np.median(p) for p in patches]))

    difference = gray - background
    energy = float(np.mean(np.abs(difference)))
    coverage = float(np.mean(np.abs(difference) > CONTRAST_DELTA))

    feature = difference - difference.mean()
    norm = float(np.linalg.norm(feature))
    if norm > 1e-6:
        feature /= norm
    return feature.ravel().astype(np.float32), energy, coverage


def normalize_cell(cell: np.ndarray, size: int = 32) -> tuple[np.ndarray, float]:
    """Geriye dönük uyumluluk: (feature, energy) döndürür."""
    feature, energy, _ = analyze_cell(cell, size)
    return feature, energy


class TemplateBank:
    """`data/templates/` altında toplanan taş görüntülerinden oluşan şablon bankası."""

    def __init__(
        self,
        root: Path | str | None = None,
        size: int = 32,
        empty_coverage: float = 0.10,
        unknown_distance: float = 0.42,
    ) -> None:
        self.root = Path(root) if root is not None else TEMPLATES_DIR
        self.size = int(size)
        self.empty_coverage = float(empty_coverage)
        self.unknown_distance = float(unknown_distance)
        self.vectors: dict[str, list[np.ndarray]] = {}
        self._load()

    # -- yükleme -------------------------------------------------------
    def _load(self) -> None:
        import cv2

        if not self.root.exists():
            return
        for folder in sorted(self.root.iterdir()):
            if not folder.is_dir():
                continue
            label = folder_to_label(folder.name)
            if label is None:
                continue
            for image_path in sorted(folder.glob("*.png")):
                image = cv2.imread(str(image_path))
                if image is None:
                    continue
                feature, _ = normalize_cell(image, self.size)
                self.vectors.setdefault(label, []).append(feature)

    # -- sorgu ---------------------------------------------------------
    @property
    def labels(self) -> list[str]:
        return sorted(self.vectors)

    def counts(self) -> dict[str, int]:
        return {label: len(vecs) for label, vecs in sorted(self.vectors.items())}

    def __len__(self) -> int:
        return sum(len(v) for v in self.vectors.values())

    def __bool__(self) -> bool:
        return len(self) > 0

    def classify(self, cell: np.ndarray) -> tuple[str, float]:
        """Bir kareyi etiketler. Dönen ikinci değer mesafedir (küçük = emin)."""
        feature, _, coverage = analyze_cell(cell, self.size)

        # Boş kare: arka plandan sapan piksel yok. Taşın rengi/ölçeğinden
        # bağımsız çalışsın diye enerji yerine kapsama oranı kullanılır.
        if coverage < self.empty_coverage:
            return EMPTY, 0.0

        piece_labels = [lab for lab in self.vectors if lab != EMPTY]
        if not piece_labels:
            return UNKNOWN, float("inf")

        best_label, best_distance = UNKNOWN, float("inf")
        for label in piece_labels:
            similarity = max(float(np.dot(feature, vec)) for vec in self.vectors[label])
            distance = 1.0 - similarity
            if distance < best_distance:
                best_label, best_distance = label, distance

        if best_distance > self.unknown_distance:
            return UNKNOWN, best_distance
        return best_label, best_distance


def classify_board(
    board_img: np.ndarray, bank: TemplateBank, grid: int = geometry.GRID
) -> tuple[list[list[str]], list[list[float]]]:
    """Kuş bakışı tahta görüntüsünü 8x8 etiket ve mesafe ızgarasına çevirir."""
    cells = geometry.split_cells(board_img, grid)
    labels = [[EMPTY] * grid for _ in range(grid)]
    distances = [[0.0] * grid for _ in range(grid)]
    for r in range(grid):
        for c in range(grid):
            labels[r][c], distances[r][c] = bank.classify(cells[r][c])
    return labels, distances


def piece_at(grid: list[list[str]], square: str, orientation: str = "white") -> str:
    row, col = geometry.square_coords(square, orientation)
    return grid[row][col]


def grid_to_fen(grid: list[list[str]], orientation: str = "white") -> str:
    """Izgaradan (sıra ve kale hakları bilinmeden) FEN yerleşimini üretir."""
    ranks = []
    for rank in range(8, 0, -1):
        empty = 0
        chunk = ""
        for file_index in range(8):
            square = f"{geometry.FILES[file_index]}{rank}"
            label = piece_at(grid, square, orientation)
            if label in (EMPTY, UNKNOWN):
                empty += 1
            else:
                if empty:
                    chunk += str(empty)
                    empty = 0
                chunk += label
        if empty:
            chunk += str(empty)
        ranks.append(chunk)
    return "/".join(ranks) + " w - - 0 1"


def ascii_grid(grid: list[list[str]], orientation: str = "white") -> str:
    """Izgarayı terminalde okunur biçimde çizer."""
    lines = ["    a b c d e f g h", "  +-----------------+"]
    for row in range(8):
        rank = 8 - row if orientation == "white" else row + 1
        cells = " ".join(grid[row][col] for col in range(8))
        lines.append(f"{rank} | {cells} |")
    lines.append("  +-----------------+")
    lines.append("    a b c d e f g h")
    return "\n".join(lines)
