# chess-vision ♟️

Ekrandaki **online satranç tahtasını** gören, taşları tanıyan ve oynanan
hamleleri kendiliğinden çıkaran bir bilgisayarlı görü projesi.

Ekran görüntüsü → tahta geometrisi → 64 kare → taş tanıma → **SAN/UCI hamle listesi**.

```
$ python -m chessvision watch
1. e4
1... e5
2. Nf3
```

> ⚠️ **Dürüst oyun:** Bu araç canlı/dereceli maçlarda rakip analizi veya motor
> desteği için değil; **eğitim, analiz, erişilebilirlik ve bilgisayarlı görü
> araştırması** için tasarlanmıştır. Chess.com ve Lichess kullanım şartları
> oyun sırasında dış yardımı yasaklar. Ayrıntı: [docs/DURUST_OYUN.md](docs/DURUST_OYUN.md)

---

## Ne yapar / ne yapmaz

| Yapar | Yapmaz |
|---|---|
| Tahtayı ekranda bulur, perspektifini düzeltir | Satranç motoru çalıştırıp en iyi hamleyi önermez |
| 64 kareyi tek tek tanır (12 taş + boş) | Oyun oynamaz, hesap açmaz, siteye bağlanmaz |
| Oynanan hamleyi SAN/UCI olarak yazar | Dereceli maçlarda kullanım için tasarlanmamıştır |
| Rok, geçerken alma, terfi gibi özel hamleleri tanır | Eğitim verisi toplamadan "her temada" %100 çalışmaz |

Projenin kalbi **hamle çıkarımı**dır: tahtanın yeni görüntüsü, mevcut konumun
*geçerli* hamleleriyle tek tek karşılaştırılır. Bu sayede özel hamleler için
ayrı kod yazmaya gerek kalmaz ve yanlış tanımalar sessizce yutulmaz.

---

## Kurulum (Windows)

```powershell
cd "$env:USERPROFILE\Documents\GitHub\chess-vision"

# sanal ortam (önerilir)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -e ".[dev]"
```

Python 3.10+ gerekir. Bağımlılıklar: `opencv-python`, `numpy`, `mss`
(ekran görüntüsü), `python-chess` (kurallar/SAN), `pytest` (test).

Ortamı doğrula:

```powershell
python -m chessvision doctor
```

### Tek tıkla çalıştır

`baslat.bat` dosyasına çift tıkla. Menüden seçim yap:

```
1) Ortam kontrolu        (doctor)
2) Tahtayi kalibre et    (calibrate)
3) Tas sablonlari topla  (collect)
4) Tek kare dene         (snapshot)
5) Canli izle            (watch)
6) Testleri calistir     (pytest)
0) Cikis
```

Betik Python'u kendisi bulur (`C:\...\anaconda3\python.exe`, yoksa PATH'teki
`python`), klasörü kendisi seçer.

---

## Hızlı başlangıç (4 adım)

### 1. Tahtayı kalibre et

Satranç tahtası ekranda görünürken:

```powershell
python -m chessvision calibrate
```

Açılan pencerede tahtanın **4 köşesine** tıkla (sıra önemli değil),
`S` ile kaydet. `data/config.json` oluşur, `data/debug/board_preview.png`
dosyasında hizalamayı kontrol edebilirsin.
Tahta siyah taşlarla oynanıyorsa: `--orientation black`.

### 2. Taş şablonlarını topla

```powershell
python -m chessvision collect
```

Kareye tıkla → terminale etiketi yaz (`P N B R Q K` beyaz, `p n b r q k` siyah,
`.` boş). Etiketler:

| Girdi | Klasör | Anlam |
|---|---|---|
| `P` | `wP` | beyaz piyon |
| `N` | `wN` | beyaz at |
| `p` | `bP` | siyah piyon |
| `.` | `bos` | boş kare |

