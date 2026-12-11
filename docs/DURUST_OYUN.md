# Dürüst oyun ilkesi

Bu proje bir **bilgisayarlı görü** çalışmasıdır: ekrandaki tahtayı okuyup
hamleleri metne döker. Bir satranç motoru içermez, en iyi hamleyi önermez,
siteye bağlanmaz ve oyun oynamaz.

## Neden bu uyarı var?

Chess.com ve Lichess başta olmak üzere online platformların kullanım şartları
**oyun sırasında dış yardım almayı** (motor, ikinci hesap, tahta analizi vb.)
yasaklar. Böyle bir yardım:

- hesabın kapatılmasına,
- turnuva ve ödüllerin iptaline,
- diğer oyunculara karşı haksız rekabete

yol açar. Ekranı okuyup hamleyi çıkaran bir araç, tek başına "analiz" gibi
görünse de, canlı maç sırasında çalıştırıldığında pratikte yardım aracıdır.

## Bu araç ne için kullanılabilir?

- **Kendi oyunlarını sonradan analiz etmek** (kayıttan tekrar oynatma).
- **Erişilebilirlik:** ekran okuyucu/klavye ile oynayanlar için tahtayı metne
  çevirmek.
- **Yayın/koçluk:** canlı yayında tahtayı otomatik takip eden bir katman.
- **Araştırma/eğitim:** taş tanıma, perspektif düzeltme, hamle çıkarımı.

## Geliştiricilere not

Bu depoya motor değerlendirmesi, en iyi hamle önerisi veya "rakibin hatasını
bul" gibi özellikler eklenmemelidir. Katkı kabulünde bu ilke gözetilir.

## Sorumluluk

Aracın kullanımından doğacak hesap yaptırımları kullanıcıya aittir. Proje
MIT lisansı ile "olduğu gibi" sunulur.
