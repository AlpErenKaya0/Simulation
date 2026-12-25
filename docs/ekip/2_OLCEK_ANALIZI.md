# 2 — Ölçek analizi: drone ve hedef sayısı artınca başarı neden çöküyor?

**Tarih:** 24 Aralık 2026, gece. **Rol:** ölçek analizcisi. **Kapsam:** yalnızca RL tarafı.
Bu belge yalnızca okur ve ölçer; hiçbir kod, koşu ya da mevcut belge değiştirilmedi.

Her sayının yanında hangi model ve hangi ölçüm olduğu yazılıdır. Güven düzeyi üç etiketle verilir:
**[ölçüldü]** veriden ya da kısa koşudan çıktı, **[koddan]** koddan okundu ya da koddan hesaplandı,
**[tahmin]** çıkarım, doğrulanmadı.

---

## 0. Kısa cevap

1. **Çöküş tek bir yerde toplanıyor.** Ana ölçütteki hataların %53–64'ü "ground var + 5 drone" hücrelerinde,
   %17–18'i "ground yok + 5 drone", %10–15'i "ground var + 3 drone". 2 drone'lu koşullar hataların %6–13'ü.
   [ölçüldü: `lr3` doğrulama 52.000/56.000/60.000 ve `gerg` 44.012/48.014/52.016, kol başına 720 bölüm]
2. **Drone etkisi ortamdan gelmiyor.** 26 koşulluk tasarımda drone sayısı ile ortam iç içe ve ayrılamaz. Ama
   576 koşullu eski tam çapraz koşuda (`ana_v6g_bilgi`, başka ve daha eski bir model) ground'lu koşullarda dört
   ortam aynı: 2 drone %92, 3 drone %26–28, 5 drone %10–11. Duvarın etkisi yalnız ground'suz koşullarda var
   (2 drone'da −16 puan, 5 drone'da −6 puan). [ölçüldü, eski model]
3. **Hedef sayısı ayrı bir sorun değil, birikim.** Ziyaret başına kopmama oranı `r` hedef sayısıyla değişmiyor;
   başarı ≈ `r^V` (V = gereken ziyaret). Asıl bozulan `r`'nin kendisi ve onu bozan drone sayısı, ground ve eşik.
   5 drone + ground'da `r` 0,66–0,89; %80 başarı için 0,976–0,985 gerekiyor. Yani ziyaret başına kopma
   tehlikesi en kötü dört koşulda **5–22 kat** düşmeli. [ölçüldü]
4. **Ağ kopmayı önceden görmüyor.** Kopmaya 10 adım kala verilen kararlarda ağın "kopma" değeri ortalama −0,85;
   gerçekleşen −7,2. Kopmaya 100 adım varken de −0,75. Yani değer, kopma yaklaştıkça değişmiyor.
   [ölçüldü: `lr3` 56.000 modeli, 248 bölüm] Olası mekanizma: kayıp fonksiyonu (Huber, δ = 1) büyük ve seyrek
   cezayı sıkıştırıyor. Analitik olarak tutuyor; nedensellik sınanmadı. [koddan + tahmin]
