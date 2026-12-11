# Şablon klasörü

`python -m chessvision collect` komutu topladığı taş görüntülerini buraya yazar.

```
data/templates/
├── wP/   # beyaz piyon
├── wN/   # beyaz at
├── wB/   # beyaz fil
├── wR/   # beyaz kale
├── wQ/   # beyaz vezir
├── wK/   # beyaz şah
├── bP/   # siyah piyon
├── bN/   # siyah at
├── bB/   # siyah fil
├── bR/   # siyah kale
├── bQ/   # siyah vezir
└── bK/   # siyah şah
```

- Klasör adlarında `w`/`b` öneki kullanılır; Windows dosya sistemi
  büyük/küçük harfe duyarsız olduğu için `P` ve `p` ayrı klasör olamaz.
- Her taştan 2–4 örnek yeterlidir; farklı zemin renklerinden (açık/koyu kare)
  örnek almak doğruluğu belirgin biçimde artırır.
- Bu klasördeki `.png` dosyaları `.gitignore` ile hariç tutulur: şablonlar
  ekran/tema bağımlıdır, depoya konmaz.