Her taştan **2–4 örnek** topla (farklı karelerde: açık/koyu zemin).
`Q` ile bitir. Şablonlar `data/templates/` altına kaydedilir (git'e girmez).

### 3. Tek kare ile dene

```powershell
python -m chessvision snapshot --out data/debug/tahta.png
```

Terminalde 8x8 ızgara + tahmini FEN görünür. Tanınmayan kareler `?` olur;
`data/config.json` içindeki `unknown_distance` değerini artırarak/düşürerek
hassasiyeti ayarla.

### 4. Canlı izle

```powershell
python -m chessvision watch --log data/debug/hamleler.txt
```

Her yeni hamle terminale yazılır. Pencereyi seçip `Q`/`ESC` ile çık.
Rakip hamlesini de yakalamak için `max_plies=2` (varsayılan) kullanılır.

---

## Mimari

```
ekran (mss)
   │  BGR kare
   ▼
geometry.warp_board()     4 köşe → 640x640 kuş bakışı
   │
   ▼
geometry.split_cells()    8x8 = 64 hücre
   │
   ▼
recognize.TemplateBank    her hücre → 'P' / 'n' / '.' / '?'
   │  8x8 etiket ızgarası
   ▼
tracker.MoveInferrer      yasal hamle araması → SAN/UCI
```

| Dosya | Görev |
|---|---|
| `src/chessvision/capture.py` | Ekran görüntüsü (`mss`) |
| `src/chessvision/geometry.py` | Köşe sıralama, perspektif, kare bölme, kare adları |
| `src/chessvision/recognize.py` | Kare normalizasyonu + şablon eşleştirme |
| `src/chessvision/tracker.py` | Hamle çıkarımı (`python-chess`) |
| `src/chessvision/cli.py` | `calibrate / collect / snapshot / watch / doctor` |
| `src/chessvision/config.py` | `data/config.json` ayarları |

### Hamle çıkarımı nasıl çalışır?

1. Mevcut konumdan **tüm yasal hamleler** üretilir (1 yarım hamle).
2. Her hamle simüle edilir, sonuç tahtası gözlemle karşılaştırılır.
3. Uyuşmazlık sayısı `0` olan tek aday varsa hamle kabul edilir.
4. Bulunamazsa 2 yarım hamleye (rakip cevabı) çıkılır.
5. Hiçbiri eşik altında değilse sonuç **"güvenilmez"** işaretlenir — yanlış
   hamle uydurulmaz.

`?` (tanınmayan) kareler karşılaştırmada yok sayılır, böylece tek bir kötü kare
tüm hamleyi bozmaz. Ayrıntılı formüller: [docs/MIMARI.md](docs/MIMARI.md)

---

## Ayarlar — `data/config.json`

| Alan | Varsayılan | Açıklama |
|---|---|---|
| `corners` | — | Tahtanın 4 köşesi (kalibrasyon) |
| `orientation` | `white` | `black` ise tahta siyah gözünden |
| `max_mismatches` | `0` | Kabul için izin verilen farklı kare sayısı |
| `max_plies` | `2` | Kaç yarım hamleye kadar aranacak |
| `poll_ms` | `350` | İzleme döngüsü beklemesi |
| `unknown_distance` | `0.42` | Şablon mesafesi eşiği (küçük = seçici) |
| `empty_coverage` | `0.10` | Karenin boş sayılma oranı |

---

## Testler

```powershell
python -m pytest
```

42 test vardır ve **ekran/kamera gerektirmez**: geometri, taş tanıma,
rok/geçerken alma/terfi dahil hamle çıkarımı ve sentetik bir tahta görüntüsü
üzerinden uçtan uca akış test edilir.

---

## Bilinen sınırlar

- **Tema bağımlılığı:** Tanıma, `collect` ile toplanan şablonlara dayanır.
  Farklı taş seti/tema kullanacaksan şablonları yeniden topla.
- **Animasyonlu hamleler:** Taş kayma animasyonu sırasında alınan kare
  "yarım" görünebilir; `watch` bu yüzden hamleyi kararlı hale gelene kadar
  bekler (`--stable`).
- **Terfi penceresi:** Terfi seçim diyaloğu tahtanın üstünü kapatıyorsa
  kalibrasyonu tahtanın görünen kısmına göre yap ya da `max_plies` ile
  bir sonraki kareyi bekle.
- **Açık kare üzerinde beyaz taş:** Düşük kontrastlı temalarda
  `empty_coverage` değerini düşürmen gerekebilir.

## Yol haritası

- [ ] Tahtayı otomatik bulma (köşe tıklamadan, kontur/çizgi tespiti)
- [ ] CNN tabanlı tanıma (PyTorch/CUDA) + ONNX dışa aktarma
- [ ] Otomatik şablon toplama (ekran kaydından yarı denetimli öğrenme)
- [ ] PGN olarak oyun kaydı ve tekrar oynatma
- [ ] Çoklu monitör / DPI ölçekleme desteği
- [ ] Tahta olaylarını WebSocket ile yayınlama

## Katkı

Küçük ve odaklı PR'lar makbuldür. Yeni özellik eklerken `python -m pytest`
yeşil kalmalı, yeni davranış için test yazılmalı.

## Lisans

MIT — bkz. [LICENSE](LICENSE)
