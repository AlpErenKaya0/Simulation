# Yapı kontrolü, 24 Aralık 2026

Yalnızca inceleme yapıldı. Kod, eğitim ve mevcut belgeler değiştirilmedi. Test haritaları (71004) ve seçim haritaları (71003) kullanılmadı. Ayrıca belirtilmeyen ölçümler `sifir_s_tam_lr3`, `val_0056000.pt`, ε = 0 ile yapıldı.

Koşul yazımı: `eşik|drone|hedef`. "Zor dört koşul": ground'lu, 5 drone'lu, eşiği 50 veya 100 olan dört koşul.

## Sonuç

1. **Bu eğitim bu haliyle sürerse zor dört koşulun düzelmesi beklenmiyor.** Müfredat bu koşullarda on binlerce bölümdür takılı.
2. **Görev genel olarak yapılabilir.** Eldeki aynı röle hareketleriyle çalışan basit bir betik bu koşulları tam mesafede 24 haritanın 17 ila 24'ünde bitirdi.
3. **En güçlü neden adayı hafıza.** Zor koşullara fazladan bölüm ayrılıyor, ama öğrenme örneklerindeki payları artmıyor. Bu mekanizma ölçüldü. Başarıyı düşürdüğü ise ancak eğitim karşılaştırmasıyla kanıtlanır.
4. **"Menzil 0,91" yanıltıcı.** Zor koşullarda gerçek eğitim menzili 0,65 ila 0,85. Eksik kalan %9 değil, yolun son %15 ila %35'i.

## 1. Gerçek menzil ve takılma

0,91, 26 koşulun ortalaması. Menzili 1,0 olan kolay koşullar ortalamayı yükseltiyor.

