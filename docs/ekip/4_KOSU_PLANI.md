# 4 — Koşu planı (deney tasarımı)

> **Rol:** deney tasarımcısı. **Tarih:** 24 Aralık 2026, gece. **Kapsam:** 25 Aralık – 31 Ocak arası bütün koşular (eğitim, seçim, test, ablasyon, tohum tekrarları).
>
> **Bu turda yapılan:** yalnızca okuma ve kayıtlı veriden hesap. Simülasyon koşturulmadı, mevcut hiçbir dosya değiştirilmedi, hiçbir eğitim süreci başlatılmadı ya da durdurulmadı. Yeni dosyalar: bu rapor, `docs/ekip/4_kosul_kumeleri.json` (önerilen koşul kümeleri) ve `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/` altındaki üç ölçüm betiği.
>
> **Okunan belgeler:** `docs/1_PROJE_VE_GECMIS.md` (D1–D62), `docs/2_DUZELTMELER_VE_YAPILACAKLAR.md`, `docs/YAYIN_YOL_HARITASI.md`, `sonuclar/hata_dokumu_24aralik.md`, `sonuclar/yapi_kontrolu_24aralik.md`. `docs/3_YAPI_NASIL_ISLIYOR.md` diskte yok (aşağıda not edildi).
>
> **Sayıların etiketi:** *ölçüldü* = bu turda kayıttan hesaplandı; *koddan* = koddan okundu; *tahmin* = hesapla çıkarıldı, doğrudan ölçülmedi.

---

## 0. Özet

1. **Veri ayrımı sağlam, iki zayıf nokta var.** Eğitim, izleme, seçim ve test haritaları ayrı ana tohumlardan geliyor (71001 / 71002 / 71003 / 71004) ve doğrulama haritaları müfredata ya da odağa girmiyor (koddan). Zayıf noktalar: (a) sabahki otomatik zincir test haritalarını (71004) **bugünkü, nihai olmayan** modelle kullanacak; sonuç tasarım kararlarını etkilerse "test bir kez" ilkesi bozulur. (b) Test süreyle sınırlı (`--minutes 120`), deneme sayısı makinenin o anki hızına bağlı.
2. **Çözüm:** 71004 "geliştirme testi" olarak adlandırılsın; makalenin tablosu için **hiç kullanılmamış yeni bir test tohumu (71005)** ve yeni bir nihai seçim tohumu (71006) mühürlensin. Test sabit tur sayısıyla koşulsun.
3. **Koşul kümesi karışık.** 24 ana koşulda 2 drone yalnız duvarlı+yavaş bölgeli ortamda, 3 drone yalnız boş ortamda var (ölçüldü). Önerilen `A72` (eğitim) ve `B72` (doğrulama) kümeleri 72'şer koşul, birbirleriyle ortak koşulları yok ve bütün faktör çiftlerinde tam dengeli (ölçüldü, `4_kosul_kumeleri.json`).
4. **"67–76 salınımı"nın yarısı ölçüm gürültüsü.** `lr3` kolunda 28.000 bölümden sonraki 9 ölçümün standart sapması 3,1 puan; 240 bölümlük ölçümün kendi gürültüsü 2,1 puan (ölçüldü). Eğilim yok (eğim +0,06 puan / 4.000 bölüm, p = 0,88). `gerg` kolunda ise düşüş var (−1,6 puan / 4.000 bölüm, p = 0,03; 7 nokta).
5. **Daha uzun eğitim bugünkü yapıda desteklenmiyor.** `lr3` 28.000'den 60.000'e kadar düz. Uzatma kararı ancak yapı düzeltildikten sonra, önceden yazılmış bir kuralla verilmeli.
6. **`lr3` ile `gerg` karşılaştırması D62 hakkında hüküm vermez.** İki kol üç şeyde farklı: öğrenme hızı (1e-4 / 3e-4), D62, işçi sayısı (4 / 3) (koddan + config). İkisi de "geliştirme kanıtı"dır, makale sonucu değildir.
7. **Eğitim ayarları için 8 kollu tarama öneriyorum** (2⁴⁻¹ kesirli faktöriyel: hafıza türü, öğrenme hızı, hedef ağ hızı, güncelleme oranı). Her etki 4'e 4 kolla ölçülür; tek tek denemekten ucuz ve güçlü. ~29 saat.
8. **Tohum:** nihai yapı için en az 3, hedef 5 eğitim tohumu. Şu ana kadar tohumlar arası fark hiç ölçülmedi.
9. **Test örneklemi:** koşul başına 100 harita (576 × 100 = 57.600 bölüm, ~1 saat). Bu, 18 hücrenin her biri için "%80'in üstünde" iddiasını gerçek başarı ≥ %85 ise kanıtlamaya yeter; tek tek 432 koşul için yetmez.
10. **Ablasyon:** hepsi sıfırdan, yarı bütçeyle (45.000 bölüm), 2 tohumla; önce 5 "aile" kolu, sonra aile içi tekler. Tam bütçeli 3 tohumlu tekli ablasyon (864 kol-saat) takvime sığmıyor.
11. **Kritik yol:** altyapıyı dondur (25–26 Ara) → tarama (27 Ara) → yapı/ödül adayları (31 Ara) → **yapıyı dondur (3 Oca, en geç 6 Oca)** → 3 nihai tohum + test (6 Oca) → ablasyon (11–13 Oca) → tablolar (16 Oca) → yazım (30 Oca).
12. **Görev metnindeki bir bilgi yanlış:** proje bir git deposu (`.git` var, dal `stoch_barriers_environments`, son commit `984755c`, 19 değişmiş + 2 izlenmeyen dosya). Kod sürümü kaydı bunun üstüne kurulabilir.

---

## 1. Doğrulanan olgular

| # | Olgu | Kaynak | Güven |
|---|---|---|---|
| 1 | Eğitim haritası = `build_world("train", bölüm_no, 71001)`: her eğitim bölümü yeni harita | `experiments/pilot.py:377`, `runs/*/config.json` | koddan |
| 2 | İzleme doğrulaması = `build_world("val", 0..9, 71002)`: 26 koşulun hepsi **aynı 10 haritada**, ε = 0 | `pilot.py:331–332` | koddan |
| 3 | Müfredat (menzil) ve odak yalnız **eğitim** bölümlerinin sonucunu kullanır; doğrulama sonucu eğitime geri beslenmez | `pilot.py:310–319, 360–371` | koddan |
| 4 | Seçim = `val` bölümü, ana tohum 71003, ε = 0, 576 koşul × 3 harita; test = `bench`, 71004, ε = 0,05, **120 dakika** | `tools/egitim_sonrasi.py:7, 19–29` | koddan |
| 5 | 71003 ve 71004 şimdiye dek hiçbir betikte kullanılmadı | proje ve scratchpad içinde `grep` | ölçüldü |
| 6 | Sabah koşacak zincir: `gerg` bitince, biten kolların en iyi 3'er kaydı → seçim → test (71004) | `/private/tmp/claude-501/s/922264864103/scratchpad/zincir_d62.sh` | koddan |
| 7 | Hız: `lr3` 5.296 bölüm/sa (4 işçi), `gerg` 5.136 bölüm/sa (3 işçi), iki kol aynı anda | `egitim.log`, 23:30–23:34 satırları | ölçüldü |
| 8 | İki kol 90.000 bölüme değil **16 saat sınırına** takılarak bitecek (~83–85 bin bölüm) | `lr3` 11,72 sa'te 62.080 bölüm; `gerg` 10,68 sa'te 54.854 | tahmin |
| 9 | `lr3` ve `gerg` farkı: `lr` 1e-4 / 3e-4; `stretch_event` + `v3_stretch_frac` yalnız `gerg`'de; `workers` 4 / 3. İşçi sayısı tur büyüklüğünü ve güncelleme sırasını değiştirir | iki `config.json`; `pilot.py:358, 400` | koddan |
| 10 | Sürdürülen koşuda hafıza boş başlar; komut satırındaki işçi sayısı kayıtlı ayarı ezer | `pilot.py:271–273, 287` | koddan |
| 11 | Bölüm başına 19,4 ağ güncellemesi; bölüm başına ortalama 581 adım | `lr3/bolumler.csv` (1.212.866 güncelleme / 62.428 bölüm) | ölçüldü |
| 12 | 260 bölümlük bir doğrulama 125–170 işlemci-saniyesi (4 işçiyle ~40 sn) | `val.csv` `seconds` toplamı, son 3 ölçüm | ölçüldü |
| 13 | Test hızı: 11.520 bölüm 10,3 dakikada (10 işçi, boş makine; model `ana_v6g_sicak/val_0045009`) | `sonuclar/tablo_ana_v6g_pilot/tablo.md` | ölçüldü |
| 14 | `pilot.py` kod sürümünü kaydetmiyor; oysa `experiments/storage.py: code_version()` ve `environment_info()` hazır (yalnız `benchmark.py` ve `training.py` çağırıyor) | `grep` | koddan |
| 15 | `.git` var; HEAD `984755c` (23 Aralık), 19 değişmiş/sahnelenmiş + 2 izlenmeyen dosya; `runs/` git dışında | `git log`, `git status` (kilitsiz, salt okunur) | ölçüldü |
| 16 | `docs/3_YAPI_NASIL_ISLIYOR.md` ve `tools/sorun_izle.py` diskte yok (belge 2 "yazıldı" diyor) | `ls`, `find` | ölçüldü |
| 17 | Eğitim ana süreci 1,83 GB, işçi başına ~0,27 GB bellek (hafıza 300.000 geçiş doluyken) | `ps`, 23:35 | ölçüldü |
| 18 | Disk: 36 GB boş (%92 dolu) | `df` | ölçüldü |

