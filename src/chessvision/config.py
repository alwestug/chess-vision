"""Kalıcı ayarlar: tahtanın ekrandaki köşeleri, yönü ve tanıma eşikleri.

Ayar dosyası `data/config.json` içinde tutulur. Bu dosya makineye özeldir
(tahtanın piksel konumu), bu yüzden git'e eklenmez.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

# src/chessvision/config.py -> proje kökü
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
CONFIG_PATH = DATA_DIR / "config.json"
TEMPLATES_DIR = DATA_DIR / "templates"
DEBUG_DIR = DATA_DIR / "debug"


@dataclass
class Config:
    """Tahta konumu ve tanıma parametreleri.

    Attributes:
        corners: Tahtanın 4 köşesi (ekran pikseli). Sıra önemsiz, yüklemede
            otomatik olarak sol-üst, sağ-üst, sağ-alt, sol-alt olarak düzeltilir.
        orientation: ``"white"`` ise ekranın alt sırası 1. sıradır.
            ``"black"`` ise tahta siyah oyuncu gözünden görünüyordur.
        max_mismatches: Hamle çıkarımında izin verilen en fazla uyumsuz kare.
            0 = birebir eşleşme iste.
        max_plies: Bir karede kaç yarım hamleye kadar aranacağı
            (2 = kendi hamlen + rakibin cevabı).
        poll_ms: Canlı izleme döngüsünün bekleme süresi.
        unknown_distance: Şablon mesafesi bu değerin üstündeyse kare "?"
            (bilinmiyor) sayılır. Düşük = daha seçici.
        empty_coverage: Bir karenin boş sayılması için üst sınır: arka plandan
            belirgin şekilde sapan piksel oranı. 0.10 = karenin %10'undan azı
            farklıysa boş kabul et. Açık karedeki beyaz taşlar için 0.10 iyi bir
            başlangıçtır; gerekirse düşür.
    """

    corners: list[list[int]] | None = None
    orientation: str = "white"
    max_mismatches: int = 0
    max_plies: int = 2
    poll_ms: int = 350
    unknown_distance: float = 0.42
    empty_coverage: float = 0.10
    labels: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.orientation not in ("white", "black"):
            raise ValueError(f"orientation 'white' veya 'black' olmalı, alınan: {self.orientation!r}")
        if self.corners is not None:
            if len(self.corners) != 4 or any(len(p) != 2 for p in self.corners):
                raise ValueError("corners 4 adet [x, y] çifti olmalı")

    # -- yardımcılar ---------------------------------------------------
    @property
    def ready(self) -> bool:
        """Kalibrasyon yapılmış mı?"""
        return self.corners is not None and len(self.corners) == 4

    def require_board(self) -> None:
        if not self.ready:
            raise RuntimeError(
                "Tahta kalibre edilmemiş. Önce 'python -m chessvision calibrate' çalıştır."
            )

    # -- kalıcılık -----------------------------------------------------
    def save(self, path: Path | str = CONFIG_PATH) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def load(cls, path: Path | str = CONFIG_PATH) -> "Config":
        path = Path(path)
        if not path.exists():
            return cls()
        raw = json.loads(path.read_text(encoding="utf-8"))
        allowed = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in raw.items() if k in allowed})