5. **Hafıza zor koşulların yeni deneyimini atıyor.** Koşul başına hafıza kotası eşit (11.538 geçiş). En zor
   koşul `lr3` kolunda 811 bin geçiş üretti, **%1,4'ü** hafızaya girdi. Zor koşullara daha çok bölüm vermek (odak)
   gradyan payını değiştirmiyor: her koşul sabit %3,85. [koddan + CSV'den hesap]
6. **Çırpınma 5 drone'da kendi kendini besliyor ama kök neden değil.** 5 drone'da kararların %81'i başka bir
   drone'un değişiminden hemen sonra soruluyor ve bunların %66'sı yine değişim. Dallanma katsayısı 2,4
   (2 drone'da 0,38). Ama eşik 500 kontrolünde bölüm başına 256 değişim var ve kopma yok: çırpınma dar payda
   öldürüyor, tek başına değil. [ölçüldü]
7. **Fizibilite tavanı çöküşü açıklamıyor.** En kötü hücrede elle ideal zincir 17/20 (%85), model %3–7.
   Ayrıca bu hücreler eğitimde hiç tam menzil görmedi (0,65–0,70'te 40–50 bin bölümdür kilitli) ve o kısa
   menzilde bile eğitim başarısı %17–45. [ölçüldü]
8. **Daha uzun eğitim, bu yapıda, zor hücreleri açmaz.** 5 drone başarısı 8.000. bölümde %54, 60.000. bölümde
   %51. "ground var + 5 drone + eşik 50" 60 bin bölümde hep %0–15. [ölçüldü]

### Kök nedenlerin öncelik sırası

| # | Kök neden | Dokunduğu hata payı | Kanıt gücü | Kısıtlara uygun çözüm |
|---|---|---|---|---|
| 1 | Kopma değeri sıkışmış; ağ riski göremiyor | Tüm kopmalar (hataların ~%90'ı) | Değer ölçüldü; mekanizma analitik; nedensellik sınanmadı | Kayıpta kopma bileşeni için δ büyütme ya da ödül ölçeği |
| 2 | Yapı: tam boy zincir bütün drone'ları ister, hareket kuralı yalnız takipçi–lider bağını korur | 5 drone'lu kopmaların %74–84'ü | Ölçüldü (üç ayrı ölçüm) | Yeni eylem seçeneği + "sahipsiz bağ" gözlemi |
| 3 | Ölçek-kör sabitler: pay oranla veriliyor, adımla değil | Eşik 50 (hataların %44–54'ü) | Adım başı tehlike eşik 50'de 5–7 kat | Sabitleri "kopmaya kalan adım" birimine çevirme |
| 4 | Hafıza: rezervuar + eşit kota | Zor 10 koşul | Koddan + hesap; canlı hafıza ölçülmedi | Kota ve tazelik kuralı, kapasite |
| 5 | Müfredat kilidi: zor hücreler tam menzili hiç görmüyor | ground var + 3/5 drone + eşik 50/100 | Ölçüldü (log) | Karışık menzil örneklemesi |
| 6 | Zincirleme karar (çırpınma) | 5 drone | İlişki ölçüldü; yön ayrılamıyor | Olay tetikleyicisini daraltma, ortak değişim bedeli |
| 7 | Gürültü: ortak ödül, küçük aday farkı | 3 ve 5 drone | Ölçüldü | Daha büyük batch, gözlemde ekip tehlikesi |
| – | Fizibilite tavanı | En kötü hücrede en çok ~15 puan | 20 haritalık ölçüm, belirsiz | Çözülmez; ölçülüp raporlanır |
| – | Başlangıç dizilimi / ilk adımlar | Bölümlerin %0–10'u | Ölçüldü, büyük ölçüde çürütüldü | Gerek yok |

Bu nedenler toplanmıyor, çarpılıyor: aynı kopma birden fazla nedene dokunuyor. "Pay" sütunu, nedenin
dokunduğu hata kütlesidir; nedeni kaldırınca kazanılacak puan değildir.

---

## 1. Veri ve yöntem

| Kaynak | Ne | Not |
|---|---|---|
| `runs/sifir_s_tam_lr3/val.csv`, `runs/sifir_s_tam_gerg/val.csv` | Doğrulama: 26 koşul × 10 harita, keşifsiz, tam menzil | Hücre başına 10–20 bölüm: tek ölçüm ±11–15 puan oynar |
| aynı klasörlerde `bolumler.csv` | Eğitim bölümleri, 20.108. bölümden sonrası | Keşif %5, müfredat menzili koşula göre 0,65–1,0 |
| `runs/ana_v6g_bilgi/val.csv` | 576 koşul tam çapraz, 120.024–165.033 arası 4 ölçüm, 4.608 bölüm | **Eski model** (`v6g_bilgi`), 2 harita; ortam kopyaları aynı haritayı paylaşır |
| Kısa ölçümlü koşu (bu rapor) | `lr3`'ün `val_0056000.pt` modeli, 24 ana koşul + kontrol, 248 bölüm | Doğrulama haritaları (tohum 71002), keşifsiz, tek süreç, 6 parça × 15–50 sn |
| `scratchpad/yapisal*.json`, `gui_ornek.json`, `uyari.json`, `mesafe_*.txt` | Önceki ölçümler | Model ve harita her satırda belirtildi |
| `simulation_core/worlds.py` | Başlangıç dizilimi ve hedef uzaklıkları, 60 doğrulama dünyası | Simülasyon yok, yalnız dünya üretimi |

- Test tohumu 71004 hiçbir ölçümde kullanılmadı.
- Kısa koşu, `val.csv`'nin 56.000 ölçümünü yeniden üretiyor (2 drone 57/60, 3 drone 53/60); fark yok.
- `docs/3_YAPI_NASIL_ISLIYOR.md` şu an diskte yok (docs/2'de 21:35'te yazıldığı kayıtlı). Yapı koddan okundu.
- `sonuclar/hata_dokumu_24aralik.md` `lr3` için 48.000/52.000/56.000 ölçümlerini kullanıyor; bu rapor
  60.000 geldiği için 52.000/56.000/60.000'i kullanıyor. Sayılar birkaç puan farklı olabilir.
- Betikler ve ham çıktılar: bölüm 9.

---

## 2. Çöküşün haritası

**Hata kütlesi** [ölçüldü: ana ölçüt, kol başına son 3 doğrulama, 720 bölüm]

| Hücre | `lr3` (200 hata) | `gerg` (246 hata) |
|---|---|---|
| ground var + 5 drone | %64 | %53 |
| ground yok + 5 drone | %18 | %17 |
| ground var + 3 drone | %10 | %15 |
| 2 drone (hepsi) | %6 | %13 |
| ground yok + 3 drone | %0 | %1 |
| Eşik 50 / 100 / 200 | %54 / %35 / %12 | %44 / %37 / %19 |

**Drone sayısı ile ortam ayrımı.** 26 koşulda 2 drone hep duvarlı+rüzgârlı, 3 drone hep duvarsız+rüzgârsız,
5 drone öbür iki ortamda. Bu tasarımda etki **ayrılamaz**. Eski tam çapraz koşu şunu gösteriyor
[ölçüldü: `ana_v6g_bilgi`, eşik 50/100/200, hücre başına 144 bölüm]:

| Ortam | ground var: 2 / 3 / 5 drone | ground yok: 2 / 3 / 5 drone |
|---|---|---|
| duvarsız, rüzgârsız | %92 / %28 / %11 | %87 / %67 / %55 |
| duvarsız, rüzgârlı | %92 / %28 / %11 | %85 / %66 / %54 |
| duvarlı, rüzgârsız | %92 / %26 / %10 | %69 / %55 / %48 |
| duvarlı, rüzgârlı | %92 / %27 / %10 | %69 / %58 / %48 |

Okuma: drone etkisi her ortamda aynı yönde ve aynı büyüklükte. Rüzgâr etkisi 0–2 puan. Duvar yalnız
ground'suz koşulda etkili. Bugünkü tasarımda 2 drone en zor ortamda koşuyor ve yine en iyi; yani iç içelik
drone etkisini büyütmüyor, olsa olsa küçültüyor. Sınır: eski model, 2 harita, ortam kopyaları bağımsız değil.

---

## 3. Hipotezler

### 3a. Kombinatorik ve öğrenme sinyali — KISMEN KANITLANDI

**Aday sayısı.** Drone başına en çok `3 + m + 3(n−1)` aday (sürdür, serbest, çapa, m hedef, her öbür drone
için slave / relay / gergin relay). [koddan: `reinforcementagent.py` 958–996]

| | 2 drone | 3 drone | 5 drone |
|---|---|---|---|
| Karar başına ortalama aday [ölçüldü, `lr3` 56.000] | 6,7 | 8,7 | 14,8 |
| En çok | 15 | 18 | 24 |
| Ortak eylem uzayı, üst sınır [koddan] | 81 (m=3) | 2.744 (m=5) | 9,8 milyon (m=10) |
| "Tek lider, ötekiler onun relay'i" diziliminin payı [koddan, örnek sayım] | %15 | %2 | %0,008 |

Son satır bir başarı koşulu değil, örnektir: bütün bağların hareket kuralıyla korunduğu dizilim, drone sayısı
arttıkça ortak uzayın çok küçük bir köşesine sıkışıyor.

**Hafıza ve gradyan payı.** Hafıza koşul grubu başına eşit kota tutuyor ve kota dolunca rezervuar örneklemesi
yapıyor: grubun 20.108'den beri ürettiği **bütün** geçişlerden eşit olasılıklı bir örnek kalıyor.
[koddan: `StratifiedReplay`, 1382–1430] Üretilen geçiş = karar anı sayısı (kontrol: güncelleme × 8 / karar
anı = 0,994). [ölçüldü]

| `lr3`, bölüm 20.108–62.355 | 2 drone (7 koşul) | 3 drone (6 koşul) | 5 drone (13 koşul) |
|---|---|---|---|
| Bölüm payı | %18,4 | %18,9 | %62,7 |
| Üretilen geçiş payı | %5,8 | %11,3 | %82,9 |
| Hafıza ve gradyan payı (sabit) | %26,9 | %23,1 | %50,0 |
| Bölüm başına geçiş | 52 | 99 | 219 |
| Üretilen geçiş başına çekilen örnek | 37,1 | 16,2 | 4,8 |

| Koşul (`lr3`) | Bölüm payı | Üretilen geçiş | Hafızaya giren | Geçiş başına örnek | Kota kaç bölümlük |
|---|---|---|---|---|---|
| duvarsız_rüzgârlı, çoklu, var, 50, 5 drone, 5 hedef | %7,2 | 811.493 | %1,4 | 2,6 | ~43 |
| duvarlı_rüzgârsız, tek, var, 50, 5 drone, 10 hedef | %8,4 | 565.248 | %2,0 | 3,8 | ~72 |
| duvarsız_rüzgârlı, tek, var, 100, 5 drone, 10 hedef | %7,3 | 647.540 | %1,8 | 3,3 | ~55 |
| duvarlı_rüzgârlı, tek, var, 50, 2 drone, 3 hedef | %2,5 | 24.368 | %47,3 | 87,8 | ~500 |
| duvarsız_rüzgârsız, tek, yok, 500, 2 drone, 5 hedef | %2,2 | 17.232 | %67,0 | 124,2 | ~640 |

`gerg` kolunda tablo aynı (5 drone: bölüm %61,1, geçiş %81,5, geçiş başına 4,9 örnek).

Üç sonuç:
- **Odak (D48) gradyanı değiştirmiyor.** Zor koşul bölümlerin %7–8'ini alıyor (eşit dağıtımda %3,85) ama
  hafızadaki ve gradyandaki payı %3,85'te sabit. Odak yalnızca toplam güncelleme sayısını artırıyor.
- **Yeni deneyim giderek daha az giriyor.** Rezervuarda kabul olasılığı `kota / görülen`. En zor koşulda
  şimdi ~%1,4. Hafızadaki ortanca geçiş ~20 bin bölüm yaşında. [koddan]
- **Zor koşulun hafızası küçük.** Kota, 5 drone'lu zor koşulda 43–72 bölümlük, 2 drone'lu kolayda
  500–640 bölümlük deneyime denk. Kolay koşulun geçişi 20–50 kat daha çok tekrar görülüyor.

Doğrulanmayan: canlı hafızanın içeriği kayda yazılmıyor; paylar koddan ve `bolumler.csv`'den hesaplandı.
Uyumlu ama karışık bir gözlem: hafıza iki kez boş başladı (0. ve 20.108. bölüm) ve iki seferde de doğrulama
8–12 bin bölüm yükselip durdu (ana ölçüt: 8.000'de %67; 20.000'deki %60'tan 28.000–32.000'de %72–75'e). Aynı anda öğrenme oranı ve odak da değişti; hafıza
etkisi bundan ayrılamaz. [tahmin]

### 3b. Kredi ataması ve sinyal/gürültü — KANITLANDI; ek bulgu: kopma değeri sıkışmış

**Ortak ödül kime yazılıyor.** Adımın takım ödülü o an açık olan bütün geçişlere aynen ekleniyor.
[koddan: `model.py` 726–730] Bir kopmada kopan bağın en çok iki ucu var. Kopma cezasını taşıyan
örneklerin kopan bağın ucundaki drone'a ait olan payı en çok 2/n: 2 drone'da %100, 3'te %67, 5'te %40;
uçlardan biri ground ise %50 / %33 / %20. Geri kalan örneklerde drone'un kendi eylemi ile ceza arasında
doğrudan bağ yok; ağ bunu ancak gözlemde ekibin durumu varsa açıklayabilir. [koddan]

**Ölçüm** [`lr3` 56.000 modeli, doğrulama haritaları, keşifsiz; karar anı sayısı parantezde]

| | 2 drone (3.154) | 3 drone (5.223) | 5 drone (26.670) | Kontrol eşik 500 (4.081) |
|---|---|---|---|---|
| En iyi iki aday arasındaki Q farkı, ortanca | 0,082 | 0,079 | 0,081 | 0,019 |
| Gerçekleşen getiri: ortalama | +4,70 | +3,31 | −0,06 | +3,91 |
| Gerçekleşen getiri: standart sapma | 2,33 | 4,39 | 5,14 | 0,76 |
| Ağın tahmini (seçilen adayın Q'su): ortalama | +4,92 | +4,79 | +2,33 | +3,92 |
| Tahmin hatasının standart sapması | 1,80 | 3,97 | 3,88 | 0,44 |
| Standart sapma ÷ aday farkı | 28 | 56 | 64 | 41 |

Okuma:
- Adaylar arası fark her drone sayısında aynı ve küçük (0,08). Getirinin saçılımı 2 drone'dan 5 drone'a
  2,2 kat büyüyor. Aynı farkı ayırt etmek için gereken örnek sayısı kabaca karesiyle, ~5 kat artar. [tahmin]
- 3a ile birlikte: 5 drone'lu koşulda geçiş başına örnek 8 kat az, gereken örnek ~5 kat fazla.
- **Ağ zor koşullarda iyimser.** 2 drone'da tahmin ile gerçek aynı (+4,9 / +4,7). 5 drone'da ağ +2,3
  bekliyor, gerçekleşen −0,06.

**Ağ kopmayı önceden görüyor mu?** [ölçüldü, aynı koşu]

| 5 drone, karar anı | Karar | Ağın kopma değeri (ort.) | Gerçekleşen kopma getirisi |
|---|---|---|---|
| Kopmaya ≤ 10 adım | 419 | −0,85 | −7,16 |
| Kopmaya 11–30 adım | 599 | −0,87 | −7,30 |
| Kopmaya 31–100 adım | 1.605 | −0,85 | −7,02 |
| Kopan bölümde, kopmaya > 100 adım | 6.165 | −0,75 | −4,86 |
| Başarılı bölüm | 13.099 | −0,17 | 0,00 |

- Kopmaya 3 adım kala verilen 203 kararda ortalama −0,75, ortanca −0,71.
- Bütün 39.128 kararda kopma değeri −3'ün altına yalnız %0,14'ünde iniyor.
- 3 drone'da da aynı: −0,34 / −0,23 / −0,29 / −0,45; başarılı bölümde −0,12.

Yani ağ "bu bölüm riskli" diyebiliyor ama "şimdi kopacak" diyemiyor. Ceza kalan süreye göre −2 ile −9,5 arasında
[koddan: `_reward_v3` 650–655], ölçülen ortalaması −7,2; ağın gördüğü −1 dolayında.

**Olası mekanizma.** Kayıp, bileşen başına Huber (δ = 1). [koddan: `reinforcementagent.py` 1520] Hedef iki
sonuçluysa (p olasılıkla −7,2, değilse ~0) ve p < 0,5 ise, Huber'in en iyi tahmini beklenen değer değil,
`−p / (1 − p)` olur:

| Kopma olasılığı p | 0,1 | 0,2 | 0,3 | 0,4 | 0,46 |
|---|---|---|---|---|---|
| Huber'in öğrettiği değer | −0,11 | −0,25 | −0,43 | −0,67 | −0,85 |
| Gerçek beklenen değer | −0,72 | −1,44 | −2,16 | −2,88 | −3,31 |

Ölçülen −0,85 ve −0,17 bu eğrinin üstüne oturuyor. Sonuç: ceza 7 de olsa 9,5 da olsa, ağın hissettiği
bedel p yarıyı geçene kadar ~1 birim, yani 10 hedefli tek ziyarette yaklaşık iki ziyaret ödülü. Ziyaret
ödülü (0,5) Huber'in karesel bölgesinde kaldığı için tam öğreniliyor. Bu, riskli hamleyi kârlı gösterir ve
risk drone sayısıyla arttığı için ölçekle büyür. **Sınanmadı:** değerin sıkışması ölçüldü, nedeninin Huber
olduğu ve başarıyı düşürdüğü doğrulanmadı. Sınaması ucuz (öneri Ö1).

### 3c. Çırpınma — İLİŞKİ VAR, YÖN AYRILAMIYOR; yükseltici, kök değil

**Karar ve değişim hızı** [ölçüldü: `lr3` eğitim, son 10.000 bölüm, ana ölçüt]

| | 2 drone | 3 drone | 5 drone |
|---|---|---|---|
| Karar anı / drone-adım | 0,043 | 0,072 | 0,075 |
| Değişim / drone-adım | 0,0167 | 0,0254 | 0,0407 |
| Sorulan kararın değişimle bitme oranı | 0,38 | 0,35 | 0,54 |
| Bir drone kaç adımda bir görev değiştiriyor | 60 | 39 | 25 |

**Zincirleme.** Bir drone görev değiştirince, son 5 adımda değiştirmemiş bütün öbür drone'lara karar
sorulur. [koddan: `model.py` 268–272] [ölçüldü: `lr3` 56.000, doğrulama haritaları]

| | 2 drone | 3 drone | 5 drone |
|---|---|---|---|
| Başka drone'un değişiminden sonraki ≤ n adımda sorulan kararların payı | %29 | %50 | %81 |
| O kararlarda değişim oranı | %45 | %48 | %66 |
| Öbür kararlarda değişim oranı | %35 | %35 | %34 |
| Dallanma = (n − 1) × değişim olasılığı | 0,38 | 0,83 | 2,40 |

Dallanma 1'in altındayken bir değişim sönüyor; 5 drone'da her değişim ortalama 2,4 yeni değişim doğuruyor
ve onu yalnızca 5 adımlık bekleme frenliyor. Sınır: olayın nedeni kayda yazılmıyor, eşleme zamanlamaya göre
yapıldı; 5 drone'da değişimler sık olduğu için bu payın bir kısmı rastlantı.

**Değişim ile kopma, koşul içinde** [ölçüldü: eğitim, son 20.000 bölüm; bölümler koşulun kendi içinde değişim
hızına göre üçe bölündü, sonra toplandı]

| 1000 adımda kopma | Az değiştiren üçte bir | Orta | Çok değiştiren üçte bir | Oran |
|---|---|---|---|---|
| `lr3`, 5 drone | 0,46 | 0,70 | 1,33 | 2,9 |
| `gerg`, 5 drone | 0,36 | 0,59 | 1,45 | 4,1 |
| `lr3`, 3 drone | 0,23 | 0,40 | 0,92 | 4,0 |
| `lr3`, 2 drone | 0,03 | 0,07 | 0,27 | 8,0 |

En az 150 adım süren bölümlerde, 5 drone: kopma oranı %23 / %38 / %60 (`lr3`), %19 / %26 / %52 (`gerg`).

İlişki her koşulda aynı yönde. Ama yön ayrılamıyor: bağ gerilince risk olayı zaten daha çok karar sorduruyor
(D59), yani gerginlik değişimi artırıyor olabilir. Kısa bölümlerde başlangıçtaki yoğun karar hızı da oranı
şişiriyor.

**Karşı kanıt.** Eşik 500 kontrolünde (5 drone, 10 hedef, çoklu) bölüm başına 173 (`lr3`), 287 (`gerg`)
değişim var ve başarı %97–100. Kısa koşuda 256 değişim, 0 kopma. Çırpınma pay bolken zararsız. Demek ki
çırpınma, dar payla birlikte öldürüyor.

**Hedefi yarı yolda bırakma** (kullanıcının "lider fikrini değiştirirse" fikri için) [ölçüldü: eğitim, 5 drone]:
ham sayıda kopan bölümlerde 1000 adımda 17,6, başarılıda 5,8 (`lr3`). Koşul içinde üçe bölününce tehlike
0,88 / 0,71 / 1,10 (`lr3`), 0,80 / 0,61 / 1,18 (`gerg`): ilişki zayıf ve düzensiz. Genel görev değişimi
(relay, slave yeniden bağlanmaları dahil) kopmayla çok daha sıkı ilişkili.

### 3d. Geometri ve fizibilite — TAVAN KÜÇÜK, ASIL ETKEN ADIM CİNSİNDEN PAY

**Başlangıç dizilimi** [koddan + hesap: 60 doğrulama dünyası] Başlangıçta en gergin bağ 5 drone'da eşiğin
0,64–0,71'i; hiçbir dünyada 0,9'u geçmiyor. Eşik 50'de başlangıç payı 15–18 piksel (3–3,6 adım).
**İlk 20 adımda kopan bölümlerin payı** [ölçüldü: doğrulama, 24.000 sonrası tüm ölçümler]: `lr3` ground var /
50 / 5 drone %2,0, ground yok / 50 / 5 drone %4,5; `gerg` %10,0 ve %6,9. Başlangıç, hataların küçük bir
parçası. Ortanca kopma adımı `lr3`'te 195, `gerg`'de 80. "Çoğu erken" ifadesi işin üçte biri bitmeden demek;
ilk adımlar değil.

**Ground'lu hedef uzaklığı** [koddan + hesap: 60 doğrulama dünyası]

| Eşik, drone | En uzak hedef ÷ (drone × eşik), ortanca: 3 / 5 / 10 hedef | Eşit aralıklı zincirde bağ başına pay |
|---|---|---|
| 50, 2–5 drone | 0,72–0,73 / 0,74–0,76 / 0,78 | 11–14 piksel = 2,2–2,8 adım |
| 100, 2–3 drone | 0,72–0,73 / 0,75–0,76 / 0,78 | 22–28 piksel = 4,4–5,5 adım |
| 100, 5 drone | 0,66 / 0,72 / 0,76 | 24–34 piksel = 4,9–6,7 adım |
| 200, 2–3 drone | 0,68–0,69 / 0,72–0,73 / 0,75–0,77 | 47–63 piksel = 9–13 adım |
| 200, 5 drone | 0,47 / 0,51 / 0,58 | 85–107 piksel = 17–21 adım |

- En az bir hedefin 0,7'den uzak olma olasılığı (eşik 50): 3 hedefte %58–62, 5 hedefte %77–82, 10 hedefte
  %97–98. Kuramsal değer `1 − (0,7/0,8)^(2m)`: %55 / %74 / %93. Yani 10 hedefli her bölüm fiilen "tam menzil"
  bölümü.
- Eşik 200 + 5 drone'da daire haritadan büyük (yarıçap 800 piksel), hedefler haritayla sınırlanıyor ve göreli
  menzil 0,5'e düşüyor. Bu hücrenin %67–70 ile öbür 5 drone'lu ground hücrelerinden çok iyi olmasının
  doğrudan açıklaması bu.
- Göreli menzil eşik 50 ve 100'de aynı (0,73–0,78). Fark, payın adım cinsinden değeri: 2,2–2,8 adım ile
  4,4–6,7 adım.

**Aynı model, yalnız eşik değişince** [ölçüldü: `lr3` 56.000, 5 drone, 20'şer bölüm; kontrol 8 bölüm]

| 1000 adımda kopma | Eşik 50 | Eşik 100 | Eşik 200 | Eşik 500 |
|---|---|---|---|---|
| Ground var | 3,11 | 0,60 | 0,38 | 0,00 |
| Ground yok | 0,51 | 0,07 | 0,05 | – |

Eşik 50'den 100'e adım başı tehlike 5–7 kat düşüyor; ground'un çarpanı her eşikte 6–9 kat.

**Neden adım?** Hız 5 piksel/adım, relay noktası 10 piksel kayınca güncelleniyor, karar bekleme süresi 5 adım
(25 piksel), slave takip mesafesi 0,8 × eşik, güvenli relay 0,85, gergin relay 0,95, ödülde tehlike bölgesi
0,9. [koddan] Oranla verilen her pay eşik 50'de piksel olarak dörtte bire iniyor: 0,95 = 2,5 piksel = yarım
adım, 0,9 = 5 piksel = bir adım, 0,85 = 1,5 adım, 0,8 = 2 adım. İki drone zıt yöne giderse bağ adımda 10
piksel açılıyor.

**Ne kadarı tavan, ne kadarı öğrenme eksiği?**
- Elle ideal zincir, eşik 50 / 5 drone / 10 hedef: 17/20 (%85; 20 haritada %95 aralığı kabaca %64–95).
  Model aynı hücrede %3–7. Tavanın açıkladığı kısım en çok ~15 puan; kalan ~80 puan öğrenme ve eşgüdüm.
  Elle zincir en iyi politika olmadığı için gerçek tavan daha yüksek olabilir. [ölçüldü + tahmin]
- Önceki ideal zincir ölçümleri birbirini tutmuyor: eşik 100 / 5 drone / 10 hedefte bir ölçümde 19/20, başka
  bir ölçümde %56 (docs/2, 22 Aralık). **Tavan iyi ölçülmüş değil.**
- Tavan olmadığını gösteren ikinci kanıt: zor hücreler eğitimde kısa menzilde koşuyor ve orada da başarısız.

| Koşul (`lr3`) | Müfredat menzili | O menzilde kilitli kaldığı bölüm | Eğitim başarısı (son 10.000) | Doğrulama (tam menzil) |
|---|---|---|---|---|
| var, 50, 5 drone, 10 hedef, tek | 0,70 | 12.792'den beri | %17 | %3–7 |
| var, 50, 5 drone, 5 hedef, çoklu | 0,65 | 19.788'den beri | %45 | %0 |
| var, 100, 5 drone, 10 hedef, tek | 0,80 | 13.292'den beri | %31 | %17 |
| var, 100, 5 drone, 3 hedef, çoklu | 0,80 | 35.424'ten beri | %52 | %10 |
| var, 50, 3 drone, 5 hedef, çoklu | 0,95 | 26.988'den beri | %46 | %33–53 |

  Menzil 0,70'te eşit aralıklı zincirde bağ başına pay yaklaşık 23 piksel (4,5 adım). Geometri rahatken de 5 drone +
  eşik 50 %17–45. [ölçüldü + hesap]
- Düzeltme: daha önce "eğitimde hedefler menzilin 0,91'inde" dendi. 0,91 bütün ground'lu koşulların
  ortalaması. En kötü iki koşul 0,65 ve 0,70'te. Doğrulama ile eğitim arasındaki fark "son %9" değil,
  son %30–35.
- Menzil etkisi (D61 ölçümü, `sifir_s_tam` 12.000 modeli, 5 zor koşul, 24 harita): menzil 0,50 / 0,70 / 0,85 /
  1,00 için 101 / 62 / 27 / 18 (120 üzerinden).

### 3e. Sahipsiz bağ — KANITLANDI

Hareket kuralları: lider hedefe düz gider ve hiçbir bağa bakmaz; slave liderine 0,8 × eşikten uzaksa yaklaşır;
relay kendi noktasına gider; serbest drone durur. [koddan: `engine.py` 575–600] Kuralın koruduğu tek bağ
takipçi–lider bağı. Ground'a giden son halka, başka liderin relay'i ile kurulan bağ, duran serbest drone ile
kurulan bağ kimsenin değil.

**Ağaçtaki sahipsiz bağ sayısı** [ölçüldü: `lr3` 56.000, 5 adımda bir örnek; "sahipli" = iki uçtan biri
ötekinin takipçisi]

| | Ağaçtaki bağ | Sahipsiz bağ (ort.) | Sahipsiz pay | En gergin bağın sahipsiz olduğu süre |
|---|---|---|---|---|
| Ground var, 2 drone | 2 | 1,08 | %54 | %43 |
| Ground var, 3 drone | 3 | 1,89 | %63 | %49 |
| Ground var, 5 drone | 5 | 3,63 | %73 | %61 |
| Ground yok, 2 drone | 1 | 0,03 | %3 | %4 |
| Ground yok, 3 drone | 2 | 0,74 | %37 | %15 |
| Ground yok, 5 drone | 4 | 2,51 | %63 | %46 |

**Kopan bağ** — üç ayrı ölçüm aynı şeyi söylüyor:

| Ölçüm | Kopma | Sahipsiz bağda |
|---|---|---|
| `lr3` 56.000, doğrulama haritaları (bu rapor; yalnız 5 drone) | 45 | 38 (%84) |
| `lr3` 32.000, haritalar 71901 (`yapisal2.json`; 4 kopma 3 drone'lu) | 41 | 31 (%76) |
| `lr3` 32.000, bench haritaları (`gui_ornek.json`; 4 kopma 3 drone'lu) | 31 | 23 (%74) |

Bu rapordaki 45 kopmada uçlar: lider–relay 19, relay–slave 7, slave–ground 6, lider–lider 4, serbest–lider 2,
lider–ground 2. Kopma anında lider sayısı: 0 lider 9, 1 lider 20, 2 lider 11, 3 lider 3, 4 lider 2.

**Doğru drone'a soruluyor mu?** Evet. 45 kopmanın 40'ında kopan bağın ucundaki drone'a son 4 adımda karar
soruldu; 45'inde son 10 adımda. Yani olay sistemi (D59) işini yapıyor. O drone'ların son 4 adımdaki 57
seçimi: sürdür 16, gergin relay 13, lider 10, slave 9, çapa 5, serbest 2, relay 2. O kararda en iyi iki aday
arasındaki fark ortanca 0,10.

Okuma: sorun "kimse sorulmadı" değil. Drone soruluyor, ama (i) kopmayı değerinde görmüyor (3b),
(ii) elindeki adayların çoğu o bağı korumuyor: sürdür, gergin relay (0,95 = eşik 50'de 2,5 piksel pay) ve
lider bağı daha da gerebilir, (iii) soru kopmaya 1–2 adım kala geliyor.

**2 drone neden sağlam?** Ground'lu 2 drone'da da bağların yarısı tanım gereği sahipsiz ama başarı %90–100.
Çünkü tek relay ground ile liderin ortasında durur; iki bağı da relay kuralı korur. 5 drone'da aynı korumayı
veren dizilim "tek lider, dört relay" ve ağ onu tutturmuyor. Sahipsizlik, drone sayısı arttıkça ortaya çıkan
dizilim çeşitliliğinin sonucu.

**Çözüm tasarımları (kural yok, veto yok, ortak ödül):** bölüm 5, Ö3.

### 3f. Öğrenme eğrisi — ZOR HÜCRELER DÜZ

[ölçüldü: `val.csv`; eğim 24.000 sonrası, 10.000 bölüm başına puan]

| Grup | `lr3` seyir: 8k, 16k, 24k, 32k, 40k, 48k, 56k, 60k | `lr3` eğim | `gerg` eğim | Hüküm |
|---|---|---|---|---|
| Ana ölçüt | 67, 65, 68, 71, 69, 66, 74, 71 | +0,5 | −1,3 | Düz / geriliyor |
| 2 drone | 77, 85, 92, 87, 92, 93, 95, 90 | +0,7 | −1,8 | Doymuş, salınıyor |
| 3 drone | 82, 77, 87, 85, 87, 75, 88, 93 | −0,2 | −2,2 | Salınım (ölçüm başına 60 bölüm) |
| 5 drone | 54, 49, 46, 56, 49, 48, 57, 51 | +0,7 | −0,5 | **8.000'den beri düz** |
| Ground var, 50, 5 drone | 10, 0, 0, 0, 5, 5, 5, 0 | +0,5 | −0,3 | Hiç açılmadı |
| Ground var, 100, 5 drone | 15, 20, 5, 10, 15, 10, 25, 10 | +1,3 | −0,3 | Hiç açılmadı |
| Ground var, 200, 5 drone | 80, 50, 45, 75, 55, 60, 70, 70 | +4,1 | −2,7 | Salınım; iki kol ters yönde |
| Ground yok, 50, 5 drone | 55, 50, 45, 60, 50, 40, 55, 45 | −2,8 | −0,3 | Düz / geriliyor |
| Ground var, 50, 3 drone | 30, 20, 50, 50, 70, 10, 40, 70 | +0,3 | −0,3 | Büyük salınım (10 harita) |

Hücre başına 10–20 bölüm olduğu için tek ölçüm ±11–15 puan oynar; hücre eğimlerinin çoğu gürültü içinde.
Güvenilir olan toplu resim: 8.000. bölümdeki düzey, 52 bin bölüm sonra 4 puan yukarıda.

### 3g. Hedef sayısı: ayrı bir neden değil — KANITLANDI

[ölçüldü: `ana_v6g_bilgi`, hücre başına 96 bölüm; `r` = ziyaret ÷ (ziyaret + kopma)]

| Ground, drone | `r`: 3 / 5 / 10 hedef (tek ziyaret) | Başarı: 3 / 5 / 10 hedef | `r^V` tahmini |
|---|---|---|---|
| yok, 2 | 0,971 / 0,987 / 0,971 | %92 / %94 / %75 | %92 / %94 / %75 |
| yok, 5 | 0,949 / 0,912 / 0,917 | %85 / %62 / %46 | %85 / %63 / %42 |
| var, 2 | 1,000 / 1,000 / 0,996 | %100 / %100 / %96 | %100 / %100 / %96 |
| var, 3 | 0,873 / 0,851 / 0,837 | %60 / %42 / %6 | %67 / %45 / %17 |
| var, 5 | 0,664 / 0,775 / 0,768 | %23 / %25 / %2 | %29 / %28 / %7 |

`r` hedef sayısıyla sistemli değişmiyor; başarı `r^V` ile birkaç puan içinde tahmin ediliyor. Hedef sayısı
arttıkça başarı düşüyor çünkü aynı kopma tehlikesine daha çok kez giriliyor.

**%80 için gereken `r`** = `0,8^(1/V)`: 3 ziyaret 0,928; 5 ziyaret 0,956; 9–10 ziyaret 0,976–0,978;
15 ziyaret 0,985; 30 ziyaret 0,993. Bugün [ölçüldü: son 3 doğrulama]:

| Koşul | V | `lr3`: başarı, `r` | Tehlike kaç kat düşmeli | `gerg`: başarı, `r` | Kaç kat |
|---|---|---|---|---|---|
| var, 50, 5 drone, 5 hedef, çoklu | 15 | %0, 0,826 | 11,8 | %7, 0,678 | 21,8 |
| var, 50, 5 drone, 10 hedef, tek | 10 | %3, 0,758 | 11,0 | %3, 0,667 | 15,1 |
| var, 100, 5 drone, 10 hedef, tek | 10 | %17, 0,860 | 6,3 | %17, 0,834 | 7,5 |
| var, 100, 5 drone, 3 hedef, çoklu | 9 | %10, 0,865 | 5,5 | %10, 0,711 | 11,8 |
| yok, 50, 5 drone, 3 hedef, çoklu | 9 | %50, 0,925 | 3,1 | %47, 0,899 | 4,1 |
| yok, 50, 5 drone, 10 hedef, tek | 10 | %53, 0,941 | 2,7 | %83, 0,981 | 0,9 |
| var, 50, 3 drone, 5 hedef, çoklu | 15 | %53, 0,963 | 2,5 | %33, 0,924 | 5,1 |

Sonuç: hedef, ödülü ya da eğitim süresini biraz ayarlamak değil, kopma tehlikesini bir büyüklük sırası
düşürmek. Çoklu ziyaret 10 hedefte (30 ziyaret) %80 için ziyaret başına kopma en çok %0,7 olmalı.

---

## 4. Payların tahmini

Kesin ayrıştırma bu veriden yapılamaz; nedenler çarpışıyor. Verinin izin verdiği kadarı:

| Soru | Cevap | Güven |
|---|---|---|
| Hataların ne kadarı kopma? | ~%90 | ölçüldü (hata dökümü) |
| Hataların ne kadarı 5 drone'lu hücrelerde? | %70–82 | ölçüldü |
| 5 drone'lu kopmaların ne kadarı sahipsiz bağda? | %74–84 | ölçüldü (3 ölçüm) |
| En kötü hücrede fizibilite tavanı ne kadarını açıklar? | En çok ~15 puan / ~95 puanlık açığın | ölçüldü, 20 harita, belirsiz |
| Eşik 50'nin eşik 100'e göre adım başı tehlike çarpanı? | 5–7 kat | ölçüldü, 20'şer bölüm |
| Ground'un çarpanı (5 drone)? | 6–9 kat | ölçüldü, 20'şer bölüm |
| İlk 20 adımdaki kopmalar? | Bölümlerin %0–10'u | ölçüldü |
| Süre aşımı? | Bölümlerin %2–3'ü | ölçüldü (hata dökümü) |
| Ortamın (duvar, rüzgâr) drone etkisindeki payı? | Ground'luda ~0; ground'suzda duvar 6–16 puan | ölçüldü, eski model |
| Hedef sayısının kendine özgü payı? | ~0; hepsi birikim | ölçüldü, eski model |
| Kopma değerinin sıkışması kaç puan götürüyor? | Bilinmiyor | doğrulanmadı |
| Hafıza kuralı kaç puan götürüyor? | Bilinmiyor | doğrulanmadı |

---

## 5. Kısıtlara uygun çözüm önerileri

Hepsi şu çizginin içinde: tek ortak model, ödül ekibe ortak, kural tabanlı bağlantı koruma yok, veto ve
kalkan yok, lider sayısı kuralı yok, kural tabanlı karşılaştırma yok. Her öneri bir bayrakla açılıp kapanır
ve ablasyon kolu olarak ölçülebilir. Kod değişikliği bu rolde yapılmadı.

### Ö1 — Kopma değerinin sıkışmasını sına ve gider (öncelik 1)

- **Ne:** Kayıpta kopma bileşeni için Huber δ'sını ceza ölçeğine çıkar (δ ≈ 10) ya da o bileşende kare hata
  kullan. Eşdeğer yol: bütün ödülleri sabit bir katsayıyla küçültüp cezayı karesel bölgeye sok. Ödülün
  içeriği ve kime yazıldığı değişmez.
- **Önce sına (eğitim gerektirmez):** bölüm 3b'deki tablo her yeni modelde tekrar üretilebilir. Başarı ölçütü:
  kopmaya ≤ 10 adım kala kopma değeri −0,85'ten gerçek değere (−3 ve altı) yaklaşmalı ve kopmaya uzakken
  küçük kalmalı.
- **Beklenen etki:** Riskli hamlenin bedeli ağın gözünde ~1 birimden gerçek değerine çıkar. Bütün kopma
  hücrelerine dokunur. Büyüklüğü bilinmiyor.
- **Risk:** Büyük hedefler gradyanı büyütür; tepe-sonra-gerileme kötüleşebilir. Gradyan kırpma (10) var;
  öğrenme oranı düşürülmeli. Ağ aşırı çekingenleşip süre aşımına kayabilir; süre aşımı ayrıca izlenmeli.
- **Maliyet:** Birkaç satır ve bir bayrak. Sınama: aynı kayıttan 6–8 bin bölümlük kısa kol (~1,5–2 saat),
  sonra sıfırdan kol.
- **Not:** Bu sınanmadan, kopma cezasının büyüklüğünü değiştiren deneyler (D41, D45) yorumlanamaz; ağ o
  büyüklüğü zaten görmüyor olabilir. Küçük ek bedeller (D62, 0,97 fikri) karesel bölgede kaldığı için tam
  görülür, ama karşılarındaki kopma bedeli sıkışmış kaldıkça dengeyi tek başlarına değiştirmeleri zor.

### Ö2 — Hafıza: kota ve tazelik (öncelik 2)

- **Ne:** (i) Kota, koşulun bölüm başına geçiş sayısıyla orantılı olsun; yani her koşul hafızada eşit sayıda
  **bölümlük** deneyim tutsun. (ii) Her kovanın yarısı son gelenler (sıralı), yarısı rezervuar olsun.
  (iii) Kapasite 300 bin → 1 milyon.
- **Bellek:** Geçiş başına ham boyut 2,2 KB (2 drone, 3 hedef) – 4,7 KB (5 drone, 10 hedef). [koddan]
  1 milyon geçiş ~4–5 GB + nesne yükü. [tahmin] İki eğitim aynı anda koşarken sığmaz; tek kol koşmalı.
- **Beklenen etki:** Zor koşulların güncel deneyimi %1,4–2,9 yerine anlamlı oranda hafızaya girer; odak
  (D48) ilk kez gradyana yansır.
- **Risk:** Rezervuarın konma nedeni (D34) eski deneyimi unutmamaktı; kolay koşullar gerileyebilir. Yarı
  rezervuar bunu sınırlar. 5 drone'un gradyan payı %50'den ~%80'e çıkar; 2 drone'lu koşullar izlenmeli.
- **Maliyet:** `StratifiedReplay` içinde ~30 satır + test. Etkisi ancak eğitimle görülür (bir gece).
- **Ek ölçüm:** Kova boyutları ve kabul oranı `egitim.log`'a yazılsın; bugün hafızanın içi görünmüyor.

### Ö3 — Sahipsiz bağ için eylem seçeneği ve gözlem (öncelik 3)

Üç parça; hepsi seçenek ve bilgi, hiçbiri zorlamıyor.

- **Ö3a — "Bağı tut" adayı.** Drone başına bir yeni aday: ağaçtaki en gergin sahipsiz bağın orta noktasına
  relay ol (bağın iki ucu "lider" ve "taban düğüm" sayılır; mevcut relay hareket kodu kullanılır). Aday sayısı
  drone başına 1 artar. Seçip seçmemek ağın kararı.
- **Ö3b — Adaya "sonrası" bilgisi.** D49'daki "bu adaydan sonra lider sayısı" mantığıyla iki sütun: bu aday
  seçilirse (i) ağaçta kaç sahipsiz bağ kalır, (ii) en gergin sahipsiz bağın kopmaya kaç adımı kalır.
  İkisi de tek adımlık geometri hesabı; tahmin değil.
- **Ö3c — Gözlemde ekip tehlikesi.** Her drone'un gözlemine: ekipteki en gergin bağın kalan adım cinsinden
  payı, o bağın sahipli olup olmadığı, benim o bağın ucunda olup olmadığım, bağın bana göre yönü. Bu aynı
  zamanda 3b'deki kredi sorununu hafifletir: ortak cezayı alan ama bağın ucunda olmayan drone, cezayı
  gözlemiyle açıklayabilir.
- **Beklenen etki:** 5 drone'lu kopmaların %74–84'ünün düştüğü bağ türü için ağın elinde ilk kez doğrudan bir
  hamle olur. Etki büyüklüğü bilinmiyor; Ö1 olmadan ağın bu hamleyi seçmek için nedeni zayıf kalabilir.
- **Risk:** Gözlem ve aday boyutu değişir, eski modeller açılamaz (sıfırdan eğitim). "Gözlem veri yığını
  olmasın" kararı gereği her sütun ablasyonla ölçülmeli. Ö3a, relay kuralının bir çeşidi olduğu için hakemin
  "bu kural mı" sorusuna açık; cevap: zorunlu değil, ağ seçmezse hiçbir şey olmaz, D47/D52/D54 ile aynı tür.
- **Maliyet:** ~80–120 satır (aday üretimi, `VirtualRoles`, özellik sütunları) + testler; bir gün kod,
  bir gece eğitim.

### Ö4 — Payları adım birimine çevir (öncelik 4)

- **Ne:** Oranla tanımlı eşikleri "kopmaya kalan adım" ile tanımla: `pay = (eşik − uzunluk) / hız`.
  Ödülde tehlike bölgesi (`v3_tension_from` 0,9), D62 germe cezası, güvenli ve gergin relay aralığı
  (0,85 / 0,95), gözlemdeki gerginlik ölçeği. Olay tarafı zaten böyle (D59: 4 adım).
- **Örnek:** "kopmaya ≤ 4 adım" = eşik 50'de oran 0,60, eşik 100'de 0,80, eşik 200'de 0,90. Bugünkü 0,9 eşik
  200 için doğru, eşik 50 için 3 adım geç.
- **Beklenen etki:** Eşik 50 hücreleri (hataların %44–54'ü). Uyarı ve bedel, drone'un hâlâ bir şey
  yapabileceği anda gelir.
- **Risk:** Eşik 50'de uzak hedefte bağlar zaten 0,76'da durmak zorunda (pay 2,2–2,8 adım). Bölge 4 adımdan
  başlarsa ağ uzak hedefe giderken sürekli bedel öder ve gitmemeyi öğrenebilir. Bölge sınırı ve bedelin
  toplamı birlikte ayarlanmalı; potansiyel tabanlı (iadeli) kısım ile iadesiz kısım ayrı ablasyon olmalı.
- **Maliyet:** ~20 satır + bayrak. Eski modellerle uyumsuz (gözlem ölçeği değişirse).

### Ö5 — Müfredat kilidini aç (öncelik 5)

- **Ne:** Zor hücreler 0,65–0,80 menzilde 27–49 bin bölümdür kilitli ve doğrulama 1,0'da. Öneri: bölüm
  menzili tek seviye yerine bir dağılımdan çekilsin (örneğin seviyenin altı, seviye ve tam menzil karışık),
  böylece ağ her koşulda tam menzili de görsün.
- **Beklenen etki:** Eğitim–doğrulama farkının "hiç görülmemiş menzil" kısmı kapanır. Kaç puan olduğu
  bilinmiyor; D57 denemesi ölçüm gücü yetmediği için sonuçsuz kalmıştı.
- **Risk:** Tam menzil bölümleri bugün çoğunlukla kopmayla bitiyor; hafızayı başarısız örnekle doldurur.
  Ö1 ve Ö2'den sonra denenmeli.
- **Maliyet:** `pilot.py` içinde ~15 satır; `reach_full_share` zaten var, 0'da duruyor.

### Ö6 — Zincirleme kararı kıs (öncelik 6)

- **Ne:** "Başka drone değiştirdi" olayı herkese değil, etkilenenlere gitsin: değişen drone'un lideri,
  takipçileri, aynı hedefe gidenler ve ağaçta komşusu olanlar. Bekleme süresi (5 adım) eşikle orantılı
  olabilir. Bu, kararın **ne zaman** sorulduğunu değiştirir; ne seçileceğine dokunmaz.
- **Ek (kullanıcı fikrinin ortak hali):** tehlike bölgesindeyken yapılan görev değişiminin bedeli bütün ekibe
  yazılsın. Bugün değişim bedeli yalnız değiştiren drone'a yazılıyor (bkz. açık soru 3).
- **Beklenen etki:** 5 drone'da dallanma 2,4'ten 1'in altına inerse değişim sayısı birkaç kat düşer.
  Başarıya etkisi belirsiz: çırpınma kök neden değil, yükseltici.
- **Risk:** Gerekli yeniden dizilim gecikir. Kontrol satırı (eşik 500) ve ground'suz koşullar izlenmeli.
- **Maliyet:** `_events` içinde ~15 satır.

### Ö7 — Gürültüyü azalt (öncelik 7)

- **Ne:** Batch 64 → 256 (güncelleme sıklığı aynı oranda seyreltilerek hesap yükü sabit tutulabilir);
  doğrulama ve tablo için ağırlıkların hareketli ortalaması.
- **Beklenen etki:** Gradyan gürültüsü yarıya iner; tepe-sonra-gerileme yumuşar. Zor hücreleri açması
  beklenmez.
- **Risk:** Düşük. **Maliyet:** yapılandırma + ~10 satır.

### Ö8 — Ölçüm altyapısı (kod riski yok, hemen yapılabilir)

- Her tabloda başarının yanında **ziyaret başına güvenilirlik `r`** ve gereken `r` verilsin (bölüm 3g).
- Ground'lu sonuçlar **en uzak hedef ÷ (drone × eşik)** dilimlerine göre de raporlansın (< 0,6; 0,6–0,7;
  > 0,7). Bu, ölçütü değiştirmez; zorluğun nereden geldiğini gösterir.
- **Fizibilite tavanı** her zor hücrede en az 100 haritada ölçülsün (elle ideal zincir yalnızca tavan
  ölçümüdür, tabloya yöntem olarak girmez). Bugünkü 17/20, %80 hedefinin ulaşılabilir olduğunu göstermeye
  yetmiyor.
- Doğrulamada hücre başına harita 10 → en az 30. Bugün tek ölçüm ±11–15 puan oynuyor ve en iyi modelin
  seçimi büyük ölçüde gürültü seçiyor.
- 26 koşulluk tasarım, drone sayısı ile ortamı ayıramıyor. Ya 2 / 3 / 5 drone'un her biri en az iki ortamda
  koşsun ya da ayrım test tablosunda (576 koşul) yapılsın ve belgeye böyle yazılsın.

### Önerilmeyenler

- **Kişiye özel ceza (D55/D56, sorumluluk payı):** ortak ödül kararına aykırı. Önerilmiyor.
- **Kopmayı engelleyen her tür kural, maske, kalkan, lider sayısı sınırı:** önerilmiyor.
- **"Temkinli lider" seçeneği** (docs/2'de Ö4: hedefe giden ama bağı gerilince bekleyen ikinci lider adayı):
  bir seçenek olsa da içinde bağlantıya göre duran bir hareket var. Kural çizgisinin sınırında; bu raporda
  önerilmiyor, karar kullanıcıda.
- **Takım değeri (ajan Q'larının toplamını ortak ödülle eğitmek):** ortak ödül ilkesine uygun ve kredi
  sorununun ders kitabı çözümü, ama olay bazlı eşzamansız kararla büyük yeniden yazım. 31 Ocak'a kadar
  riskli; ancak Ö1–Ö4 yetmezse.

---

## 6. Kullanıcının fikri: "0,97'nin üstünde lider ödül almazsa ya da fikrini değiştirirse ortak ceza"

Veriyle değerlendirme [ölçüldü: `uyari.json`, `gerg` 48.014 modeli, haritalar 71901]:

| Eşik | Kopma | Kopmadan bir önceki adımda oran ≥ 0,97 | < 0,90 (uyarı bölgesine girmeden kopan) | 0,97 = kopmaya |
|---|---|---|---|---|
| 50 | 16 | 5 | 3 | 1,5 piksel = 0,3 adım |
| 100 | 13 | 1 | 0 | 3 piksel = 0,6 adım |
| 200 | 3 | 3 | 0 | 6 piksel = 1,2 adım |

- Eşik 50 ve 100'deki 29 kopmanın yalnızca 6'sında (%21) bağ, kopmadan bir adım önce 0,97'nin üstündeydi.
  Kalan %79'da bu ceza kopmadan önce hiç tetiklenmezdi. 0,97 her eşikte kopmaya en çok bir adım.
- "Lider fikrini değiştirirse" kısmı: hedefi yarı yolda bırakma ile kopma arasındaki ilişki koşul içinde zayıf
  (bölüm 3c). Genel görev değişimi daha sıkı ilişkili.
- Bölüm 3b geçerliyse asıl kopma bedeli ağın gözünde ~1 birim; küçük bir ek bedel bu dengeyi ancak
  kopmadan birkaç adım önce gelirse değiştirebilir.

**Öneri:** fikrin özü (gergin bölgede kararsızlığın ortak bedeli) korunarak üç değişiklik:
(1) eşik oran değil kalan adım olsun (Ö4; örneğin kopmaya ≤ 4 adım), (2) yalnız liderin hedef değiştirmesi
değil, bölgedeki her görev değişimi sayılsın ve bedel ekibe yazılsın (Ö6), (3) Ö1'den sonra denensin.
Ablasyon kolu olarak ölçülmeli; tek başına zor hücreleri açması beklenmez.

---

## 7. Daha uzun eğitim neyi çözer, neyi çözmez?

**Çözmez** (bu yapıda):
- 5 drone'lu hücreler. 8.000'den 60.000'e 52 bin bölümde değişim −3 puan (`lr3`).
- Ground var + 5 drone + eşik 50 / 100. 60 bin bölümde hiç açılmadı; müfredat 13–20 bin'den beri kilitli;
  hafızaya yeni deneyimin %1,4–2'si giriyor.
- `gerg` kolu 32.000'deki %75'ten sonra geriliyor (%62).

**Çözebilir:**
- Tek ölçüm gürültüsü: daha çok ölçüm noktası, daha iyi bir kayıt yakalama şansı verir. Bu öğrenme değil,
  seçimdir; hücre başına 10 haritayla seçilen "en iyi" kayıt testte geri düşer.
- Ö1–Ö3'ten sonra: zor koşul bölümde 4 kat çok geçiş üretiyor ve gürültüsü 2 kat fazla. O zaman uzun eğitim
  anlamlı olur ve bütçe bölüm sayısıyla değil, koşul başına **güncel** geçiş sayısıyla planlanmalı.

---

## 8. Açık sorular ve doğrulanmayanlar

1. Kopma değerinin sıkışmasının nedeni gerçekten Huber mi, yoksa gözlem kopmayı öngörmeye yetmiyor mu?
   İkisi aynı ölçümü üretir. Ayırmak için: aynı hafızadan yalnız kopma başını kare hatayla yeniden eğitip
   kopmaya ≤ 10 adımdaki değerine bakmak yeter (oynatma gerektirmez).
2. Rezervuar hafızanın tazelik sorunu başarıyı düşürüyor mu? Hesap doğru, etki ölçülmedi.
3. Değişim maliyeti bugün yalnız değiştiren drone'un geçişine yazılıyor (`model.py` 728–729). Bu, "ödül
   ekibe ortak" kararıyla tam örtüşmüyor. 5 drone'da her drone ekibin değişim bedelinin beşte birini görüyor.
   Bilinçli bir istisna mı, yoksa ortak yazılmalı mı? Karar kullanıcıda.
4. Fizibilite tavanı kaç? 17/20, 19/20 ve %56 ölçümleri birbirini tutmuyor. %80 hedefi en kötü hücrede
   tavanın güven aralığının içinde.
5. Çırpınma mı kopmayı getiriyor, gerginlik mi çırpınmayı? Olay nedeni kayda yazılırsa ayrılır.
6. Eski tam çapraz koşudaki "ortam etkisi yok" sonucu bugünkü modelde de geçerli mi? 576 koşullu test
   tablosu çıkınca aynı tablo yeniden kurulmalı.
7. Sahipsiz bağ sayımı dar tanımla yapıldı (yalnız takipçi–lider). Relay'in taban düğümüyle bağı da kuralla
   korunuyor; geniş tanımla 2 drone'daki %54 düşer. 5 drone'daki kopma payı (%74–84) üç ölçümde tutarlı.
8. Bu rapordaki kısa koşu tek model (`lr3` 56.000) ve doğrulama haritalarıyla yapıldı; tek tohum.

---

## 9. Betikler ve ham çıktılar

Klasör: `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/` (geçici; kalıcı olması istenirse
`tools/teshis/` altına taşınmalı).

| Dosya | Ne üretir |
|---|---|
| `olcek_val.py` | Bölüm 3f: hücre bazında doğrulama eğrileri ve eğimler |
| `olcek_bolum.py` | Bölüm 3a ve 3c: geçiş, hafıza ve gradyan payları; karar ve değişim hızı |
| `olcek_cirpinma.py` | Bölüm 3c: koşul içinde değişim hızı ile kopma tehlikesi |
| `olcek_geo.py` | Bölüm 3d: başlangıç payı, hedef uzaklığı, kopma adımı dağılımı |
| `olcek_faktor.py` | Bölüm 2 ve 3g: eski tam çapraz koşu, ortam × drone, ziyaret başına güvenilirlik |
| `olcek_sim.py` | Kısa ölçümlü koşu (tek süreç, süre bütçeli); çıktı `sim_*.json` |
| `olcek_sim_ozet.py`, `olcek_sim_ozet2.py`, `olcek_zincirleme.py` | Bölüm 3a, 3b, 3c, 3e, 6: aday sayısı, Q ölçümleri, sahipsiz bağ, zincirleme, 0,97 |

Çalıştırma: proje kökünden `.venv/bin/python <betik>`. `olcek_sim.py` argümanları: etiket, süre bütçesi (sn),
harita sayısı, koşullar. Hiçbiri proje dosyalarına yazmaz.
