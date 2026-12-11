"""Komut satırı arayüzü.

Kullanım:
    python -m chessvision doctor      # ortam + şablon kontrolü
    python -m chessvision calibrate   # tahtanın 4 köşesine tıkla
    python -m chessvision collect     # taş şablonlarını topla
    python -m chessvision snapshot    # tek kare: ızgara + FEN
    python -m chessvision watch       # canlı izle, hamleleri yazdır
"""

from __future__ import annotations

import argparse
import importlib
import os
import sys
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

from . import capture, geometry, recognize, tracker
from .config import DEBUG_DIR, TEMPLATES_DIR, Config

MAX_W, MAX_H = 1500, 860
LABEL_HELP = "P N B R Q K = beyaz, p n b r q k = siyah, . = boş"


class Viewer:
    """Ekrana sığan, tıklama koordinatlarını doğru ölçekleyen basit pencere."""

    def __init__(self, name: str, max_w: int = MAX_W, max_h: int = MAX_H) -> None:
        self.name = name
        self.max_w = max_w
        self.max_h = max_h
        self.scale = 1.0
        cv2.namedWindow(self.name, cv2.WINDOW_AUTOSIZE)

    def on_click(self, callback) -> None:
        def handler(event, x, y, flags, param) -> None:
            if event == cv2.EVENT_LBUTTONDOWN:
                callback(int(round(x / self.scale)), int(round(y / self.scale)))

        cv2.setMouseCallback(self.name, handler)

    def show(self, image: np.ndarray, wait: int = 20) -> int:
        height, width = image.shape[:2]
        self.scale = min(1.0, self.max_w / width, self.max_h / height)
        frame = image
        if self.scale < 0.999:
            frame = cv2.resize(image, None, fx=self.scale, fy=self.scale, interpolation=cv2.INTER_AREA)
        cv2.imshow(self.name, frame)
        return cv2.waitKey(wait) & 0xFF

    def close(self) -> None:
        cv2.destroyWindow(self.name)
        cv2.waitKey(1)


def _load_frame(image: Path | None) -> np.ndarray:
    if image:
        frame = cv2.imread(str(image))
        if frame is None:
            raise SystemExit(f"Görüntü açılamadı: {image}")
        return frame
    return capture.grab()


