# Mimari ve algoritma notları

## 1. Tahta geometrisi

Kullanıcı 4 köşeye tıklar. Köşeler tıklama sırasından bağımsız olarak
şu kurala göre sıralanır (`geometry.order_corners`):

```
sol-üst  = argmin(x + y)
sağ-alt  = argmax(x + y)
sağ-üst  = argmax(x - y)
sol-alt  = argmin(x - y)
```

Bu sıralama, tahtanın döndürülmüş/dar açılı olmasına dayanıklıdır ve
eşkenar dörtgen biçimli 4 nokta için de doğru sonuç verir.

Ardından `cv2.getPerspectiveTransform` ile 640×640 (veya `--size`) kare bir
tuvale eşlenir. 8'e bölme `np.linspace(0, size, 9).round()` ile yapılır;
böylece kenarlarda 1 piksel kayması olmaz.

Kare adı eşlemesi:

| Görünüm | `(row, col)` → kare |
|---|---|
| `white` | `file = col`, `rank = 8 - row` |
| `black` | `file = 7 - col`, `rank = row + 1` |

## 2. Taş tanıma

Her kare şu işlemlerden geçer (`recognize.analyze_cell`):

1. `cv2.resize` → 32×32 (INTER_AREA, gürültüyü azaltır).
2. Gri seviyeye çevir, `[0, 1]` aralığına ölçekle.
3. Arka planı tahmin et: 4 köşedeki 4×4 yamanın medyanı.
   (Karelerin köşeleri nadiren taş içerir; zemin rengi böyle bulunur.)
4. `difference = gray - background`
5. `coverage = mean(|difference| > 0.08)` → **boş kare kararı**
6. `feature = (difference - mean)`, L2 normalize → birim vektör

Tanıma: her etiket için şablon vektörleriyle iç çarpım (kosinüs benzerliği)
alınır, en büyüğü seçilir:

```
distance = 1 - max_i <feature, template_i>
```

- `distance > unknown_distance` → `?` (bilinmiyor).
- `coverage < empty_coverage` → `.` (boş).

Neden bu normalizasyon? Tahta zemini temaya göre değişir (yeşil, kahverengi,
mavi). Zemini çıkarmak ve vektörü normalize etmek, aynı taşın farklı
temalardaki görüntüsünü birbirine yaklaştırır. İşaret bilgisi korunur:
beyaz taşlar zeminden **açık** (+), siyah taşlar **koyu** (−) olduğundan
`wP` ile `bP` karışmaz.

## 3. Hamle çıkarımı

`tracker.MoveInferrer`, bir `python-chess` konumu tutar.

**Uyuşmazlık fonksiyonu**

```
mismatch(board, observation) = |{ kare : observation[kare] != '.' ve
                                       observation[kare] != '?' ve
                                       observation[kare] != board[kare] }|
```

`?` olan kareler cezalandırılmaz: tanınmayan tek kare hamleyi düşürmez.

**Arama**

```
for plies in 1..max_plies:                 # yinelemeli derinleştirme
    for each yasal hamle dizisi (DFS):
        score = mismatch(simulate(dizi), observation)
        en düşük score'lu dizileri tut
    if score <= max_mismatches:
        return kabul (kaç aday aynı skorda? -> ambiguous bayrağı)
return en iyi çaba (confident = False)
```

Karmaşıklık: 1 yarım hamlede ~30, 2 yarım hamlede ~900 düğüm. 350 ms'lik
döngüde fazlasıyla yeterli.

**Özel hamleler neden bedava?**

Rok, geçerken alma ve terfi, `board.push()` simülasyonunun doğal sonucudur:

- `O-O` sonrası şah ve kale aynı anda iki kareye gider → 4 kare değişir.
- Geçerken almada piyon çapraz gider, **alınan piyon başka karede kaybolur** →
  tek karelik "kaybolma" ancak bu hamleyle açıklanabilir.
- Terfide `a7a8q` ile `a7a8n` aynı ızgarayı verir → `ambiguous = True`
  raporlanır (tahtada terfi diyaloğu yoksa ikisi ayırt edilemez).

## 4. Hata yönetimi

| Durum | Davranış |
|---|---|
| Gözlem hiçbir hamleye uymuyor | `confident = False`, hamle uygulanmaz |
| Aynı skorda birden çok dizi | İlki uygulanır, `ambiguous = True` |
| Tahta kaymış / kalibrasyon bozuk | `mismatches` yüksek kalır, `watch` "senkron bekleniyor" yazar |
| Tanınmayan kareler | `?`, karşılaştırmada yok sayılır |

## 5. Test stratejisi

- `test_geometry.py` — köşe sıralama, kare adları, bölme sınırları.
- `test_recognize.py` — normalizasyon, etiket↔klasör eşlemesi, şablon bankası,
  boş/bilinmeyen kararları, FEN üretimi.
- `test_tracker.py` — normal hamle, alma, iki yarım hamle, rok, geçerken alma,
  terfi, çöp gözlem, `?` toleransı.
- `test_pipeline.py` — sentetik tahta görüntüsü çizip (OpenCV) tüm hattı
  uçtan uca çalıştırır; başlangıç konumu ve `e4` hamlesi doğrulanır.

Testler ekran/kamera/internet gerektirmez; CI'da çalışabilir.