| Koşul (ground'lu) | lr3 | gerg | lr3 bu değerde şu bölümden beri |
|---|---|---|---|
| 50, 5 drone, 5 hedef, çoklu ziyaret | 0,65 | 0,65 | 19.788 |
| 50, 5 drone, 10 hedef | 0,70 | 0,70 | 12.792 |
| 100, 5 drone, 3 hedef, çoklu ziyaret | 0,80 | 0,75 | 35.424 |
| 100, 5 drone, 10 hedef | 0,80 | 0,85 | 13.292 |

`gerg` 100|5|10 koşulunda 38.999. bölümde yükseldi, yani takılma mutlak değil. `lr3` ana puanı yaklaşık 28.000. bölümden beri 64 ile 74 arasında, belirgin bir eğilim yok.

**Aradaki fark neden önemli?** Eşiğin 0,85'i aralıkla, en az bir hedefi beş drone'un tamamını zincirde isteyen bölümlerin oranı (60 harita):

| Koşul | 0,65-0,80 menzilde | Tam mesafede |
|---|---|---|
| 50, 5 drone, 10 hedef | %0 | %97 |
| 50, 5 drone, 5 hedef | %0 | %80 |
| 100, 5 drone, 10 hedef | %0 | %93 |
| 100, 5 drone, 3 hedef | %0 | %53 |
| 200, 5 drone | - | %2-5 |

Ağ, doğrulamada istenen beş drone'luk tam zinciri eğitimde neredeyse hiç görmüyor.

## 2. Görev yapılabilir mi?

Evet. Ağsız bir betik (tek lider, diğerleri röle, kodun kendi röle kuralı, tam mesafe) 24 haritada şu kadarını bitirdi. Bu bir yöntem önerisi değil, yalnızca yapılabilirlik ölçümü.

| Koşul | Biten / 24 |
|---|---|
| 50, 3 drone, 5 hedef | 21 |
| 50, 5 drone, 10 hedef | 17 |
| 50, 5 drone, 5 hedef | 21 |
| 100, 3 drone, 10 hedef | 24 |
| 100, 5 drone, 3 hedef | 18 |
| 100, 5 drone, 10 hedef | 24 |
| 200, 3 drone, 3 hedef | 24 |
| 200, 5 drone, 5 hedef | 23 |
| 200, 5 drone, 3 hedef | 24 |

Doğrulamanın 10 haritasında zor dört koşul 6, 9, 6 ve 10 çıktı. 50|5|10 ve 100|5|3 duvarlı olduğu için bu betik %100'e ulaşamıyor. Bu, gerçek üst sınır demek değil.

## 3. Hafıza, odağın etkisini siliyor

`StratifiedReplay` 26 grubun her birine eşit yer (%3,8) ayırıyor ve örnekler eşit olasılıkla seçiliyor. Gerçek sınıfı, kayıtlı karar sayılarıyla yeniden çalıştırdım. Zor dört koşulun payı:

| | lr3 | gerg |
|---|---|---|
| Oynanan bölümler | %28,8 | %27,2 |
| Üretilen deneyim | %37,2 | %33,5 |
| **Öğrenmede kullanılan örnek** | **%15,4** | **%15,4** |

- %15,4 tam olarak 4/26. Odak hiç olmasaydı pay yine aynı olurdu.
- Bu gruplarda yeni deneyimin yalnızca yaklaşık %2'si hafızaya giriyor (`lr3`).
- `lr3` hafızasının ortanca yaşı 19.615 bölüm. Son 5.000 bölümün payı %12,6.
- 5 adımlı getiri, eski politikanın kararlarını düzeltme olmadan kullanıyor. Hafıza eskidikçe bu hata büyüyebilir.

**Destekleyen gözlem:** Altı ground koşullu `pilot_v6f`, 100|5|10'da menzil 1,0'a ulaşmış ve 20.000. bölüm civarında yaklaşık %85 almış. Demek ki bu yapı ground'lu 5 drone'u öğrenebiliyor. Sonra başarı 70.000. bölümde %35'e inerken hafızanın ortanca yaşı 9.800'den 34.000 bölüme çıkmış. Bu birliktelik, kanıt değil. O koşuda öğrenme hızı da sabitti ve eşik 50 yoktu.

## 4. Ağ, kopmayı görecek bilgiye sahip mi?

Büyük ölçüde evet. 5 drone'lu 2.962 kararda her adayı ileri oynatıp 25 adım içinde bağın kopup kopmadığına baktım.

- Durumların %69'unda hem güvenli hem koparan aday var. Yalnızca %9'unda her aday koparıyor.
- Ağın seçtiği aday %22, rastgele aday %33 koparıyor.

Güvenli adayı koparandan ayırma başarısı (0,5 rastgele, 1,0 kusursuz):

| Kaynak | Değer |
|---|---|
| Ağın kopma Q'su, tüm kararlar | 0,70 |
| Tek girdi sütunu: varışta en yakın düğüm, tüm kararlar | 0,76 |
| Ağın kopma Q'su, ayrılmış haritalar | 0,715 |
| Aynı girdilerle eğitilen küçük ağ, ayrılmış haritalar | **0,89** |

Bilgi girdide var, Q öğrenmesi yeterince çıkaramıyor. Sınır: Etikette sonraki kararlar donduruldu, duvar ve yavaş bölge hesaba katılmadı. Q da tam olarak bu niceliği tahmin etmiyor.

## 5. Karar değişimi ve bekleme sırası

150 bölüm (10 koşul, 15 harita): %47 başarı, %48 kopma, %5 süre aşımı.

- Değişimlerin %44'ünü yalnızca "başka drone karar değiştirdi" olayı başlatıyor.
- Değişimlerin %22'si 10 adım içinde eski göreve dönüyor.
- 72 kopmanın 58'inde kopan bağın bir ucundaki drone karar sırası bekliyordu. Bu birliktelik, neden kanıtı değil.
- Kopan bağların 31'i lider ile röle arasında, 33'ü farklı liderlere bağlı drone'lar arasında.

**Ekran kaydındaki dönme:** Aynı türden bir döngüyü ürettim (eşik 200, ground yok, 5 drone, 10 hedef). On adımlık döngü 595 adım aynen sürdü. Yalnızca "başka drone değişti" olayını kapatınca kayboldu, bölüm 1.139 adımdan 518'e indi. Gerçek bir israf, ama aşağıdaki tabloya göre kopmanın ana nedeni değil.

Eğitilmiş modelde, yeniden eğitim olmadan denenen değişiklikler (aynı 150 bölüm):

| Değişiklik | Başarı farkı (puan) | Kopma |
|---|---|---|
| Bugünkü hali | - | %48 |
| Sıra yok, herkes aynı adımda karar verir | +4,7 ± 6,9 | %35 |
| Sıra önce riskli drone'da | +1,3 ± 4,6 | %41 |
| Röle güncelleme bandı 0 | +3,3 ± 6,2 | %47 |
| "Başka drone değişti" olayı kapalı | -2,7 ± 5,9 | %50 |
| Risk olayı kapalı | +0,7 ± 4,9 | %48 |

Hiçbirinin farkı belirsizlik payını aşmıyor. Sırayı değiştirmek kopmayı azaltıyor, ama kazancın çoğu süre aşımına gidiyor. Bunlar eski kurallarla eğitilmiş modelde ölçüldü. Yeniden eğitilen model farklı davranabilir.

Yarı hız, eşik 50 ve 30 bölümle +16,7 ± 15,6 verdi, ama ground'lu bölümlerde yalnızca 2/15 bitti. Tepki süresinin payı olabilir, örnek küçük.

## 6. Kodda bulunan daha küçük sorunlar

1. **Risk olayı dar eşikte neredeyse sürekli.** "4 adım kaldı" ölçütü, eşik 50'de bağ 0,60'a gelince devreye giriyor. Takipçi 0,80'de, güvenli röle 0,85'te duruyor. Ground ve eşik 50'de adımların %41'inde risk etkin.
2. **Röle bandı sabit 10 px.** Eşik 50'nin %20'si, eşik 200'ün %5'i. Betikte bandı kaldırmak eşik 50 koşullarını 21, 21 ve 17'den 24, 24 ve 18'e çıkardı.
3. **Takipçinin "aynı kal" adayı yanlış varış noktası görüyor.** Girdi, liderin tam konumunu gösteriyor. Oysa drone 0,80'de duruyor. Takipçiliği yeni seçerken doğru nokta kullanılıyor.
4. **Röle adaylarında varış yönü ve uzaklığı,** röle noktasını değil izlenen drone'u gösteriyor. Güvenli ve gergin röle bu yüzden birbirine çok benziyor.
5. **Karar sırası,** riskli drone'a değil Q'su en yüksek drone'a öncelik veriyor.

## 7. Belge ile kod

Ödül ölçeği, kopma cezası (-2 ile -9,5), rol tutarlılığı ve olay tanımları uyuşuyor. 90 testin 90'ı geçti. Uyuşmayan veya eksik olanlar:

- 0,91 menzil ve "son %9" yorumu (bölüm 1).
- Risk olayının dar eşikteki sonucu belgede yok (bölüm 6).
- `lr3` ile `gerg` yalnızca gerilme cezasında değil, başlangıç öğrenme hızında da farklı (1e-4 ve 3e-4). Aralarındaki fark gerilme cezasına bağlanamaz.
- `tablo_kosusu` içindeki "ortalama ödül", eğitilen v3 ödülü değil eski v2 ödülü (kod okuması).
- Doğrulamadaki "30 bölüm", aynı 10 haritanın 3 kayıt noktasında tekrarı. 30 bağımsız harita değil.
- `docs/3_YAPI_NASIL_ISLIYOR.md` ve `tools/sorun_izle.py` proje klasöründe yok.

## 8. Öneri

Aynı kayıt noktasından iki kısa kol, tek fark hafıza:

- **A:** Bugünkü hafıza.
- **B:** Öğrenme payı odağı izler, her grupta yakın dönem deneyimi tutulur.

Bakılacaklar: zor dört koşulda menzil artıyor mu, tam mesafe doğrulaması yükseliyor mu. B kazanmazsa hafıza açıklaması zayıflar. Bölüm 6'daki düzeltmeler bu karşılaştırmaya karıştırılmamalı, sonra ayrı ayrı denenmeli. Kural, veto veya ground'a özel ödül gerekmiyor.

## 9. Eğitime etkisi

Ölçümlerim sürerken `lr3` saatte yaklaşık 5.300 bölümden 3.700'e yavaşladı. Ölçümler 22:55 civarında bitti. Eğitim ayarlarına ve kayıtlarına dokunulmadı.
