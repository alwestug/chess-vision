"""chess-vision: ekrandaki satranç tahtasını tanıyıp hamleleri takip eden araç.

Paket, üç katmandan oluşur:

1. :mod:`chessvision.capture` / :mod:`chessvision.geometry`
   Ekran görüntüsünü alır, tahtayı bulur ve 64 kareye böler.
2. :mod:`chessvision.recognize`
   Her karedeki taşı şablon eşleştirmesi ile tanır.
3. :mod:`chessvision.tracker`
   Tanınan tahta görüntüsünü, geçerli hamle listesiyle karşılaştırarak
   oynanan hamleyi (SAN/UCI) çıkarır.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