---

## 2. Veri ayrımı ve sızıntı

### 2.1 Bugünkü durum

| Küme | Bölüm / ana tohum | Harita | Ne için | Durum |
|---|---|---|---|---|
| Eğitim | `train` / 71001 | bölüm no (her bölüm yeni) | öğrenme, müfredat, odak | kullanılıyor |
| İzleme | `val` / 71002 | 0–9, bütün koşullar aynı 10 harita | eğri, en iyi 3 kayıt ön elemesi | kullanılıyor |
| Seçim | `val` / 71003 | ortam başına ayrı, 0–2 | tek modelin seçimi | sabah ilk kez |
| Test | `bench` / 71004 | ortam başına ayrı, süre dolana kadar | tablo | sabah ilk kez |
| Teşhis | `val` / 71901 | betiğe göre değişir | elle ölçümler (menzil, yapısal analiz) | kullanıldı |

Tohum türetimi SHA-256("uav-world | ana tohum | bölüm | indeks") olduğu için farklı ana tohumların haritaları kesişmez (`simulation_core/worlds.py:73–78`).

### 2.2 Sızıntı denetimi

| Soru | Cevap | Güven |
|---|---|---|
| Doğrulama haritaları müfredata ya da odağa giriyor mu? | **Hayır.** İkisi de eğitim bölümlerinin başarısından besleniyor | koddan |
| Aynı 10 harita hem izleme hem seçim için mi? | Kısmen. Aynı 10 harita "en iyi 3 kayıt"ı belirliyor; son seçim ayrı haritalarda (71003). Ön eleme gürültülü (bkz. §5.1) ama yanlı değil | koddan |
| Tasarım kararları hangi veriye bakılarak veriliyor? | İzleme eğrisine (71002) ve teşhis haritalarına (71901). D61 ve D62 böyle eklendi. Bu olağan; **şartı**, seçim ve test haritalarına bakılmamasıdır | belge 2 |
| Test seti gerçekten "bir kez" mi kullanılacak? | **Hayır, bugünkü zincirle değil.** Zincir her eğitim bitişinde 71004'ü koşturuyor. Sabahki tablo okunup yapı değiştirilirse 71004 geliştirme verisi olur | koddan |
| Deneme sayısı sabit mi? | Hayır. Test 120 dakika koşuyor; tur sayısı makine yüküne bağlı. Turlar tam bittiği için koşullar arası yanlılık yok, ama sayı tekrarlanamaz | koddan |
| Seçim ile test aynı koşulda mı? | Hayır. Seçim ε = 0, test ε = 0,05. Küçük ama gereksiz bir uyumsuzluk | koddan |
| İzleme koşulları eğitim koşullarıyla aynı mı? | Evet (aynı 26 koşul). İzleme, eğitimde hiç görülmemiş koşul bileşimlerine genellemeyi ölçmüyor; onu yalnız 576 koşullu seçim/test ölçüyor | koddan |
| İzleme "ana ölçütü" test ana ölçütüyle aynı ağırlıkta mı? | Hayır. `temsil`'de 5 drone'lu koşullar 24'ün 12'si; 576 koşulda drone düzeyleri eşit. `lr3` için drone başarıları 94 / 82 / 53 (hata dökümü, 48–56 bin); izleme ağırlığıyla %70,5, eşit ağırlıkla %76,3 eder | tahmin |

### 2.3 Öneri: dört katmanlı ayrım

| Katman | Ana tohum | Kullanım kuralı |
|---|---|---|
| Eğitim | 71001 (geliştirme); nihai tohum *s* için 72000 + *s* | serbest |
| İzleme | 71002, haritalar ortam başına ayrı (testteki gibi) | serbest; eğriye bakılır |
| Geliştirme seçimi | 71003 | geliştirme kolları arasında kıyas; bakılır |
| Geliştirme testi | **71004** | "pilot tablo kapısı" (kullanıcının "%80–90 vermeden konferans koşusu yok" şartı). Bakılır; makale tablosuna girmez |
| Nihai seçim | **71006** (yeni) | yalnız dondurulmuş yapının kayıtları arasında seçim |
| **Nihai test** | **71005** (yeni, mühürlü) | dondurulmuş yapı, model başına **bir kez**; sonuç hiçbir kararı etkilemez |
| Teşhis | 71901, 71007 | elle ölçümler, §5'teki eğitimsiz ön deneyler |

Mühür: nihai test betiği (a) ön kayıt dosyasının özeti (SHA-256) koşu klasöründe yoksa çalışmaz, (b) çıktı klasörü varsa üstüne yazmaz, (c) her çağrıyı koşu defterine yazar.

### 2.4 Seçim kuralı önceden nasıl sabitlenir

Dondurma günü `docs/ekip/on_kayit.md` yazılır, SHA-256 özeti alınır, her nihai koşunun klasörüne kopyalanır. İçeriği:

1. Ana ölçüt: eşik 50 / 100 / 200 olan 432 koşulda başarı oranı (koşullar eşit ağırlıklı). Eşik 500 ayrı kontrol satırı.
2. Aday kayıtlar: bütçenin ikinci yarısındaki bütün `val_*.pt` kayıtları ("en iyi 3" ön elemesi yok; seçim ölçümü ucuz, bkz. §7.2).
3. Seçim ölçümü: 576 koşul × 6 harita, tohum 71006, ε = 0,05 (testle aynı).
4. Kazanan: ana ölçütü en yüksek kayıt. Eşitlikte en düşük hücresi (ground × eşik × drone) en yüksek olan; yine eşitse en geç kayıt.
5. Test: 576 koşul × 100 harita, tohum 71005, ε = 0,05, sabit tur.
6. İddiaların tanımı (§4.3) ve kullanılacak istatistik (§4.2).

---

## 3. Koşul tasarımındaki karışıklık

### 3.1 Bugünkü `temsil` kümesi (24 ana koşul)

Ölçüldü (`plan_olcum1.py`, `plan_tasarim.py`):

| Drone | Ortam | Koşul sayısı |
|---|---|---|
| 2 | duvarlı + yavaş bölgeli | 6 (hepsi) |
| 3 | duvarsız + yavaş bölgesiz | 6 (hepsi) |
| 5 | duvarlı + yavaş bölgesiz | 6 |
| 5 | duvarsız + yavaş bölgeli | 6 |

