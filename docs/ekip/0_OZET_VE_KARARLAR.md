# Ekip çalışması: özet ve karar listesi (25 Aralık 2026, 00:45)

Altı rapor bu klasörde: kod (1), ölçek (2), ödül (3), koşu planı (4), akademik + hakem (5), doğrulama (6).
Ekip mevcut hiçbir dosyayı değiştirmedi. Bu özet, hakem ve doğrulayıcı süzgecinden geçen sonuçları toplar.

## 1. Düzeltme: D62 (germe cezası) hiç çalışmadı

- `sifir_s_tam_gerg` kolunda `config.json` D62'yi açık gösteriyor, ama eğitici devam ederken ajan ayarını
  kayıt dosyasından kuruyor. Kayıtta `v3_stretch_frac = 0.0`, `stretch_event = False`.
  (Üç ayrı kontrol: kod uzmanı, doğrulayıcı, ana oturum.)
- Sonuç: `gerg` = `sifir_s_tam`'ın (lr 3e-4) 3 işçili tekrarı. "D62 işe yaradı / kopmayı erkene çekti"
  türü bütün yorumlar **geçersiz**. D62 henüz hiç denenmedi.
- Yan bilgi: aynı ayarın iki koşusu 28.000. bölümde 7 puan ayrıştı. Tek koşuyla 3–7 puanlık fark hüküm değildir.
- `lr3` kolu doğru çalışıyor (öğrenme hızı her turda `config.json`'dan hesaplanıyor; optimizer'da doğrulandı).
- Diskteki kod ile koşan `lr3` sürecinin davranışı aynı: 64.000 kaydının 14 doğrulama bölümü diskteki kodla
  yeniden oynatıldı, 14'ü de adım ve karar sayısına kadar birebir tuttu. Sabahki test geçerli.

## 2. Ekibin ana bulguları (süzülmüş)

| Bulgu | Güven |
|---|---|
| Hataların %53–64'ü "ground var + 5 drone" hücrelerinde; hedef sayısı ayrı bir neden değil (başarı ≈ ziyaret başına kopmama oranı ^ ziyaret sayısı) | ölçüldü |
| Ağ kopmayı önceden görmüyor: kopmaya 10 adım kala kopma tahmini −0,85, gerçekleşen −7,2 | ölçüldü, ama seçilmiş örnek; kalibrasyon eğrisi gerek |
| Olası neden: Huber kaybı büyük ve seyrek cezayı sıkıştırıyor | tahmin; tek açıklama değil |
| Hafıza: zor koşulun geçişlerinin yalnız %1,4'ü hafızaya giriyor; odak örneklemesi öğrenme payını değiştirmiyor (her koşul sabit %3,85) | mekanizma ölçüldü, başarıya etkisi ölçülmedi |
| Zor dört koşul eğitimde 0,65–0,85 menzilde on binlerce bölümdür takılı; "0,91" 26 koşulun ortalaması | ölçüldü |
| Sahipsiz bağ: risk etkeni (bağ başına 2–3 kat), "kök neden" değil | hakem düzeltmesi |
| Bu koşul karışımı + hafıza + müfredat ayarıyla daha uzun eğitim zor hücreleri açmıyor (5 drone: 8.000'de %54, 60.000'de %51) | ölçüldü |
| Eski `pilot_v6f` (daha sade, 6 koşul) aynı zor hücrede tam menzilde %70–75 almıştı; bugünkü kollar %17 | ölçüldü; "yapı yetersiz" değil "eğitim düzeni" işareti |
| Ödül sıralaması ve indirim kodu doğru; ödül büyüklüğü darboğaz değil | koddan + hesap |
| Değişim maliyeti kişiye yazılıyor (tek istisna) | koddan |
| Test tablosundaki "Ödül ort." eski v2 ödülü; kullanılmamalı | ölçüldü |
| `widen_learner` ortaya giren sütunda ağırlıkları yanlış taşıyor (bugünkü kollar etkilenmedi) | ölçüldü |
| Eğitim döngüsünde işçiler sürenin %23'ünde çalışıyor; üst üste bindirme ~1,8 kat hız olabilir | tahmin |

## 3. Hakemin koyduğu sınırlar (kısa)

- `lr3` ve `gerg` makale sonucu ya da herhangi bir bileşenin kanıtı değildir.
- Sabahki tablo (test tohumu 71004) geliştirme tablosudur. Nihai test için yeni mühürlü tohum gerekir.
- Eğitim ortasında yapı/ödül/ayar değiştirilmez; `config.json` elle düzenlenip daldan devam edilmez.
- Her kol tek değişiklik, sıfırdan. Tek tohum ve tek doğrulama noktasıyla hüküm yok.
- Hedef yerleşimi, eşik listesi, ana ölçüt sonuç görüldükten sonra değişmez.
- Yapı en geç 6 Ocak'ta dondurulur; sonra dokunulmaz.
- Kullanıcının 0,97 fikri: "ödül alamazsa" kısmı depozito biçiminde şartlı kabul; "hedeften vazgeçerse ceza" ret
  (kopmamanın tek yolu bazen bırakmaktır; ceza freni cezalandırır).

## 4. Önerilen sıra

1. **Bugün (eğitim gerektirmez):** ayar koruması (kayıt ≠ config ise eğitim dursun), koşu defteri, test tablosu
   düzeltmesi, ödül defteri, kalibrasyon eğrisi ölçümü.
2. **25 Aralık – 3 Ocak:** tek değişiklikli, sıfırdan kısa kollar. Öncelik: (a) kopma kaybı (Huber),
   (b) hafıza kuralı, (c) müfredat kilidi, (d) D62'nin ilk gerçek denemesi ("yeni rekor + depozito" biçimi).
3. **3–6 Ocak:** yapıyı dondur, ön kayıt yaz.
4. **6–30 Ocak:** 3 taze tohum, ablasyon (yarı bütçe, 2 tohum), karşılaştırma satırları, nihai test.

## 5. Kullanıcı kararı bekleyenler

S1. 71004 geliştirme testi sayılsın, nihai test 71005 / nihai seçim 71006 mühürlensin mi?
S2. Değişim maliyeti ortak mı yazılsın, açık istisna mı kalsın?
S3. "%80" hangi birimde iddia edilecek (18 hücre önerildi)? 6 Ocak'ta altında kalan hücre olursa ne yapılacak?
S4. Karşılaştırma satırları (rastgele politika, eğitimsiz ağ, eklentisiz sade taban; hepsi bizim kodumuz) onaylanıyor mu?
S5. "Bağı tut" eylem adayı kısıt içinde mi?
S6. Elle yazılmış zincirin fizibilite sonucu makale metninde yer alsın mı?
S7. Kod sadeleştirme ve ayar koruması için onay; git commit + etiket atılsın mı?
S8. `docs/3_YAPI_NASIL_ISLIYOR.md` ve `tools/sorun_izle.py` diskten silinmiş; yeniden üretilsin mi?
