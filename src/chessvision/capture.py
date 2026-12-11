"""Ekran görüntüsü alma (Windows/macOS/Linux, `mss` üzerinden)."""

from __future__ import annotations

from typing import Sequence

import numpy as np


def grab(region: Sequence[int] | None = None) -> np.ndarray:
    """Ekranın (veya bir bölgenin) BGR görüntüsünü döndürür.

    Args:
        region: ``(x, y, genişlik, yükseklik)``. ``None`` ise birincil monitör.
    """
    try:
        import mss
    except ImportError as exc:  # pragma: no cover - kurulum hatası
        raise RuntimeError("'mss' kurulu değil: pip install mss") from exc

    with mss.mss() as sct:
        if region is None:
            monitor = sct.monitors[1]
        else:
            x, y, width, height = (int(v) for v in region)
            if width <= 0 or height <= 0:
                raise ValueError("region genişlik/yükseklik pozitif olmalı")
            monitor = {"left": x, "top": y, "width": width, "height": height}

        shot = sct.grab(monitor)
        frame = np.frombuffer(shot.bgra, dtype=np.uint8).reshape(shot.height, shot.width, 4)

    return frame[:, :, :3].copy()


def monitor_size(index: int = 1) -> tuple[int, int]:
    """Monitörün (genişlik, yükseklik) bilgisini verir."""
    import mss

    with mss.mss() as sct:
        monitor = sct.monitors[index]
    return int(monitor["width"]), int(monitor["height"])