Yani drone sayısı ile ortam tümüyle iç içe: bu veriden "ortam etkisi" ile "drone etkisi" ayrılamaz. Başka dengesizlikler: çoklu ziyaret 7 kez 3 hedefle, 1 kez 10 hedefle; tek ziyaret tersine (7'ye 1). Dolayısıyla "hedef sayısı arttıkça başarı düşüyor" gözlemi de ziyaret türüyle karışık.

Nedeni `_temsil()` içindeki `envs[i % 4]` döngüsü: her (ground, eşik) bloğu tam 4 koşul ürettiği için ortam sırası drone sırasıyla kilitleniyor (`pilot.py:79–90`).

### 3.2 Öneri: `A72` (eğitim), `B72` (doğrulama), `C72` (yedek)

Kural (düz ifadeyle):

- 18 hücrenin (ground var/yok × eşik 50/100/200 × drone 2/3/5) her biri **dört ortamın dördünde** de yer alır: 72 koşul.
- Ziyaret türü = (duvar + yavaş bölge + ground) çift ise tek, tek ise çoklu. `B72`'de tersi.
- Hedef sayısı = (eşik sırası + drone sırası + ortama bağlı kayma) mod 3. `B72` ve `C72`'de bir ve iki basamak kaydırılmış.

Ölçüldü: üç kümede de bütün faktör çiftlerinde (ortam, duvar, yavaş bölge, ziyaret, ground, eşik, drone, hedef) hücre sayıları eşit (en büyük − en küçük = 0). Üç kümenin ortak koşulu yok. Her hücrede 4 koşul. Koşul listeleri: `docs/ekip/4_kosul_kumeleri.json`.

Tasarımın sınırı (dürüstçe): ziyaret türü, duvar × yavaş bölge × ground üçlü etkileşimiyle; hedef sayısı, eşik × drone × ortam etkileşiminin bir bileşeniyle örtüşür. Ana etkiler birbirinden temizdir; üçlü etkileşimler bu kümelerden okunamaz. Tam ayrım 576 koşullu testte vardır.

36 koşulluk yarı küme denendi; ziyaret türünde dengesiz çıktı (ölçüldü), önerilmiyor.

### 3.3 Neden eğitim ve doğrulama ayrı kümeler

`B72` eğitimde hiç görülmemiş koşul bileşimleridir. Böylece izleme eğrisi yalnız "yeni harita"ya değil "yeni koşul bileşimi"ne genellemeyi de gösterir; bugünkü izleme bunu göstermiyor (§2.2).

### 3.4 Maliyet

| Kalem | Bugün (`temsil`, 26) | Öneri | Güven |
|---|---|---|---|
| Koşul başına eğitim bölümü (90.000'de, eşit pay) | 3.460 | 1.250 | hesap |
| Hücre başına eğitim bölümü | 2–3 drone 3.460; 5 drone 6.920 | 5.000 (odak zor hücrelere kaydırır) | hesap |
| Doğrulama bölümü | 260 | 760 (`B72` + 4 kontrol, 10 harita) | hesap |
| Doğrulama süresi (4 işçi) | ~40 sn | ~2 dk | tahmin (ölçülen 0,63 sn/bölümden) |
| 90.000 bölümlük koşuya ek süre (23 doğrulama) | – | ~30 dk (+%3) | tahmin |
| Tek ölçümün gürültüsü (standart hata) | 2,1 puan | ~1,2 puan | tahmin |

**Risk:** müfredat seviyesi ve hafıza kotası koşul başına tutuluyor (`pilot.py:301–302`, `butceli.py:103`). 72 koşulda koşul başına bölüm üçte bire iner; müfredat yavaşlayabilir. 432 koşullu eski koşularda tam bu görüldü (belge 2: "koşul başına ~310 bölüm, 5 drone'lular menzil 0,51–0,63'te takılı"). Bu yüzden `A72` doğrudan benimsenmez, önce sınanır:

| Kol | Eğitim kümesi | Müfredat ve hafıza anahtarı |
|---|---|---|
| `k_temsil` (referans) | `temsil` 26 | koşul |
| `k_a72` | `A72` + 2 kontrol | koşul |
| `k_a72h` | `A72` + 2 kontrol | hücre (ground × eşik × drone) |

Üçü de 30.000 bölüm, aynı tohum; ölçüt 576 koşul × 3 harita (71003). Karar: `A72` kollarından biri referansın 3 puan altında değilse `A72` benimsenir (dengeli olan tercih edilir); ikisi de 3 puandan fazla gerideyse eğitim `temsil`'de kalır, **doğrulama yine `B72`'ye geçer** (doğrulama kümesinin dengeli olması eğitimden bağımsız bir kazanç). Maliyet: 18 kol-saat.

---

## 4. Tohum sayısı ve istatistik

### 4.1 Eğitim tohumu

- Şu ana kadar **tek tohum**; tohumlar arası fark hiç ölçülmedi. Bu, planın en büyük bilinmeyeni.
- Nihai yapı: **en az 3 tohum** (yol haritası ilke 4), hedef 5. Üç tohumla tohumlar arası %95 aralık çarpanı 4,30; beş tohumla 2,78. Üç tohumda aralık geniş çıkar; dürüst raporlama "her tohumun değeri + ortalama ± standart sapma" olur.
- Tohum her rastgeleliği değiştirir: ağ başlangıcı, keşif, hafıza örneklemesi (bugün böyle, `pilot.py:284–288, 378`) **ve eğitim haritaları** (öneri: tohum *s* → eğitim ana tohumu 72000 + *s*). İzleme, seçim ve test haritaları bütün tohumlarda aynı kalır.
- Geliştirme kararları yalnız tohum 0 ve 1 ile verilir. Tohum 2–4 yalnız dondurulmuş yapıyla koşulur.

### 4.2 Test örneklemi ve güven aralığı

**Birim.** Testte aynı ortamın koşulları aynı haritayı paylaşır (`tablo_kosusu.py: world_no`). Bağımsız birim bölüm değil (ortam, harita) kümesidir. Eski tablo verisinden (model `ana_v6g_sicak`, 576 koşul × 20 tur) hücre düzeyinde tasarım etkisi ortanca 0,97, en büyük 2,28 (ölçüldü). Bu eski düzende ortamlar aynı haritayı paylaşıyordu; yeni düzen için sayı kesin değil (tahmin). Hesaplarda **2,3** kullandım.

**Önerilen boyut:** 576 koşul × **100 harita** = 57.600 bölüm, sabit tur. Süre: ölçülen hızla ~52 dakika; iyi modelde bölümler uzayacağı için 50–80 dakika (tahmin). Hücre başına 2.400 bölüm, etkin ~1.040.

**Aralık:**

- Oranlar: (ortam, harita) kümeli bootstrap (2.000 yeniden örnekleme) ile %95 aralık. Tabloda ayrıca deneme sayısı. Bugünkü `half_width` normal yaklaşımı %0 ve %100 yakınında bozulur; onun yerine.
- İki model farkı (ablasyon): aynı haritalar, aynı keşif tohumu → eşli fark, küme bootstrap aralığı; ek olarak McNemar (`experiments/stats.py` içinde hazır).
- Çoklu karşılaştırma: ablasyon ailesinde yalnız ana ölçüt için Holm (`stats.py: holm` hazır). Hücre kırılımları betimseldir, p değeri verilmez.
- Tohumlar: her tohum ayrı satır; ortalama ± standart sapma. 3 tohumla tohumlar arası p değeri hesaplanmaz.

### 4.3 "%80'in üstünde" iddiası için gereken örneklem

Tek yanlı test (H0: başarı ≤ %80), güç %80; gereken **etkin** deneme sayısı (ölçüldü: hesap):

| Gerçek başarı | Tek iddia | 18 hücre birlikte (Bonferroni) | 432 koşul birlikte |
|---|---|---|---|
| %83 | 1.055 | 2.258 | 3.556 |
| %85 | 368 | 795 | 1.258 |
| %88 | 136 | 299 | 477 |
| %90 | 83 | 186 | 298 |

Wilson alt sınırının %80'i geçmesi için gereken gözlenen başarı: 100 denemede %88, 400'de %84, 1.000'de %82,5, 2.400'de %81,6.

Sonuç:

- 100 harita ile **18 hücrenin her biri** için iddia, gerçek başarı ≥ %85 ise kanıtlanabilir (etkin ~1.040 ≥ 795).
- Gerçek başarı %83 olan bir hücre 100 haritayla kanıtlanamaz; ~220 harita gerekir.
- **Tek tek 432 koşul** için iddia 100 denemeyle yapılamaz (koşul başına %88 gözlenmesi gerekir). Koşul düzeyi betimsel verilir: "≥ %90 kaç koşul, %80–90 kaç koşul, < %80 kaç koşul".

**"Tüm durumlar" ne demek, önceden yazılmalı (kullanıcı kararı, K2).** Önerim: iddia birimi (a) 18 hücre ve (b) altı faktörün 17 düzeyi (4 ortam, 2 ziyaret, 2 ground, 3 eşik, 3 drone, 3 hedef). Koşul düzeyi dağılım olarak raporlanır.

---

## 5. Eğitim bütçesi ve kararlılık

### 5.1 Salınım ne kadar gerçek

Kayıtlı `val.csv`'den (ana ölçüt, 240 bölüm, ε = 0; 28.000. bölümden sonraki ölçümler; `plan_olcum2.py`):

| | `lr3` (9 ölçüm) | `gerg` (7 ölçüm) |
|---|---|---|
| Ortalama | %70,0 | %69,2 |
| En düşük – en yüksek | 64,2 – 74,2 | 61,7 – 75,0 |
| Ölçümler arası standart sapma | 3,1 puan | 4,4 puan |
| Yalnız örnekleme gürültüsünden beklenen | 2,1 puan | 2,3 puan |
| Gerçek değişim (kalan) | ~2,3 puan | ~3,7 puan |
| Plato içi eğim (4.000 bölüm başına) | +0,06 puan, p = 0,88 | −1,64 puan, p = 0,03 |
| Aynı (koşul, harita) çiftinde ardışık ölçümde sonuç değişimi | %15,4 | %22,5 |

Okuma:

- `lr3`: 64–74 bandının yaklaşık yarısı 240 bölümlük ölçümün gürültüsü. Gerçek kayıt-kayıt oynama ~2 puan. Yükseliş de düşüş de yok: **plato**.
- `gerg`: son dört ölçümde düşüş var ve gürültüyle açıklanması zor. Yedi nokta; kesin hüküm değil. Nedeni D62 mi, 3e-4 öğrenme hızı mı, bu veriden ayrılamaz (§1, olgu 9).
- "Beklenen gürültü" hesabı her bölümü bağımsız sayar; aynı 10 harita tekrar kullanıldığı için kaba bir alt sınırdır.

### 5.2 Hangi ayar, hangi ucuz ön deney

| Aday | Bugünkü değer | Veri ne diyor | Ön deney |
|---|---|---|---|
| Daha uzun eğitim | 90.000 bölüm, 16 sa tavan | `lr3` 28–60 bin arası düz. Bugünkü yapıda destek yok | E5: karar kuralı, aşağıda |
| Öğrenme hızı | 3e-4 → 3e-5 ya da 1e-4 → 3e-5 | 28.000'de `lr3` %72, `s_tam` %63 (+9,6 ± 4,7; belge 2). Tek tohum, 20.108'den dallanmış | E1, B faktörü |
| Hedef ağ hızı (tau) | 0,005; yarılanma ~139 güncelleme ≈ 7 bölüm | Hiç sınanmadı. Belge 2'de durum değerinin iki ölçüm arasında −1,5'ten +1,8'e kaydığı ölçülmüş | E1, C faktörü |
| Hafıza türü | grup kotalı rezervuar, 300.000 | Zor dört koşul bölümlerin %29'u, öğrenme örneklerinin %15'i; hafızanın ortanca yaşı 19.615 bölüm (`yapi_kontrolu_24aralik.md` §3) | E1, A faktörü |
| Güncelleme oranı | 8 yeni geçişe 1 güncelleme (64'lük) | Hiç sınanmadı | E1, D faktörü |
| Hafıza boyutu | 300.000 | Düz FIFO'da 300.000 geçiş ≈ son 1.900 bölüm (155 geçiş/bölüm) | E2, E1'den sonra |

### 5.3 E0 — eğitimsiz ön deneyler (25 Aralık, zincir bittikten sonra, toplam ~2,5 saat)

| Ad | Ne yapılır | Ne ölçülür | Karar |
|---|---|---|---|
| `e0_salinim` | `lr3` ve `gerg`'in 28.000 sonrası kayıtları (şu an 9 + 7; koşular bitince ~30), `temsil` × 40 harita, tohum 71007, ε = 0. Mevcut araçla, kod değişmeden: `tools/tablo_kosusu.py --model … --set temsil --rounds 40 --split val --master 71007 --eps 0.0`. Kayıt başına 1.040 bölüm, ~1 dk | Kayıtlar arası gerçek standart sapma (gürültü ~1 puana iner); `gerg` düşüşü | Gerçek oynama ≤ 1,5 puan ve eğilim yoksa: kararlılık sorunu yok, sorun plato. `gerg` düşüşü doğrulanırsa: 3e-4 + D62 birleşimi nihai adaylardan çıkar |
| `e0_tekrar` | Aynı ayar + aynı tohumla iki duman koşusu (64 bölüm, 2 doğrulama, geçici klasörde) | `bolumler.csv` (süre sütunu hariç) ve ağırlık özeti birebir aynı mı | Aynı değilse: nihai koşulardan önce neden bulunur; "bitler düzeyinde tekrarlanır" cümlesi makaleye yazılmaz |
| `e0_test_tekrar` | Aynı model, aynı tohum, 1 tur test iki kez | `tablo.csv` birebir aynı mı | Aynı değilse test betiği düzeltilir |
| `e0_sutun` | Eğitilmiş modelde aday sütun gruplarını (D43 bağ, D49 ekip, D58 gergin bağ) tek tek sıfırlayıp ya da karıştırıp ölçmek; `temsil` × 20 harita, 71007 | Başarı farkı, seçilen eylemin değişme oranı | Fark < 1 puan ve eylem değişimi < %2: "ağ bu sütunu kullanmıyor" adayı; bir eğitim koluyla doğrulanır, doğrulanırsa **dondurmadan önce** çıkarılır (kullanıcı ilkesi: gözlem veri yığını olmasın) |

### 5.4 E1 — eğitim ayarı taraması (2⁴⁻¹ kesirli faktöriyel)

Yapı: bugünkü `s_tam` (D62 yok), `temsil` kümesi, tohum 0, **sıfırdan**, odak baştan açık, 30.000 bölüm, süre tavanı yok, 4 işçi sabit.

| Faktör | − | + |
|---|---|---|
| A hafıza | grup kotalı rezervuar (bugünkü) | düz FIFO (`ReplayBuffer`, kodda hazır) |
| B öğrenme hızı | 3e-4 → 3e-5 | 1e-4 → 3e-5 |
| C tau | 0,005 | 0,0005 |
| D güncelleme (= A·B·C) | 8 geçişe 1 | 4 geçişe 1 |

| Kol | A | B | C | D | Süre (tahmin) |
|---|---|---|---|---|---|
| `e1_1` | − | − | − | − | 6 sa |
| `e1_2` | + | − | − | + | 8,5 sa |
| `e1_3` | − | + | − | + | 8,5 sa |
| `e1_4` | + | + | − | − | 6 sa |
| `e1_5` | − | − | + | + | 8,5 sa |
| `e1_6` | + | − | + | − | 6 sa |
| `e1_7` | − | + | + | − | 6 sa |
| `e1_8` | + | + | + | + | 8,5 sa |

Sıra (iki kol yan yana): (1, 4) → (6, 7) → (2, 3) → (5, 8); toplam ~29 saat, 58 kol-saat. `e1_1` aynı zamanda "bugünkü ayarın temiz, sıfırdan referansı"dır.

Neden böyle: her faktörün etkisi 4 kola 4 kol ile ölçülür. Aynı gücü tek tek denemeyle almak 16 kol ister. Bedeli: iki faktörlü etkileşimler çiftler hâlinde örtüşür (çözünürlük IV); ana etkiler temizdir.

Ölçüt (her kol için aynı, kod değişmeden): son 3 kayıt (24, 28, 30 bin), 576 koşul × 3 harita, tohum 71003, ε = 0,05; ana ölçüt ortalaması. İkincil: ground var × 5 drone × eşik 50/100 başarısı ve bu koşulların ulaştığı müfredat menzili.

Karar kuralı (önceden yazılı): bir faktörün "+" düzeyi, ana etkisi ≥ +3 puan **ve** ikincil ölçütte ≥ 0 ise benimsenir. |etki| < 3 puan ise bugünkü (ucuz) düzey kalır. 3 puan eşiği bir seçimdir; tohumlar arası fark ölçülünce (§8, `s_ref_s1`) yeniden değerlendirilir. D+ kazanırsa koşu süreleri ~%40 uzar (tahmin); takvim buna göre güncellenir.

### 5.5 E2 ve E5

- **E2 (hafıza takibi, 2 kol × 30.000):** E1'in kazanan ayarıyla (a) kapasite 600.000 (kol başına bellek ~3,6 GB, tahmin), (b) grup içi FIFO (yakın dönem, eşit pay). Yalnız A+ kazanırsa koşulur.
- **E5 (uzatma kuralı):** karar nihai koşulardan **önce**, dondurma öncesi 60.000 bölümlük `d_*` kollarından verilir (ε ve öğrenme hızı takvimleri toplam bölüme bağlı olduğu için koşu sonradan uzatılamaz, baştan koşmak gerekir). Kazanan adayın iki tohumunda, bütçenin son %30'undaki (42–60 bin) doğrulama ölçümlerine doğru uydurulur. Eğim > +0,5 puan / 10.000 bölüm ve %95 aralığı sıfırı dışlıyorsa nihai bütçe 135.000 olur; değilse 90.000 kalır. Karar dondurma günü bir kez verilir. 135.000 seçilirse nihai koşu 18 yerine ~27 saat, ablasyon bütçesi 45.000 yerine 67.500 bölüm olur; 1. kademe ~200'den ~300 kol-saate çıkar ve 2. kademe düşer.

### 5.6 Doğrulama setini büyütme

| Seçenek | Bölüm / ölçüm | Standart hata (tahmin) | Süre / ölçüm (4 işçi, tahmin) |
|---|---|---|---|
| Bugün: 26 koşul × 10 harita | 260 | 2,1 puan | ~40 sn |
| `B72` + 4 kontrol × 10 harita | 760 | ~1,2 puan | ~2 dk |
| `B72` + 4 kontrol × 20 harita | 1.520 | ~0,85 puan | ~4 dk |

Önerim ortadaki. Haritalar ortam başına ayrı seçilirse küme sayısı 10'dan 40'a çıkar; iki kol arasındaki eşli farkın belirsizliği de daha doğru hesaplanır. Asıl seçim zaten 576 koşulda ayrıca yapıldığı için 20 haritaya gerek yok.

---

## 6. Ablasyon planı

### 6.1 İlkeler

1. **Hepsi sıfırdan.** Belge 2'nin kendi dersi: sıcak başlangıç karıştırıcı (24 Aralık 11:35).
2. **Nihai yapıdan tek şey çıkarılır** (çıkarmalı ablasyon). Soru "bu parça nihai sistemde gerekli mi"dir.
3. **Eşit bütçe:** 45.000 bölüm (yarı bütçe, ~9 sa), 2 tohum. Aynı bütçede koşan ayrı bir referans kolu vardır (takvimler toplam bölüme bağlı olduğu için 90.000'lik koşunun ilk yarısı referans sayılamaz).
4. **Önce aile, sonra tek.** Beş aile kolu önce koşar. Aile etkisi ≥ 3 puan ve eşli aralığı sıfırı dışlıyorsa içindeki tekler koşar; değilse aile "katkısı gösterilemedi" diye raporlanır.
5. Her kol aynı seçim kuralıyla (son 6 kayıt, 576 × 3 harita, 71006) kendi kaydını seçer; nihai test haritalarında 576 × 30 harita ile ölçülür.
6. **Kişiye yazılan cezalar (D55, D56) koşulmaz**; D50 nihai yapıda kapalı olduğu için ablasyonu yok.

### 6.2 Kollar

| Kademe | Kol | Kapatılan | Bayrak | Tohum |
|---|---|---|---|---|
| 1 | `a_ref` | – (nihai yapı, 45.000) | – | 0, 1 |
| 1 | `a_aile_zaman` | D42 + D59 | `event_stagger=False`, `event_risk_steps=0`, `event_risk_repeat=10` | 0, 1 |
| 1 | `a_aile_bilgi` | D43 + D49 + D58 | `cand_links`, `cand_team`, `cand_tension` = False | 0, 1 |
| 1 | `a_aile_eylem` | D52 + D53 + D54 | `relay_hold=0`, `relay_tight=0`, `home_action=False` | 0, 1 |
| 1 | `a_aile_odul` | D41 + (nihai yapıya giren germe/lider cezası) | `v3_disc_scaled=False`, ilgili ceza 0 | 0, 1 |
| 1 | `a_d61` | D61 odak | `focus=0` | 0, 1 |
| 1 | `a_d36` | D36 olay bazlı karar | `event_decisions=False` (D42, D59, germe olayı da kapanır) | 0 (30.000) |
| 1 | `a_d41` | D41 | `v3_disc_scaled=False` | 0, 1 |
| 1 | `a_d43` | D43 | `cand_links=False` | 0, 1 |
| 1 | `a_d49` | D49 | `cand_team=False` | 0, 1 |
| 1 | `a_d58` | D58 | `cand_tension=False` | 0, 1 |
| 2 | `a_d42` | D42 | `event_stagger=False` | 0, 1 |
| 2 | `a_d59` | D59 | `event_risk_steps=0`, `event_risk_repeat=10` | 0, 1 |
| 2 | `a_d5254` | D52 + D54 | `relay_hold=0`, `relay_tight=0` | 0, 1 |
| 2 | `a_d53` | D53 | `home_action=False` | 0, 1 |
| 2 | `a_d62` / `a_yeni` | D62 ya da yeni ortak ceza (nihai yapıdaysa) | ilgili ceza 0, olay kapalı | 0, 1 |

`a_d36` notu: her adımda karar, eğitimsiz ağda adım başına ~4 kat yavaş ölçülmüş (0,31 ms'ye karşı 1,22 ms; belge 2) ve bölüm başına geçiş sayısı çok artar. Tek tohum, 30.000 bölüm, ~20 saat (tahmin). Eşit bölümde bu kol çok daha fazla güncelleme alır; tabloda dipnot olur.

### 6.3 Makine saati

| Paket | Kol | Kol-saat | Sığar mı |
|---|---|---|---|
| 1. kademe | 21 (20 × 9 sa + `a_d36` 20 sa) | ~200 | Evet (5–11 Ocak) |
| 2. kademe | 10 × 9 sa | 90 | Evet, yedek süreyle (11–13 Ocak) |
| 1. + 2. kademe için 3. tohum | 15 × 9 sa | 135 | Yalnız geliştirme erken biterse |
| **Tam bütçe (90.000), 3 tohum, 16 kol** | 48 × 18 sa | **864** | **Hayır** (tek başına 18 gün kesintisiz) |
| D54'ü D52'den, D62 cezasını D62 olayından ayırmak | 4 × 9 sa | 36 | Sığmayabilir; ertelenir |
| D37, D38, D39, D44/D46, D45, D47 (istenen listede yok; `v6_*` varyantları hazır) | 12 × 9 sa | 108 | Hayır; teze kalır |

---

## 7. Protokol

### 7.1 Erken durdurma

- **Nihai koşular:** erken durdurma yok. Bütçe bölüm sayısıyla sabit; süre tavanı yalnız güvenlik içindir (40 sa) ve devreye girerse koşu geçersiz sayılır.
- **Geliştirme kolları** (yalnız makine saati kurtarmak için, önceden yazılı): 12.000 ve 16.000 bölüm doğrulamalarının ikisinde de ana ölçüt < %50 ise (bugünkü ayar 12.000'de %65) ya da kayıp sayısal olarak bozulduysa kol kesilir ve "kesildi" diye deftere yazılır.
- Kesinti (uyku, çökme): bugünkü kodda sürdürme hafızayı boşaltır (olgu 10); kesilen nihai koşu baştan koşulur. Hafızanın durdurmada diske yazılması eklenirse bu kural gevşetilebilir (kol başına ~2 GB disk; 36 GB boş).

### 7.2 Model seçimi

- Aday: bütçenin ikinci yarısındaki bütün kayıtlar (90.000'de 12 kayıt).
- Ölçüm: 576 × 6 harita = 3.456 bölüm/kayıt, ~3–5 dk (tahmin, ölçülen test hızından); 12 kayıt ~45 dk.
- Kural §2.4'teki gibi. "En iyi 3" ön elemesi kalkar: 240 bölümlük izleme, gerçek farkı ~2 puan olan kayıtları ayıramaz (§5.1).
- Her kol kendi kaydını seçer ve **her kol** test edilir. Bugünkü `egitim_sonrasi.py` bütün kollar arasından tek model seçip yalnız onu test ediyor; ablasyon için bu yetmez.

### 7.3 Adlandırma ve defter

`<kampanya>_<içerik>_<bütçe>k_s<tohum>`; örnek: `e1_4_30k_s0`, `ana_F1_90k_s2`, `a_d49_45k_s1`.

`docs/ekip/kosu_defteri.csv` (yalnız eklenir, satır silinmez): ad, başlangıç, bitiş, amaç, varyant, tohum, eğitim/izleme tohumu, bütçe, işçi, kod özeti, ayar özeti, durum (bitti / kesildi / geçersiz), çıktı yolu, not. Kesilen ve başarısız kollar da defterde kalır; makalede "kaç kol koşuldu" sorusunun cevabı buradan çıkar.

### 7.4 Ayar dondurma

- Koşu, bir tanım dosyasından `runs/<ad>/config.json` yazılarak başlar (eğitici zaten var olan `config.json`'ı esas alıyor, `pilot.py:270–273`). Klasör varsa başlatıcı durur.
- `config.json`'ın SHA-256 özeti deftere yazılır. Komut satırı kayıtlı ayarı ezemez (bugün `workers` eziyor).
- Bütçe yalnız bölüm sayısıdır. ε ve öğrenme hızı takvimleri toplam bölüme bağlı kaldığı sürece süre tavanı koşunun içeriğini değiştirir (bugün iki kolda olan bu).
- İşçi sayısı ayarın parçasıdır (sonucu değiştirir); bütün karşılaştırmalı kollarda 4.

### 7.5 Kod sürümü

Proje bir git deposu (olgu 15). Öneri, kolaydan sağlama:

1. Her kampanyadan önce commit + etiket (`kosu-e1`, `kosu-nihai`). Commit ve push yalnız kullanıcı isteyince yapılır; karar K3.
2. Başlatıcı her koşuya `kod.json` yazar: `code_version()` (commit, kirli dosyalar, özet), `environment_info()` (Python 3.13.13, torch 2.14.1, numpy 2.5.4, makine), ayrıca `algorithms/`, `experiments/`, `simulation_core/`, `tools/`, `train_pilot.py` dosyalarının tek tek SHA-256 özeti. İşlevler `experiments/storage.py`'de hazır.
3. Nihai koşularda kaynak kodun sıkıştırılmış kopyası koşu klasörüne konur (git olmasa da yeter; birkaç yüz KB).
4. **Koşan kodu geliştirmeden ayırmak:** kampanya, etiketli bir çalışma kopyasından (`git worktree`; `Simulation.worktrees/` zaten kullanılıyor) başlatılır, `--runs-dir` ana `runs/` klasörünü gösterir. Bugün 17 saatlik koşu sürerken ana klasörde yapılan her değişiklik, koşu sonrası zincirin kullanacağı kodu değiştiriyor; bu turda dosyalara dokunulamamasının nedeni bu.

### 7.6 Yeniden üretilebilirlik denetimi

| Denetim | Ne zaman | Geçme ölçütü |
|---|---|---|
| `e0_tekrar` (eğitim iki kez) | 25 Ara | satırlar ve ağırlık özeti birebir aynı |
| `e0_test_tekrar` (test iki kez) | 25 Ara | `tablo.csv` birebir aynı |
| Harita ayrıklığı | dondurma günü | 71001, 72000–72004, 71002, 71003, 71004, 71005, 71006 arasında ortak `world_hash` yok (her birinden 1.000 harita) |
| Ayar özeti | her başlatmada | `config.json` özeti defterdekiyle aynı |
| Kod özeti | her başlatmada ve her testte | `kod.json` özeti kampanya etiketiyle aynı; değilse test çalışmaz |
| Nihai test mührü | test öncesi | ön kayıt özeti var, çıktı klasörü yok |
| Bağımsız yeniden koşu | 11–13 Ocak, yedek sürede | `ana_F1_90k_s0` ikinci kez koşulur; birebir aynı değilse "istatistiksel olarak aynı" cümlesine geçilir |

### 7.7 Raporlama düzeltmeleri (test tablosu)

- `tablo.md`'deki "Ödül ort." sütunu eğitilen v3 ödülü değil, `run_episode` içindeki eski v2 ödülü (`experiments/episode.py:162`; `yapi_kontrolu_24aralik.md` §7 de aynı şeyi söylüyor). Sütun ya kaldırılır ya da v3'ten hesaplanır.
- Verimlilik: başarılı bölümlerde süre kullanımı (adım / sınır) var; yanına toplam yol ve bölüm başına görev değişimi eklenmeli (ikisi de `run_episode` satırında hazır: `path_total`, `decision_changes`).

---

## 8. Koşu tablosu

Süreler iki kol yan yana koşarken, ölçülen 5.100–5.600 bölüm/sa hızdan: 30.000 ≈ 6 sa, 45.000 ≈ 9 sa, 60.000 ≈ 12 sa, 90.000 ≈ 18 sa (pay dahil; tahmin). Çıktı sütununda `runs/<ad>/` her koşuda vardır; ayrıca yazılan dosya belirtilir.

| Ad | Varyant / değişiklik | Tohum | Bütçe | Amaç | Çıktı |
|---|---|---|---|---|---|
| `sifir_s_tam_lr3` | `s_tam`, lr 1e-4, 20.108'den dal | 0 | 16 sa (≈85 bin) | koşuyor; geliştirme kanıtı | `sonuclar/tablo_sifir/` |
| `sifir_s_tam_gerg` | `s_tam_gerg`, lr 3e-4, 3 işçi, 20.108'den dal | 0 | 16 sa (≈83 bin) | koşuyor; geliştirme kanıtı | `sonuclar/tablo_sifir/` |
| `e0_salinim` | eğitim yok; ~30 kayıt × 1.040 bölüm | – | ~30 dk | salınım gerçek mi | `sonuclar/e0_salinim/` |
| `e0_tekrar` | eğitim iki kez, 64 bölüm | 0 | ~10 dk | tekrarlanabilirlik | `sonuclar/e0_tekrar/` |
| `e0_test_tekrar` | test iki kez, 1 tur | – | ~5 dk | tekrarlanabilirlik | `sonuclar/e0_tekrar/` |
| `e0_sutun` | eğitim yok; sütun sıfırlama | – | ~30 dk | gözlem işe yarıyor mu | `sonuclar/e0_sutun/` |
| `e0_marj` | eğitim yok; karar marjı ölçümü (ödül raporu Ö2) | – | ~30 dk | değişim maliyeti Q hatasının altında mı | `sonuclar/e0_marj/` |
| `e1_1` … `e1_8` | §5.4 tablosu | 0 | 30k | eğitim ayarı taraması | `sonuclar/e1/<kol>/`, `sonuclar/e1/etkiler.md` |
| `e2_kap600`, `e2_grupfifo` | E1 kazananı + hafıza | 0 | 30k | hafıza takibi (koşullu) | `sonuclar/e2/` |
| `s_ref_30k_s1` | E1 kazananı, yapı değişmeden | 1 | 30k | tohumlar arası fark | `sonuclar/s/` |
| `k_temsil`, `k_a72`, `k_a72h` | §3.4 | 0 | 30k | dengeli eğitim kümesi zarar veriyor mu | `sonuclar/k/` |
| `y_d62` | referans + D62 (bugünkü hâli), sıfırdan | 0 | 30k | D62'nin temiz ölçümü (ödül raporu Ö4, "bugünkü" kolu) | `sonuclar/y/` |
| `y_o4_rekor` | D62 "yeni rekor" biçimi (ödül raporu Ö4) | 0 | 30k | germe cezasında tekrar ödemeyi kaldırmak | `sonuclar/y/` |
| `y_o4_depozito` | rekor + depozito: kullanıcının "0,97 üstünde lider" fikrinin **ortak** ve güvenli hâli (Ö4) | 0 | 30k | yeni ödül fikri | `sonuclar/y/` |
| `y_o7_adim` | kalan adıma göre **iadeli** potansiyel (Ö7); iadesiz hâli ödül raporunun "dokunma" listesinde | 0 | 30k | eşik 50'de geç uyarı | `sonuclar/y/` |
| `y_o3` | çoklu ziyaret düzeltmeleri (Ö3) | 0 | 30k | hata düzeltmesinin etkisi | `sonuclar/y/` |
| `y_o5b` | hızlı geri dönüşe 3 kat değişim maliyeti (Ö5b) | 0 | 30k | sık görev değişimi | `sonuclar/y/` |
| `y_o5a` | değişim maliyetinin ortak yazımı (Ö5a); **kullanıcı onayı gerekir** | 0 | 30k | ortak ödül ilkesine uyum | `sonuclar/y/` |
| `y_duzeltme` | `yapi_kontrolu_24aralik.md` §6'daki küçük düzeltmeler (röle bandı, "aynı kal" varış noktası, röle adayı yönü) | 0 | 30k | hata düzeltmelerinin etkisi | `sonuclar/y/` |
| `y_tam15` | D57: eğitimin %15'i tam menzilde | 0 | 30k | gerçek menzil 0,65–0,85'te takılı | `sonuclar/y/` |
| `d_ref`, `d_c1`, `d_c2` | referans ve en iyi iki birleşik aday | 0, 1 | 60k | dondurma öncesi doğrulama | `sonuclar/d/`, geliştirme testi 71004 |
| `ana_F1_90k_s0` … `s2` | dondurulmuş nihai yapı | 0, 1, 2 | 90k | **makale ana tablosu** | `sonuclar/nihai/s<t>/secim.json`, `…/test/tablo.csv` |
| `ana_F1_90k_s3`, `s4` | aynı | 3, 4 | 90k | 5 tohum (süre kalırsa) | aynı |
| `a_*_45k_s0/s1` | §6.2 | 0, 1 | 45k | ablasyon tablosu | `sonuclar/ablasyon/<kol>/` |
| `ana_F1_90k_s0_tekrar` | `s0` ile aynı | 0 | 90k | bağımsız yeniden koşu (yedek sürede) | `sonuclar/nihai/tekrar/` |

Y kollarının ödül ayrıntısı `docs/ekip/3_ODUL_ANALIZI.md` §4–§7'dedir; adlar oradaki Ö numaralarıyla eşlendi. Ölçek analizi raporundan gelecek adaylar aynı kurala girer ve Y listesine eklenir (her ek kol 6 kol-saat). Bu plan onlara **yer ve kural** ayırır: her aday tek değişikliktir, sıfırdan koşar, aynı referansla ve aynı ölçütle kıyaslanır. İki ödül fikri o raporda "yapılmasın" diye işaretli olduğu için kol açılmadı: kalan adıma göre iadesiz ceza bölgesi ve 0,97 üstünde her bırakmaya ceza.

Y kolları için karar kuralı: aday, referansı ana ölçütte ≥ 3 puan geçerse ya da ana ölçütte geride kalmadan zor hücrelerde (ground var × 5 drone × eşik 50/100) ≥ 10 puan kazandırırsa `d_c1` / `d_c2` birleşimine girer. Girmeyenler defterde "denendi, etkisi gösterilemedi" diye kalır.

---

## 9. Makine saati bütçesi

| Kampanya | Kol | Kol-saat |
|---|---|---|
| E1 tarama | 8 | 58 |
| E2 hafıza takibi (koşullu) | 2 | 12 |
| S tohum farkı + K eğitim kümesi | 4 | 24 |
| Y yapı/ödül adayları | 9 | 54 |
| D dondurma öncesi doğrulama | 6 | 72 |
| **Geliştirme toplamı** | 29 | **220** |
| Nihai, 3 tohum | 3 | 54 |
| Ablasyon 1. kademe | 21 | ~200 |
| **Zorunlu toplam** | 53 | **~474** |
| Ablasyon 2. kademe | 10 | 90 |
| Nihai tohum 4 ve 5 | 2 | 36 |
| Bağımsız yeniden koşu | 1 | 18 |
| **Hepsi** | 66 | **~618** |

İki kol yan yana: zorunlu toplam 237 saat = 9,9 gün kesintisiz; %75 kullanımda ~13 gün. Hepsi: 309 saat = 12,9 gün kesintisiz; %75 kullanımda ~17 gün. Pencere 25 Aralık akşamı – 14 Ocak = 20 gün. Zorunlu paket ~7 gün payla sığar; hepsi ancak karar noktalarında bekleme olmazsa sığar.

Seçim ve test işleri 10 çekirdeğin hepsini kullanır; eğitim kollarıyla aynı anda koşarsa ikisi de yavaşlar (bugün ölçüldü: teşhis sırasında `lr3` 5.300'den 3.700 bölüm/sa'e indi, `yapi_kontrolu_24aralik.md` §9). Bu yüzden turlar arasına günde 1–2 saatlik "ölçüm penceresi" konur.

Bellek: iki kol ≈ 2 × (1,8 + 4 × 0,27) ≈ 5,8 GB (ölçüldü). 600.000'lik hafıza kolu ~+1,8 GB (tahmin). Üçüncü bir kol önerilmiyor.

---

## 10. Takvim

### 10.1 Gün gün (ilk iki hafta), sonra hafta hafta

| Tarih | Makine | İnsan / kod | Karar |
|---|---|---|---|
| 25 Ara Cum sabah | `lr3` ~03:50, `gerg` ~04:50 biter (tahmin); seçim + test (71004) ~07:15 | Geliştirme testi tablosu okunur | **K1**, **K2**, **K3** |
| 25 Ara Cum gün | E0 ölçümleri (~2,5 sa) | Altyapı (§10.3); testler; etiketli çalışma kopyası | |
| 25 Ara Cum akşam | E1 tur 1: `e1_1`, `e1_4` | | |
| 26 Ara Cmt | E1 tur 2: `e1_6`, `e1_7`; tur 3: `e1_2`, `e1_3` | Dengeli küme ve doğrulama kodu | |
| 27 Ara Paz | E1 tur 4: `e1_5`, `e1_8`; akşam ölçüm ve etki tablosu | | **K4** |
| 28 Ara Pzt | `s_ref_30k_s1` + `k_temsil`; `k_a72` + `k_a72h`; E2 (koşullu) | Y kollarının kodu (ödül ve ölçek raporlarına göre) | |
| 29 Ara Sal | Y tur 1–3: `y_d62`, `y_o4_rekor`, `y_o4_depozito`, `y_o7_adim`, `y_o3`, `y_duzeltme` | | |
| 30 Ara Çar | Y tur 4–5: `y_tam15`, `y_o5b`, `y_o5a` (onaylıysa); öğleden sonra ölçüm | Birleşik adaylar `c1`, `c2` tanımlanır | **K5a** |
| 30 Ara akşam – 1 Oca Cum | D: `d_ref` s0+s1 (12 sa), `d_c1` s0+s1, `d_c2` s0+s1 | Ön kayıt taslağı | |
| 2 Oca Cmt | Ölçüm; en iyi aday geliştirme testinde (71004) | Kapı: pilot tablo her alanda ≥ %80 mi; E5 bütçe kuralı uygulanır | **K5b**, **K6** |
| 3 Oca Paz | (boş / yedek) | **DONDURMA**: ön kayıt imzalanır, etiket `kosu-nihai` | |
| 4 Oca Pzt | `ana_F1_90k_s0`, `s1` | Yöntem bölümü yazımı başlar | |
| 5 Oca Sal | `ana_F1_90k_s2` + `a_ref` s0 → s1 | Seçim ve test betiğinin provası (geliştirme tohumlarında) | |
| 6 Oca Çar | Nihai seçim + **nihai test** (s0, s1, s2); ablasyon başlar | Ana tablo taslağı | **en geç dondurma günü** |
| 6–11 Oca | Ablasyon 1. kademe (kalan 19 kol, ~91 saat) | Tablo ve şekil betikleri | |
| 11–13 Oca | Ablasyon 2. kademe; tohum 3–4; yeniden koşu (süre yettiği kadar, bu sırayla) | | **K7** (aile sonuçlarına göre tekler) |
| 14–16 Oca | Ablasyon testleri; tablolar, şekiller | Sonuç bölümü | **K8** |
| 17–24 Oca | Yedek: tekrar gereken koşular | Elicit → Paper Orchestra; tam taslak | |
| 25–29 Oca | – | Turnitin, Deep Review, düzeltme | |
| 30 Oca Cmt | – | **Gönderim** (son tarih 31 Ocak Pazar) | |

### 10.2 Kritik yol

Altyapı (25–26 Ara) → E1 (27 Ara) → Y (30 Ara) → D (2 Oca) → **dondurma (3 Oca; en geç 6 Oca)** → nihai 3 tohum (5 Oca) → nihai test (6 Oca) → ablasyon 1. kademe (11 Oca) → tablolar (16 Oca) → yazım (29 Oca) → gönderim (30 Oca).

Pay: dondurmada 3 gün, ablasyonda 4 gün, yazımda ~7 gün. Dondurma 6 Ocak'ı aşarsa önce ablasyon 2. kademesi, sonra tohum 4–5, sonra ablasyonun ikinci tohumu düşer; nihai 3 tohum ve aile ablasyonları düşmez.

### 10.3 Altyapı işleri (kod rolü; sabahki zincir bittikten **sonra**)

| # | İş | Neden |
|---|---|---|
| 1 | Başlatıcı: tanımdan `config.json`, `kod.json`, defter satırı; klasör varsa durur | dondurma, sürüm kaydı |
| 2 | Eğitici: bütçe yalnız bölüm; işçi sayısı ayardan; sürdürme deftere yazılır | iki kolun bugünkü farkı |
| 3 | Eğitici: hafıza türü anahtarı (rezervuar / düz FIFO / grup içi FIFO), kapasite ayarı | E1, E2 |
| 4 | Eğitici: ayrı doğrulama kümesi, ortam başına ayrı harita; `A72`, `B72` kümelerinin tanımı | §3 |
| 5 | Seçim + test betiği: bütün kayıtlar, sabit tur, kol başına test, 71005 mührü, ε uyumu | §2, §7.2 |
| 6 | İstatistik betiği: küme bootstrap, eşli fark, Holm, tohum özeti | §4.2 |
| 7 | Test tablosu: ödül sütunu, verimlilik sütunları | §7.7 |

E1 için gerçekten gereken yalnız 1, 2 ve 3'tür (tau, öğrenme hızı ve `train_every` zaten ayarda). 4–7, 28 Aralık'a kadar yetişirse yeterli.

### 10.4 Kullanıcı onayı gereken karar noktaları

| # | Ne zaman | Karar | Önerim |
|---|---|---|---|
| K1 | 25 Ara | 71004 "geliştirme testi" olsun, nihai test 71005 ve nihai seçim 71006 mühürlensin mi | Evet |
| K2 | 25 Ara | "Tüm durumlarda %80" hangi birimde iddia edilecek | 18 hücre + 17 faktör düzeyi; koşul düzeyi betimsel |
| K3 | 25 Ara | Kampanya başlarında git commit + etiket; nihai tohum sayısı | Evet; 3 zorunlu, 5 hedef |
| K4 | 27 Ara | E1 sonucuna göre eğitim ayarı | Kural §5.4'te |
| K5a | 30 Ara | Y sonuçlarına göre birleşik adaylar | Kural §8'de |
| K5b | 2 Oca | Nihai yapı; ön kayıt | – |
| K6 | 2 Oca | Dondurma gününde bazı hücreler < %80 ise: (a) 6 Ocak'a kadar bir tur daha, (b) eldeki en iyi yapıyla dondur ve iddiayı önceden yazılmış birimde, olduğu gibi raporla | Önce (a), 6 Ocak'ta (b). Bu rapor iddianın kapsamını belirlemez; hakem rolünün raporuna bakılmalı |
| K7 | 11 Oca | Hangi ailelerin tekleri koşulacak | Kural §6.1 madde 4 |
| K8 | 14–16 Oca | Tablo içeriği | – |

---

## 11. Bu plana göre yapılmaması gerekenler

1. `lr3` ve `gerg` sonuçlarından "D62 işe yarıyor / yaramıyor" ya da "öğrenme hızı şu olmalı" hükmü çıkarmak (üç fark birden var).
2. Sabahki 71004 tablosuna bakıp yapıyı değiştirdikten sonra aynı 71004'ü makale tablosu saymak.
3. 240 bölümlük tek doğrulama noktasıyla kol kıyaslamak ya da "tepe" ilan etmek (gürültü 2,1 puan, tepe–çukur farkının yarısı).
4. Sıcak başlangıçlı kolla ablasyon ya da etki ölçümü.
5. Süre tavanıyla biten koşuyu, bölüm bütçesiyle biten koşuyla kıyaslamak.
6. Dondurmadan sonra yapı, ödül, gözlem ya da eğitim ayarı değiştirmek. Değişiklik gerekiyorsa dondurma iptal edilir, nihai tohumlar baştan koşulur ve deftere yazılır.
7. Tohum 2–4'ün sonucuna bakıp ayar seçmek.
8. Kötü çıkan kolu defterden silmek.
9. İki eğitim kolu koşarken 10 işçili test başlatmak (iki tarafı da yavaşlatır, süre tahminlerini bozar).

---

## 12. Açık sorular

1. **Tohumlar arası fark ne kadar?** Hiç ölçülmedi. `s_ref_30k_s1` ilk ölçüm olacak. 3 puanlık karar eşikleri buna göre gözden geçirilmeli.
2. **Yeni test düzeninde küme tasarım etkisi kaç?** Eski veride 0,7–2,3 (hücre) ve 2,1–7,1 (toplam) arasında; yeni düzende sabahki 71004 tablosundan ölçülebilir. 2,3'ten büyük çıkarsa 100 harita yetmeyebilir.
3. **`e0_tekrar` geçecek mi?** Pilot eğitici için birebir tekrar testi yok (`tests/` içinde yalnız `VARIANTS` içe aktarılıyor). Geçmezse "bitler düzeyinde tekrarlanır" iddiası bırakılır.
4. **`A72` müfredatı yavaşlatır mı?** `k_a72` / `k_a72h` söyleyecek.
5. **D+ (4 geçişe 1 güncelleme) kollarının süresi.** ~8,5 saat tahmini, tur süresinin yarısının öğrenmeye gittiği varsayımına dayanıyor; ölçülmedi.
6. **Dondurma gününde hedefe ulaşılmamışsa iddianın kapsamı.** `yapi_kontrolu_24aralik.md` elle yazılmış zincirin bile bazı hücrelerde 24 haritanın 17–21'inde bitirdiğini ölçmüş. Bu üst sınır değil, ama "her hücrede %80" hedefinin bazı hücrelerde ulaşılabilirliği kanıtlanmış değil.
7. **`docs/3_YAPI_NASIL_ISLIYOR.md` ve `tools/sorun_izle.py` nerede?** Belge 2 yazıldığını söylüyor, diskte yok.
8. **Sabahki zincir.** Bu turda süreçlere dokunulmadı. 71004'ün sabah kullanılması K1'i fiilen (a) seçeneğine bağlıyor; kullanıcı tersini isterse zinciri testten önce kendisi durdurmalı.

---

## Ek — Ölçümlerin yeniden üretimi

Hepsi salt okunur, proje kökünden, tek süreç:

```
.venv/bin/python /private/tmp/claude-501/s/922264864103/scratchpad/ekip/plan_olcum1.py   # §3.1, doğrulama serisi, doğrulama süresi
.venv/bin/python /private/tmp/claude-501/s/922264864103/scratchpad/ekip/plan_olcum2.py   # §5.1 gürültü/eğilim, §4.2 tasarım etkisi, eğitim payları
.venv/bin/python /private/tmp/claude-501/s/922264864103/scratchpad/ekip/plan_tasarim.py  # §3.2 kümeler; docs/ekip/4_kosul_kumeleri.json'ı yeniden yazar
```

Çalışma notu: `plan_tasarim.py`'nin ilk sürümündeki 36 koşulluk arama döngüsü 60 saniyelik sınırı aştı; yalnız o kendi sürecimi durdurdum, aramayı betikten çıkardım. Eğitim süreçlerine dokunulmadı (23:50'de ikisi de koşuyordu: `lr3` 63.440, `gerg` 56.585 bölüm).

Scratchpad klasörü yeniden başlatmada silinebilir; betikler kalıcı olsun istenirse `tools/` altına taşınmalı (bu turda mevcut klasörlere dosya eklenmedi).

`e0_salinim` için kod değişmeden çalışan komut (zincir bittikten sonra, kayıt başına bir kez):

```
.venv/bin/python tools/tablo_kosusu.py --model runs/sifir_s_tam_lr3/model/val_0056000.pt \
  --set temsil --rounds 40 --split val --master 71007 --eps 0.0 --workers 8 \
  --out sonuclar/e0_salinim/lr3_0056000
```
