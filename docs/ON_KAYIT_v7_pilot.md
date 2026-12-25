# Ön kayıt: v7 pilot (25 Aralık 2026, koşu başlamadan önce yazıldı)

Bu belge, sonuç görülmeden önce neyin ölçüleceğini ve nasıl karar verileceğini sabitler. Koşu başladıktan
sonra değiştirilmez; ekleme gerekirse tarihli not olarak alta yazılır.

## Soru

"Eğitim düzeni paketi", bugünkü düzene göre doğrulama başarısını artırıyor mu; özellikle ground'lu ve
5 drone'lu hücrelerde?

## Kollar (ikisi de sıfırdan, aynı tohum, aynı bütçe, aynı işçi sayısı)

| | `v7_ref_s1` (referans) | `v7_egt_s1` (eğitim düzeni paketi) |
|---|---|---|
| Ajan yapısı, gözlem, eylemler, ödül kalemleri | `s_tam` ile aynı | aynı |
| Öğrenme hızı | sabit 1e-4 | sabit 1e-4 |
| D63 değişim bedeli | yalnız değiştiren drone'a (eski) | yalnız değiştiren drone'a (aynı) |
| D64 kopma bileşeni kaybı | Huber eşiği 1 (eski) | Huber eşiği 10 |
| D65 hafıza kuralı | grup başına eşit kota, rezervuar (eski) | kota: yarı eşit taban + yarı üretim payı; grubun yarısı en son gelenler |
| D57 tam menzil payı | 0 | eğitim bölümlerinin %30'u tam mesafede |

Ortak ayarlar: koşul kümesi `temsil` (24 ana + 2 kontrol), tohum 1, 4 işçi, 62.400 bölüm ya da 12 saat
(hangisi önce), keşif 0,30 → 0,05 (ilk ~9.000 bölüm), uyarlamalı menzil müfredatı (0,35'ten), odak 0,5,
hafıza 300.000, 4.000 bölümde bir doğrulama (26 koşul × 10 harita, keşifsiz, tam mesafe).

Bilinçli sapma: paket üç değişikliği birlikte içerir ("tek kolda tek değişiklik" kuralından sapma). Gerekçe:
takvim. Paket kazanırsa parçalar tek tek çıkarılarak ölçülür (ablasyon); kazanmazsa hangi parçanın zarar
verdiği bu koşudan söylenemez.

## Haritalar

| Kullanım | Bölüm, ana tohum | Durum |
|---|---|---|
| Eğitim | `train`, 72001 | yeni |
| İzleme doğrulaması | `val`, 72002 | yeni; eğriler ve bu pilotun kararı buradan |
| Nihai model seçimi | `val`, 72003 | MÜHÜRLÜ; yapı dondurulana kadar dokunulmaz |
| Nihai test | `bench`, 72004 | MÜHÜRLÜ; bir kez, dondurulmuş yapı ve seçilmiş modelle |
| Geliştirme | 71002, 71003, 71004 | eski; serbestçe bakılabilir, makale sonucu olamaz |

## Ölçüt ve karar kuralı

- **Ana ölçüt:** eşik 50/100/200 koşullarında başarı yüzdesi, her kolun **son üç doğrulaması birleşik**
  (kol başına 720 bölüm), iki kolda aynı bölüm sayılarındaki doğrulamalar.
- **Karşılaştırma:** aynı (koşul, harita) çiftleri üzerinden eşli fark; harita kümeli bootstrap ile %95 aralık.
- **İkincil:** ground var + 5 drone hücreleri (eşik 50, 100, 200 ayrı), kopma ve süre aşımı oranı,
  bölüm başına karar değişimi, hafızada ground var + 5 drone gruplarının payı.
- **Zarar denetimi:** ground'suz koşullar ve 2–3 drone'lu koşullar 5 puandan fazla gerilememeli; süre aşımı
  5 puandan fazla artmamalı.
- **Hüküm:** aynı ayarın iki koşusu geçmişte 3–7 puan ayrıştı. Bu yüzden:
  - fark +7 puan ve üstü, aralık sıfırı içermiyor, zarar denetimi temiz → "paket umut verici"; uzun koşuya
    aday.
  - fark −7 ile +7 arası → "ayırt edilemedi"; tek tohumla hüküm verilmez.
  - fark −7 ve altı → "paket zararlı"; parçalar ayrılmadan uzun koşuya girmez.
- Tek doğrulama noktasına ya da tepe kaydına bakılarak hüküm verilmez.
- Bu pilot hangi sonucu verirse versin makale sonucu DEĞİLDİR; uzun koşu taze tohumlarla sıfırdan başlar.

## Düzen güvenceleri

- Ayar koruması: kayıttaki ajan ayarı `config.json` ile aynı değilse eğitim başlamaz.
- Kod koruması: koşu başladıktan sonra eğitimi etkileyen kod değişirse devam ettirilmez.
- Koşu defteri: `runs/defter.csv` (her başlatma ve devam; kod, ajan ve düzen özetleri, git commit).
- Eski koşular: `runs/arsiv_2026-12-24/` (kod kopyasıyla).

## Tarihli not: 25 Aralık 01:00 (yeniden başlatma)

İlk başlatma (00:50) 5 dakika sonra, başlangıç doğrulaması (eğitimsiz ağ, iki kolda birebir aynı) dışında hiçbir
sonuç görülmeden durduruldu ve `runs/arsiv_2026-12-24/iptal_v7_ilk_0050/` altına taşındı. Neden: kullanıcı,
değişim bedelinin kişiye yazılması iyi sonuç veriyorsa öyle kalabileceğini söyledi; ekibe yazmanın (D63) daha iyi
olduğuna dair ölçüm yok. D63 paketten çıkarıldı; iki kol arasındaki fark artık yalnız eğitim düzeni
(D64 kopma kaybı, D65 hafıza kuralı, D57 tam menzil payı), ödül iki kolda aynı. D63 ayrı, tek değişiklikli bir
kolda ölçülecek. Ölçüt ve karar kuralı değişmedi.