def _parse_corners(text: str) -> list[list[int]]:
    try:
        points = [[int(float(v)) for v in part.split(",")] for part in text.split(";") if part.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("biçim: 'x1,y1;x2,y2;x3,y3;x4,y4'") from exc
    if len(points) != 4 or any(len(p) != 2 for p in points):
        raise argparse.ArgumentTypeError("tam olarak 4 köşe gerekli")
    return points


def _banner(image: np.ndarray, lines: list[str], color=(0, 0, 255)) -> np.ndarray:
    display = image.copy()
    height, width = display.shape[:2]
    box_height = 22 * len(lines) + 10
    overlay = display.copy()
    cv2.rectangle(overlay, (0, 0), (width, box_height), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, display, 0.45, 0, display)
    for i, line in enumerate(lines):
        cv2.putText(
            display, line, (8, 20 + i * 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA
        )
    return display


def _annotate(
    board_img: np.ndarray,
    grid: list[list[str]],
    distances: list[list[float]],
    unknown_distance: float,
) -> np.ndarray:
    display = board_img.copy()
    cell = display.shape[0] // 8
    for row in range(8):
        for col in range(8):
            label = grid[row][col]
            if label in (recognize.EMPTY, None):
                continue
            confident = distances[row][col] <= unknown_distance
            color = (0, 200, 0) if confident else (0, 0, 255)
            cv2.putText(
                display,
                label,
                (col * cell + 5, row * cell + cell // 2 + 8),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.75,
                color,
                2,
                cv2.LINE_AA,
            )
    return display


def _bank(cfg: Config) -> recognize.TemplateBank:
    return recognize.TemplateBank(
        empty_coverage=cfg.empty_coverage, unknown_distance=cfg.unknown_distance
    )


# --------------------------------------------------------------------- #
# calibrate
# --------------------------------------------------------------------- #
def cmd_calibrate(args: argparse.Namespace) -> int:
    cfg = Config.load()
    frame = _load_frame(args.image)
    viewer = Viewer("chess-vision | kalibrasyon")
    corners: list[list[int]] = []

    def on_click(x: int, y: int) -> None:
        if len(corners) < 4:
            corners.append([x, y])

    viewer.on_click(on_click)

    while True:
        display = frame.copy()
        for index, (x, y) in enumerate(corners):
            cv2.circle(display, (x, y), 9, (0, 0, 255), -1)
            cv2.putText(
                display,
                str(index + 1),
                (x + 14, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.0,
                (0, 0, 255),
                2,
                cv2.LINE_AA,
            )
        for start, end in zip(corners, corners[1:]):
            cv2.line(display, tuple(start), tuple(end), (0, 255, 0), 2)

        if len(corners) == 4:
            hint = "S = kaydet    R = sifirla    Q = cikis"
            try:
                ordered = geometry.order_corners(corners)
                cv2.polylines(display, [ordered.astype(np.int32)], True, (0, 255, 0), 3)
            except ValueError:
                cv2.putText(
                    display,
                    "Koseler cakisiyor - R ile sifirla",
                    (20, 80),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.9,
                    (0, 0, 255),
                    2,
                    cv2.LINE_AA,
                )
        else:
            hint = f"Tahtanin 4 kosesine tikla ({len(corners)}/4)    R = sifirla    Q = cikis"

        cv2.putText(display, hint, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2, cv2.LINE_AA)

        key = viewer.show(display)
        if key in (ord("q"), 27):
            viewer.close()
            print("İptal edildi.")
            return 1
        if key == ord("r"):
            corners.clear()
        if key == ord("s") and len(corners) == 4:
            try:
                ordered = geometry.order_corners(corners)
            except ValueError as exc:
                print(exc)
                continue
            cfg.corners = ordered.astype(int).tolist()
            if args.orientation:
                cfg.orientation = args.orientation
            path = cfg.save()
            DEBUG_DIR.mkdir(parents=True, exist_ok=True)
            preview_path = DEBUG_DIR / "board_preview.png"
            cv2.imwrite(str(preview_path), geometry.warp_board(frame, cfg.corners, size=640))
            viewer.close()
            print(f"Kalibrasyon kaydedildi: {path}")
            print(f"Önizleme: {preview_path}")
            print("Kontrol et: tahta düzgün hizalandıysa 'collect' ile şablon topla.")
            return 0


# --------------------------------------------------------------------- #
# collect
# --------------------------------------------------------------------- #
def cmd_collect(args: argparse.Namespace) -> int:
    cfg = Config.load()
    if not cfg.ready:
        print("Tahta kalibre edilmemiş. Önce: python -m chessvision calibrate")
        return 1

    size = int(args.size)
    cell_px = size // 8
    viewer = Viewer("chess-vision | sablon toplama")
    state: dict = {"cell": None, "cells": None}

    def on_click(x: int, y: int) -> None:
        state["cell"] = (min(7, y * 8 // size), min(7, x * 8 // size))

    viewer.on_click(on_click)
    print("Etiketler:", LABEL_HELP)
    print("Kareye tıkla -> terminale etiketi yaz. Boş bırakırsan atlanır. Q = bitir.\n")

    saved = 0
    while True:
        board_img = geometry.warp_board(capture.grab(), cfg.corners, size=size)
        cells = geometry.split_cells(board_img)
        state["cells"] = cells

        display = board_img.copy()
        for line in range(1, 8):
            position = line * cell_px
            cv2.line(display, (position, 0), (position, size), (0, 200, 0), 1)
            cv2.line(display, (0, position), (size, position), (0, 200, 0), 1)
        for row in range(8):
            for col in range(8):
                cv2.putText(
                    display,
                    geometry.square_name(row, col, cfg.orientation),
                    (col * cell_px + 3, row * cell_px + 14),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.32,
                    (0, 160, 0),
                    1,
                )
        display = _banner(display, [f"Kareye tikla, etiketi yaz. Kaydedilen: {saved}    Q = bitir"])

        key = viewer.show(display, 15)
        if key in (ord("q"), 27):
            break

        picked = state["cell"]
        if picked is None:
            continue
        state["cell"] = None
        row, col = picked
        square = geometry.square_name(row, col, cfg.orientation)

        highlight = display.copy()
        cv2.rectangle(
            highlight,
            (col * cell_px, row * cell_px),
            ((col + 1) * cell_px, (row + 1) * cell_px),
            (0, 0, 255),
            2,
        )
        cv2.putText(
            highlight, square, (col * cell_px + 6, row * cell_px + cell_px - 8),
            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA,
        )
        viewer.show(highlight, 1)

        label = input(f"[{square}] etiket (boş = atla): ").strip()
        if not label:
            continue
        if label == "bos":
            label = recognize.EMPTY
        try:
            folder = TEMPLATES_DIR / recognize.label_to_folder(label)
        except ValueError as exc:
            print(f"  {exc}")
            continue

        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{square}_{int(time.time() * 1000)}.png"
        cv2.imwrite(str(target), cells[row][col])
        saved += 1
        print(f"  + {folder.name}/{target.name}")

    viewer.close()
    bank = _bank(cfg)
    print(f"\nToplam {len(bank)} şablon: {bank.counts() or 'boş'}")
    return 0


# --------------------------------------------------------------------- #
# snapshot
# --------------------------------------------------------------------- #
def cmd_snapshot(args: argparse.Namespace) -> int:
    cfg = Config.load()
    corners = args.corners or cfg.corners
    if not corners:
        print("Tahta kalibre edilmemiş. Önce: python -m chessvision calibrate")
        return 1

    frame = _load_frame(args.image)
    board_img = geometry.warp_board(frame, corners, size=int(args.size))
    bank = _bank(cfg)
    if not bank:
        print("Uyarı: şablon bankası boş; her kare '?' görünecek. 'collect' ile şablon topla.\n")

    grid, distances = recognize.classify_board(board_img, bank)
    print(recognize.ascii_grid(grid, cfg.orientation))
    print("\nFEN (tahmini):", recognize.grid_to_fen(grid, cfg.orientation))

    unknown = sum(1 for row in grid for label in row if label == recognize.UNKNOWN)
    valid = [d for row in distances for d in row if np.isfinite(d)]
    mean_distance = float(np.mean(valid)) if valid else float("nan")
    print(f"Bilinmeyen kare: {unknown}    ortalama mesafe: {mean_distance:.3f}")

    if args.out:
        annotated = _annotate(board_img, grid, distances, cfg.unknown_distance)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(args.out), annotated)
        print(f"Görsel kaydedildi: {args.out}")
    return 0


# --------------------------------------------------------------------- #
# watch
# --------------------------------------------------------------------- #
def cmd_watch(args: argparse.Namespace) -> int:
    cfg = Config.load()
    if not cfg.ready:
        print("Tahta kalibre edilmemiş. Önce: python -m chessvision calibrate")
        return 1
    bank = _bank(cfg)
    if not bank:
        print("Şablon bankası boş. Önce: python -m chessvision collect")
        return 1

    inferrer = tracker.MoveInferrer(
        fen=args.fen, max_plies=cfg.max_plies, max_mismatches=cfg.max_mismatches
    )
    need = max(1, int(args.stable))
    recent: deque = deque(maxlen=need)
    viewer = Viewer("chess-vision | canli")
    started = time.time()
    log_path = Path(args.log) if args.log else None
    if log_path:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("", encoding="utf-8")

    history: list[str] = []
    last_status_time = 0.0
    print("İzleme başladı. Çıkmak için pencereye tıkla ve Q/ESC'ye bas.\n")

    while True:
        if args.seconds and time.time() - started > args.seconds:
            break

        frame = capture.grab()
        board_img = geometry.warp_board(frame, cfg.corners, size=int(args.size))
        grid, distances = recognize.classify_board(board_img, bank)
        found = inferrer.infer(grid, cfg.orientation)

        if found.confident:
            recent.append(tuple(found.uci))
            if len(recent) == need and len(set(recent)) == 1:
                fen_before = inferrer.board.fen()
                if inferrer.accept(found):
                    line = tracker.format_move_line(fen_before, found.san)
                    history.append(line)
                    print(line, flush=True)
                    if log_path:
                        with log_path.open("a", encoding="utf-8") as handle:
                            handle.write(line + "\n")
                recent.clear()
        else:
            recent.clear()
            now = time.time()
            if now - last_status_time > 2.0:
                last_status_time = now
                detail = "konum bekleniyor" if found.mismatches <= 2 else "tahta tanınmadı"
                print(f"  [senkron bekleniyor] {detail} (uyumsuzluk={found.mismatches})")

        status = " ".join(history[-2:]) if history else "hamle bekleniyor..."
        display = _annotate(board_img, grid, distances, cfg.unknown_distance)
        display = _banner(
            display,
            [
                f"SAN: {status}",
                f"Sıra: {'beyaz' if inferrer.board.turn else 'siyah'}   "
                f"durum: {'hazır' if found.confident else 'bekliyor'}",
            ],
        )
        key = viewer.show(display, int(cfg.poll_ms))
        if key in (ord("q"), 27):
            break

    viewer.close()
    print(f"\nToplam {len(history)} hamle izlendi.")
    if log_path:
        print(f"Kayıt: {log_path}")
    return 0


# --------------------------------------------------------------------- #
# doctor
# --------------------------------------------------------------------- #
def cmd_doctor(args: argparse.Namespace) -> int:
    print(f"Python: {sys.version.split()[0]}")
    for module_name in ("numpy", "cv2", "mss", "chess"):
        try:
            module = importlib.import_module(module_name)
            print(f"{module_name}: {getattr(module, '__version__', '?')}")
        except Exception as exc:  # pragma: no cover - ortam hatası
            print(f"{module_name}: YOK ({exc})")

    cfg = Config.load()
    print(f"Kalibrasyon: {'hazır' if cfg.ready else 'yok'}")
    if cfg.ready:
        print(f"  köşeler: {cfg.corners}  yön: {cfg.orientation}")

    bank = _bank(cfg)
    print(f"Şablonlar: {bank.counts() or 'boş'} (toplam {len(bank)})")
    missing = [label for label in recognize.PIECE_LABELS if label not in bank.vectors]
    if missing:
        print(f"Eksik taş şablonları: {' '.join(missing)}")
    print(f"Şablon klasörü: {TEMPLATES_DIR}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chessvision",
        description="Ekrandaki online satranç tahtasını tanı ve hamleleri takip et.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    calibrate = subparsers.add_parser("calibrate", help="tahtanın 4 köşesini tıklayarak kalibre et")
    calibrate.add_argument("--image", type=Path, help="ekran görüntüsü yerine dosya kullan")
    calibrate.add_argument("--orientation", choices=["white", "black"], help="tahta yönü")
    calibrate.set_defaults(func=cmd_calibrate)

    collect = subparsers.add_parser("collect", help="taş şablonlarını topla")
    collect.add_argument("--size", type=int, default=640, help="tahta görüntü boyutu (px)")
    collect.set_defaults(func=cmd_collect)

    snapshot = subparsers.add_parser("snapshot", help="tek kare tanı: ızgara + FEN")
    snapshot.add_argument("--image", type=Path, help="ekran görüntüsü yerine dosya kullan")
    snapshot.add_argument("--corners", type=_parse_corners, help="'x1,y1;x2,y2;x3,y3;x4,y4'")
    snapshot.add_argument("--size", type=int, default=640)
    snapshot.add_argument("--out", type=Path, help="işaretli görüntüyü kaydet")
    snapshot.set_defaults(func=cmd_snapshot)

    watch = subparsers.add_parser("watch", help="canlı izle, hamleleri yazdır")
    watch.add_argument("--fen", help="başlangıç konumu (varsayılan: normal başlangıç)")
    watch.add_argument("--size", type=int, default=640)
    watch.add_argument("--stable", type=int, default=1, help="hamleyi kabul için gereken kararlı kare")
    watch.add_argument("--seconds", type=float, default=0, help="otomatik durma süresi (0 = sınırsız)")
    watch.add_argument("--log", type=Path, help="hamleleri dosyaya yaz")
    watch.set_defaults(func=cmd_watch)

    doctor = subparsers.add_parser("doctor", help="ortam ve şablon kontrolü")
    doctor.set_defaults(func=cmd_doctor)

    return parser


def _prepare_console() -> None:
    """Windows konsolunda Türkçe karakterlerin bozulmamasını sağlar."""
    if sys.platform == "win32":
        try:
            os.system("chcp 65001 >nul")
        except Exception:  # pragma: no cover - ortam hatası
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # pragma: no cover - bazı ortamlarda desteklenmez
            pass


def main(argv: list[str] | None = None) -> int:
    _prepare_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args) or 0)


if __name__ == "__main__":
    raise SystemExit(main())
