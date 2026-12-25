# 5 — Akademik gereklilikler ve hakem raporu

**Tarih:** 24 Aralık 2026 gece (yazım 25 Aralık 00:10'da bitti). **Rol:** akademik danışman ve hakem.

Bu turda simülasyon koşturulmadı, mevcut hiçbir dosya değiştirilmedi, hiçbir süreç başlatılmadı ya da durduruldu. İki eğitim 23:58'de koşuyordu (`lr3` 64.000. bölüm, `gerg` 57.068. bölüm). Yazılan dosyalar: bu rapor ve iki salt okunur denetim betiği (Ek).

Okunanlar: dört uzman raporu (`docs/ekip/1_`–`4_`), `docs/1_PROJE_VE_GECMIS.md` (Bölüm 0, B, C, D), `docs/2_DUZELTMELER_VE_YAPILACAKLAR.md`, `docs/YAYIN_YOL_HARITASI.md`, `sonuclar/hata_dokumu_24aralik.md`, `sonuclar/yapi_kontrolu_24aralik.md`, `sonuclar/fizibilite.md`, `sonuclar/tablo_ana_v6g_pilot/tablo.md`, `tools/egitim_sonrasi.py`, `tools/tablo_kosusu.py`, ilgili kod satırları. `docs/3_YAPI_NASIL_ISLIYOR.md` diskte yok; okunamadı.

Sayıların etiketi:
- **[hakem ölçtü]**: bu turda kayıttan ya da koddan kendim doğruladım.
- **[uzman]**: uzman raporundan alındı, yeniden ölçmedim.
- **[kanaat]**: hakem yargısı; ölçüm değil.

---

## 0. Kısa hüküm

1. **`gerg` kolunda D62 hiç çalışmadı.** Kod uzmanının bulgusunu kendim doğruladım: işçilerin okuduğu `oyuncu.pt` ve `val_0056018.pt` içinde `v3_stretch_frac = 0.0`, `stretch_event = False`; `config.json`'da 0.5 / True. D62 hakkında bugüne kadar yazılan her yorum geçersiz. `gerg` hiçbir tabloda "D62" diye sunulamaz.
2. **Sabahki tablo makale sonucu değildir.** Zincir, test haritalarını (71004) nihai olmayan, eğitim ortasında değiştirilmiş, tek tohumlu bir modelle kullanacak. 71004 bundan sonra "geliştirme testi"dir. Makale için hiç kullanılmamış yeni tohumlar (test 71005, seçim 71006) mühürlenmeli.
3. **Bugünkü yapıyla daha uzun eğitim önermiyorum.** `lr3` ana ölçütü 28.000'den 64.000'e düz (son üç ölçüm ortalaması %70,8 [hakem ölçtü]). Uzatma ancak yapı değiştikten sonra ve önceden yazılmış kuralla.
4. **"%80, 18 hücrenin hepsinde" hedefine 3–6 Ocak'a kadar ulaşılacağını beklemiyorum [kanaat].** Bugün `lr3`'te 18 hücrenin 13'ü, `gerg`'de 10'u %80 ve üstünde [hakem ölçtü; 26 koşulluk küçük doğrulama, hücre başına 30–60 bölüm]. İki hücre (ground var + 5 drone + eşik 50 ve 100) %2–13'te ve bu hücrelerde %80'in ulaşılabilir olduğu kanıtlanmış değil. Ayrıntı: B11.
5. **Hedefi düşürmeyi önermiyorum; iddiayı ölçülenle sınırlamayı öneriyorum.** Makale "çalışma zarfı" çerçevesiyle, başarısızlık makalesi olmadan yazılabilir. Şartı: iddia birimi ve ölçüt test görülmeden önce yazılır. Ayrıntı: B12.
6. **En güçlü teknik iz, ağın kopmayı değerinde görmemesi.** Ölçek uzmanının ölçümü sağlam, açıklaması (Huber kaybı) sınanmadı. İlk sınanacak şey bu. Sahipsiz bağ bulgusu ise taban oranla düzeltilince zayıflıyor (B8).
7. **Kısıt ihlali yok, sınırda duran üç şey var.** Değişim maliyeti bugün kişiye yazılıyor; "bağı tut" eylem adayı bağlantı mantığı gömüyor; elle yazılmış zincir bir fizibilite ölçümü olarak belgelerde duruyor. Üçü de kullanıcı kararı ister (B10).
8. **Karşılaştırma temeli eksik ve zorunlu.** Kural tabanlı satır olmadan hakemi ikna edecek meşru satırlar: rastgele politika, eğitimsiz ağ, sade taban (eklentisiz paylaşımlı DQN), eşik 500 kontrolü, ablasyonlar. Hiçbiri bugünkü yapıyla koşulmadı.
9. **Takvim sıkı ama sığıyor, bir şartla:** yapı en geç 6 Ocak'ta dondurulur. Dondurma kayarsa önce üç tohum, sonra ablasyon düşer ve bildiri savunulamaz hale gelir.
10. **Karar sayısı:** 39 uzman önerisi (ikisi parçalarına ayrıldı) ve kullanıcının fikrinin 3 parçası, toplam 45 satır olarak bağlandı: 16 kabul, 27 şartlı, 2 ret. Karma kararlı iki satır (plan 5 ve ölçek Ö4) şartlı sayıldı.

---

## 1. Bu turda kendim doğruladıklarım

| # | Ne | Sonuç | Nasıl |
|---|---|---|---|
| 1 | `gerg` kayıtlarındaki ajan ayarı | `oyuncu.pt`, `val_0056018.pt`, `val_0024002.pt`: `v3_stretch_frac = 0.0`, `stretch_event = False`. `config.json`: 0.5 / True | `hakem_cfg.py` |
| 2 | İşçi ayarı nereden geliyor | `experiments/pilot.py:282` kaydı yükler; `_episode` içinde `reward_cfg=learner.cfg`; `algorithms/model.py:73` `self.cfg = self.learner.cfg`; `AgentConfig.from_dict` eksik alanı varsayılanla doldurur (`reinforcementagent.py:266-269`). Yani işçi `config.json`'ı değil kaydı kullanır | kod okuması |
| 3 | `lr3` kaydı | Kayıtta `lr = 0.0003`, `config.json`'da 0.0001; D62 alanları kayıtta yok | `hakem_cfg.py` |
| 4 | `lr3` ana ölçüt, son 3 doğrulama (56.000 / 60.000 / 64.000) | Başarı %70,8, kopma %25,7, süre aşımı %3,5 (720 bölüm) | `hakem_val.py`, `val.csv` |
| 5 | `gerg` ana ölçüt, son 3 doğrulama (48.014 / 52.016 / 56.018) | Başarı %65,7, kopma %32,9, süre aşımı %1,4 (720 bölüm) | aynı |
| 6 | %80 ve üstü hücre sayısı (ground × eşik × drone, 18 hücre) | `lr3` 13/18, `gerg` 10/18 | aynı |
| 7 | En kötü hücreler, `lr3` / `gerg` | var/50/5: 1/60 ve 1/60. var/100/5: 8/60 ve 5/60. var/50/3: 15/30 ve 10/30. yok/50/5: 28/60 ve 37/60. var/200/5: 40/60 ve 34/60 | aynı |
| 8 | Kayıp fonksiyonu | Bileşen başına `smooth_l1_loss` (Huber, eşik 1), bileşenler toplanıyor | `reinforcementagent.py:1520-1521` |
| 9 | Değişim maliyeti kime yazılıyor | Yalnız `changed_now` içindeki drone'un geçişine | `model.py:726-729` |
| 10 | D62 tekrar ödeme | `lo = max(ratio_prev, 0.9)`; bağ gevşeyip yeniden gerilince yeniden keser | `model.py:660-665` |
| 11 | Hedef yerleşimi | Yarıçap `0,8 × drone × eşik`, yerleşim alan-eşit (`r = R × √u`) | `simulation_core/worlds.py:58, 175-176, 215` |
| 12 | Sabahki zincir | Eğitimler bitince `egitim_sonrasi.py --minutes 120`: kol başına doğrulamada en iyi 3 kayıt → 71003'te seçim (ε = 0) → tek model 71004'te test (ε = 0,05) | `zincir_d62.sh`, `tools/egitim_sonrasi.py` |
| 13 | Proje git deposu mu | Evet. Son commit `984755c`; 22 satır commit edilmemiş değişiklik | `git --no-optional-locks` |
| 14 | `docs/3_YAPI_NASIL_ISLIYOR.md`, `tools/sorun_izle.py` | İkisi de diskte yok | `ls` |
| 15 | Örneklem hesabı (plan raporu §4.3) | Gerçek başarı %85, tek iddia: 367–368 etkin deneme. Uzmanın sayısı doğru | el hesabı |
| 16 | Fizibilite betiğinin belirsizliği | 17/24 = %71 (Wilson %51–85); 18/24 = %75 (%55–88); 17/20 = %85 (%64–95) | `hakem_val.py` |

Hücre sayıları için uyarı: 26 koşulluk doğrulamada her hücre 1–2 koşuldur ve aynı 10 harita üç kayıt noktasında tekrar kullanılır. 30 ya da 60 bölüm, 30 ya da 60 bağımsız deneme değildir. 576 koşulluk testte hücre başına 24 koşul var; sayılar değişecektir. Eski bir modelin 576 koşulluk testinde (`ana_v6g_sicak/val_0045009`, `sonuclar/tablo_ana_v6g_pilot/tablo.md`) 18 hücrenin 6'sı %80 ve üstündeydi.

---

# A. Akademik çıktılar için gereken yapılar

## A1. Problem tanımı ve katkılar

**Problem cümlesi (öneri).** N drone, M hedefi ziyaret eder. Drone'lar ve varsa yer istasyonu arasındaki haberleşme grafı bir an koparsa görev başarısız biter. Hareket, sabit rol ilkelleriyle yapılır (lider, takipçi, röle, çapaya dön). Tek bir paylaşımlı Double DQN, her drone için yalnız rolü ve hedefi seçer. Bağlantıyı koruyan kural, veto ya da kalkan yoktur; kopmamayı ağ ortak takım ödülünden öğrenir.

**Makalede açık yazılması gereken varsayımlar** (bugün hiçbir belgede derli toplu değil):
- Öğrenme biçimi: parametre paylaşımlı bağımsız Q öğrenmesi. Ortak eylem değeri (VDN, QMIX) yok.
- Karar olay bazlı ve eşzamansız; geçişler değişken uzunlukta (yarı-Markov), indirim adım başına 0,9995, 5 adımlı getiri.
- Ödül ekibe ortak. Değişim maliyeti bugün tek istisna (B10, soru S4).
- RL'in seçmediği şeyler: hareket ilkellerinin geometrisi (takipçi 0,8 × eşik, güvenli röle 0,85, gergin röle 0,95, röle hattı eşit bölme). Bunlar elle tasarlandı ve bağlantıyla ilgili mantık taşıyor. Hakem bunu soracak; tabloda açık gösterilmeli.

**Katkı cümleleri (taslak; her biri bir tabloya ya da şekle bağlı olmalı).**

| # | Katkı | Kanıtı | Bugünkü durum |
|---|---|---|---|
| K1 | Kalkan ve veto olmadan, yalnız ortak ödülle bağlantıyı korumayı öğrenen tek paylaşımlı ağ; yapı taşları: olay bazlı karar, röle seçenekleri, aday başına bağ ve ekip bilgisi, kalan süreyle ölçekli kopma cezası | Ana sonuç tablosu + karşılaştırma satırları | Yapı var, donmadı; karşılaştırma satırları yok |
| K2 | Az sayıda koşulda eğitim (26 ya da 72), 576 koşulda ve mühürlü haritalarda test; en az 3 tohum | Ana sonuç tablosu | Test hattı var, mühür ve tohumlar yok |
| K3 | Her yapı taşının katkısı | Ablasyon tablosu | Hiç koşulmadı |
| K4 | Ölçek yasası: başarı ≈ r^V (r = ziyaret başına kopmama oranı, V = gereken ziyaret) ve "kopmaya kalan adım" payı ile çalışma zarfının sayısal tanımı | Ölçek şekilleri | Eski modelde gösterildi [uzman]; nihai modelde yeniden kurulmalı |

Başlık için `YAYIN_YOL_HARITASI.md`'deki 1 numaralı öneri ("Learning Role Selection for Connectivity-Preserving Multi-UAV Goal Visiting with a Single Global Deep Q-Network") hâlâ uygun. 2 numaralı öneri ("2880 Scenarios") artık yanlış.

## A2. Gereklilik tablosu

Durum: **var** / **kısmen** / **eksik**. "Zorunlu" = bu olmadan bildiri savunulamaz.

| # | Gereklilik | Durum | Zorunlu | Not |
|---|---|---|---|---|
| 1 | Biçimsel problem tanımı ve varsayımlar | kısmen | evet | `docs/1` §0.1'de düz anlatım var; A1'deki varsayımlar yazılı değil |
| 2 | Katkı listesi, her katkı bir tabloya bağlı | eksik | evet | A1 taslağı |
| 3 | İlgili çalışmalar ve DOI'li kaynakça | eksik | evet | Elicit adımı yapılmadı. Kalkanlı güvenli RL literatürü mutlaka girmeli: "kalkan yok" tercihinin konumlanacağı yer orası |
| 4 | Dondurulmuş yöntem tanımı: ilkeller, gözlem ve aday sütunları, olaylar, ödül kalemleri, ağ, eğitim ayarları | kısmen | evet | Bilgi D1–D62'ye dağılmış; `docs/3` diskte yok; yapı donmadı |
| 5 | Ana sonuç tablosu (576 koşul, mühürlü test, ≥ 3 tohum) | eksik | evet | Mevcut tablolar eski model, tek tohum, eski test tohumu |
| 6 | Karşılaştırma satırları (kural tabanlı olmadan) | eksik | evet | A4 |
| 7 | Ablasyon tablosu | eksik | evet | Kullanıcı kararı K11 |
| 8 | Ölçek şekilleri (drone, eşik, ziyaret sayısı, menzil oranı) | kısmen | evet | Ölçek raporunda eski modelle var |
| 9 | Öğrenme eğrileri (tohum bandıyla) | kısmen | evet | `val.csv` var; tek tohum, dengesiz 26 koşul |
| 10 | Hata türü dökümü | kısmen | evet | `hata_dokumu_24aralik.md` geliştirme modeliyle var |
| 11 | Nitel örnekler (2–3 yörünge) | eksik | hayır (tezde evet) | `tools/sorun_izle.py` diskte yok; `tools/replay.py` pilot koşularını oynatamıyor [uzman] |
| 12 | Fizibilite raporu | kısmen | evet | Politikadan bağımsız geometri ölçümü var (`sonuclar/fizibilite.md`: 6.400 çiftte imkânsız yok); zincir açma süresi dahil değil |
| 13 | Test protokolünün yazılı ön kaydı | eksik | evet | A5 |
| 14 | Veri ayrımı ve mühür (eğitim / izleme / seçim / test) | kısmen | evet | 71001–71004 var; 71004 sabah kullanılacak; 71005 / 71006 tanımlı değil |
| 15 | En az 3 eğitim tohumu | eksik | evet | Tohumlar arası fark hiç ölçülmedi |
| 16 | İstatistik: kümeli aralık, eşli fark, çoklu karşılaştırma düzeltmesi | kısmen | evet | `experiments/stats.py`'de Wilson, Holm, McNemar var; kümeli bootstrap yok |
| 17 | Yeniden üretilebilirlik paketi | kısmen | evet | A6 |
| 18 | Ayar koruması (kayıt ≠ `config.json` ise eğitim dursun) | eksik | evet | `gerg` vakası bunun yokluğundan |
| 19 | Koşu defteri (her kol, kesilenler dahil) | eksik | evet | "Kaç deneme yaptınız" sorusunun cevabı |
| 20 | Ödül defteri (kalem kalem) ve bileşen kaybı kaydı | eksik | ödül katkı diye yazılacaksa evet | Test tablosundaki "Ödül ort." bugün eğitilmeyen v2 ödülü |
| 21 | Gözlem gerekçesi: her sütun grubunun işe yaradığının ölçümü | eksik | evet | Kullanıcı ilkesi: gözlem veri yığını olmamalı |
| 22 | Sınırlılıklar bölümü | kısmen | evet | `docs/1` §16 eski; A7 |
| 23 | Hesaplama bütçesi beyanı (donanım, saat, bölüm, güncelleme, kol sayısı) | eksik | evet | Tek paragraf |
| 24 | Geliştirme geçmişi beyanı (hangi karar hangi veriye bakılarak verildi) | kısmen | tezde evet, bildiride bir paragraf | `docs/1`, `docs/2` |
| 25 | Etiket tutarlılığı: "rüzgâr" → "yavaş bölge" (K10), `gerg` etiketi, ödül sütunu | kısmen | evet | |
| 26 | Bildiri biçimi: IEEE şablonu, 4–10 sayfa, çift-kör, benzerlik ≤ %30 / %20, yapay zekâ kullanım beyanı | eksik | evet | Depo forklanmış bir projeden geliyor; anonimleştirme ayrıca düşünülmeli |
| 27 | Dengeli doğrulama kümesi (drone sayısı ile ortam iç içe olmasın) | kısmen | hayır (güçlü öneri) | `4_kosul_kumeleri.json` hazır, sınanmadı. Ayrım 576 koşullu testte zaten var |
| 28 | Verimlilik ölçütleri (süre kullanımı, toplam yol, görev değişimi) | kısmen | evet (kullanıcı tanımı) | Süre kullanımı tabloda; yol ve değişim satırda var, tabloda yok |

## A3. Tablolar ve şekiller

10 sayfa sınırı için öneri: 3 tablo, 4 şekil. Fazlası teze ve eke.

**T1 — Ana sonuç (zorunlu).**
- Veri: 576 koşul × 100 harita, test tohumu 71005, ε = 0,05, sabit tur; her tohumun kendi seçilmiş kaydı.
- Satırlar: genel; ana ölçüt (eşik 50/100/200); kontrol (eşik 500, ayrı satır); altı faktörün düzeyleri.
- Sütunlar: deneme sayısı; başarı %; %95 aralık; kopma %; süre aşımı %; kapsama %; ziyaret başına güvenilirlik r; süre kullanımı (yalnız başarılı bölümler); bölüm başına görev değişimi.
- İstatistik: aralık (ortam, harita) kümeli bootstrap. Her tohum ayrı satır, altında ortalama ± standart sapma. 3 tohumla tohumlar arası p değeri verilmez.
- Kullanılmayacak sütun: bugünkü "Ödül ort." (eski v2 ödülü).

**Ş1 — 18 hücre ısı haritası (zorunlu).** Ground × eşik × drone; hücrede başarı % ve aralık. T1'in hücre kırılımını tablo yerine şekil taşır.

**T2 — Karşılaştırma ve ablasyon (zorunlu).**
- Üst blok: rastgele geçerli aday politikası; eğitimsiz ağ; sade taban; tam yöntem. Aynı haritalar.
- Alt blok: aile ablasyonları ve tekler. Sütunlar: kapatılan bileşen; tohum sayısı; ana ölçüt; referansa eşli fark ve aralığı; zor hücreler (ground var × 5 drone × eşik 50/100).
- İstatistik: eşli fark aynı haritalarda, kümeli bootstrap. Ana ölçütte Holm. Hücre kırılımları betimsel, p değeri yok.
- Dipnot şartı: ablasyon bütçesi (45.000 bölüm) nihai bütçeden (90.000) küçük; fark kendi 45.000'lik referansına göre verilir.

**Ş2 — Öğrenme eğrisi (zorunlu).** Doğrulama ana ölçütü ve en zor iki hücre; x ekseni bölüm; tohumların ortalaması ve en düşük–en yüksek bandı. Seçilen kayıt işaretli.

**Ş3 — Ölçek yasası (zorunlu).** Başarı ile V; üstüne r^V eğrisi. Yanında başarı ile "en uzak hedef ÷ (drone × eşik)" dilimleri. Bu şekil K4'ün kanıtı ve "hedefe ulaşılamazsa" çerçevesinin omurgası.

**T3 — Hata dökümü (zorunlu, kısa).** Hücre bazında kopma / süre aşımı; kopan bağın türü. Sahipsiz bağ payı, ağaçtaki sahipsiz bağ taban oranıyla yan yana verilmeli (B8).

**Ş4 — Nitel örnekler (isteğe bağlı).** Bir başarı, bir kopma. Örnek seçimi kuralla yapılmalı (örneğin "kategorinin ilk beş haritasından süre bakımından ortanca olan"), göze hoş gelen seçilmemeli.

**Ek tablolar (tezde ya da ek malzemede):** yöntem ayarları; ödül kalemleri ve kime yazıldığı; hareket ilkelleri ve her birinin gömdüğü geometri; ödül payı tablosu; koşul düzeyinde dağılım (≥ %90, %80–90, < %80 kaç koşul).

## A4. Karşılaştırma temeli (kural tabanlı satır olmadan)

Kullanıcı kararı gereği kural tabanlı algoritma tabloya girmez. Bu kısıt altında hakemi ikna edebilecek satırlar:

| Satır | Ne gösterir | Maliyet | Durum | Zorunlu |
|---|---|---|---|---|
| Rastgele geçerli aday politikası | Alt sınır; hangi hücrelerin beceri ölçtüğünü gösterir | Yalnız test, ~1 saat | Planlıydı (`docs/2` §3.8), koşulmadı | evet |
| Eğitimsiz ağ (rastgele başlangıç) | Aynı; ayrıca yapının "kendiliğinden" ne kadarını çözdüğünü | Yalnız test, ~1 saat | Koşulmadı. Eski bir kolay kümede eğitimsiz ağ %44 almış (`docs/2`); o koşullar beceri ölçmüyor | evet |
| Sade taban: eklentisiz paylaşımlı DQN (`eski` varyantı ya da en azından olay bazlı kararı kapalı kol) | "Önerdikleriniz düz DQN'e ne katıyor" sorusu. Kural tabanlı değil, bizim kodumuz | 1 kol, ~20 saat (her adım karar yavaş) | Yok | evet (en az biri) |
| Eşik 500 kontrol satırı | Zorluğun bağlantı kısıtından geldiğini | Testin içinde | Var | evet |
| Ablasyonlar | İç karşılaştırma | ~200 kol-saat | Yok | evet |
| Politikadan bağımsız fizibilite (geometri ve süre alt sınırı) | İmkânsız koşul olmadığını | Saniyeler | Var; test haritalarında yeniden koşulmalı | evet |
| Önceki sürüm modeller (v4, v6f, v6g) | Gelişimi | Yalnız test | Kayıtlar duruyor; yüklenebilirliği doğrulanmadı | hayır; girerse "tarihsel, farklı eğitim protokolü" diye |
| Elle yazılmış zincirin başarı oranı | Eylem kümesiyle neyin yapılabilir olduğunu | Yalnız test | 24 ve 20 haritalık ölçümler var | **Tabloya girmez.** Metinde yer alması kullanıcı kararı (S7) |

**Hakem uyarısı.** Bir bildiri hakeminin ilk sorusu "bilinen bir yöntemle kıyas nerede" olur; `YAYIN_YOL_HARITASI.md`'nin kendi hakem soruları listesinde de var. Kısıt içinde bunun dürüst cevabı şudur ve sınırlılıklar bölümüne açıkça yazılmalıdır: "El yapımı bağlantı denetleyicileriyle karşılaştırma yapılmamıştır. Çalışmanın sorusu, ortak ödülle ve güvenlik katmanı olmadan neyin öğrenilebildiğidir." Bu cümle yazıldığı sürece karşılaştırmayı yapmamak yanıltıcı değildir. Buna karşılık makalede "mevcut yöntemlerden iyi", "en iyi sonuç" ya da RL'in bu görev için gerekli olduğunu ima eden hiçbir cümle yazılamaz. Projenin kendi kayıtları, ilk sürümde DQN'in kural tabanlı algoritmayı geçemediğini söylüyor (`YAYIN_YOL_HARITASI.md` §5, ilke 2).

## A5. Test protokolünün yazımı (ön kayıt iskeleti)

Dondurma günü tek dosyaya yazılır, özeti (SHA-256) alınır, her nihai koşu klasörüne konur. Plan uzmanının §2.4'ü doğru bir iskelet; hakemin eklediği maddeler işaretli.

1. Ana ölçüt: eşik 50 / 100 / 200 olan 432 koşulda başarı, koşullar eşit ağırlıklı. Eşik 500 ayrı kontrol satırı.
2. İddia birimi: 18 hücre ve altı faktörün 17 düzeyi. 432 koşul yalnız dağılım olarak verilir.
3. Aday kayıtlar: bütçenin ikinci yarısındaki bütün kayıtlar.
4. Seçim: 576 koşul × 6 harita, tohum 71006, ε = 0,05. Eşitlik kuralı yazılı.
5. Test: 576 koşul × 100 harita, tohum 71005, sabit tur, model başına bir kez.
6. **[hakem]** İkincil ölçüm: aynı haritalarda ε = 0. Birincil ölçüm kullanıcının tanımı olan ε = 0,05'tir; ikisini de önceden yazmak "neden keşifli test" sorusunu kapatır.
7. **[hakem]** Nihai tohumlar geliştirmede kullanılmamış tohumlar olur (B5, plan önerisi 8).
8. **[hakem]** Karşılaştırma satırları ve ablasyon kolları aynı seçim kuralından ve aynı test haritalarından geçer.
9. **[hakem]** Dondurulmuş hedef yerleşimi, zaman sınırı formülü ve eşik listesi dosyada açıkça yazar. Sonradan değiştirilirse ön kayıt geçersizdir.
10. İstatistik: A3'teki gibi.
11. **[hakem]** Geliştirme testine (71004) kaç kez bakıldığı koşu defterine yazılır ve makalede söylenir.

## A6. Yeniden üretilebilirlik paketi

| Parça | Durum | Yapılacak |
|---|---|---|
| Kod sürümü | kısmen | Git var; D52–D62 commit edilmemiş. Kampanya başında commit ve etiket (kullanıcı isteyince); her koşuya `kod.json` |
| Ayar | kısmen | `config.json` var ama kayıtla ayrışabiliyor; ayar koruması ve özet |
| Ortam | kısmen | `experiments/storage.py: environment_info()` hazır, pilot eğitici çağırmıyor [uzman] |
| Tohumlar | var | Harita tohumu SHA-256 türetimli; eğitim tohumu ayarda |
| Bit düzeyinde tekrar | eksik | Tek bölüm için doğrulandı [uzman]; eğitim döngüsü için hiç sınanmadı. Sınanmadan "bitler düzeyinde tekrarlanır" yazılamaz |
| Kesinti | eksik | Sürdürmede hafıza boş başlıyor; nihai koşuda kesinti = baştan koşu |
| Koşu defteri | eksik | Yalnız eklenen CSV |
| Model dosyaları | kısmen | Her doğrulamanın kaydı saklanıyor; özetleri yok |
| Komutlar | kısmen | Betik başlıklarında var; tek bir "tabloyu yeniden üret" komutu yok |
| Yeniden oynatma | eksik | `tools/replay.py` pilot koşularını oynatamıyor [uzman] |

## A7. Sınırlılıklar bölümünde yazılması gerekenler

1. 2B ortam; batarya, iletişim gecikmesi, paket kaybı yok. Bağlantı yalnız mesafeyle belirlenir; duvarlar haberleşmeyi engellemez.
2. Hareket ilkelleri elle tasarlandı; öğrenilen yalnız rol ve hedef seçimi.
3. Kalkan yok: eğitimde ve testte bağlantı kopabilir; yöntem güvenlik garantisi vermez.
4. El yapımı denetleyicilerle karşılaştırma yapılmadı (A4'teki cümle).
5. Parametre paylaşımlı bağımsız öğrenme; ortak eylem değeri ve drone başına kredi ataması yok.
6. Ground'lu koşullarda hedef konumları (drone, eşik) çiftine bağlı; ground'lu ve ground'suz hücreler aynı haritada farklı hedefler kullanır.
7. Eğitim 26 (ya da 72) koşulda; ölçek 5 drone ve 10 hedefle sınırlı.
8. Tohum sayısı (3 ise aralığın genişliği), ablasyonun yarı bütçe ve 2 tohumla yapıldığı.
9. %80'in altında kalan hücreler adlarıyla ve o hücrelerde ulaşılabilirliğin bilinip bilinmediğiyle.
10. Yapı, geliştirme haritalarına ve geliştirme testine bakılarak tasarlandı; nihai test bundan ayrı tutuldu.
11. Birimler piksel ve adım; fiziksel ölçek tanımı yok.

---

# B. Hakemlik

## B1. Karar ölçütleri

Her öneriye beş soru soruldu:
1. Kullanıcı kısıtını deliyor mu (kural, veto, kalkan, eylem maskesi, lider sayısı kuralı, kişiye özel ödül, kural tabanlı tablo satırı, forklanan koda dokunma)?
2. Bilimsel geçerliliği bozuyor mu (teste bakarak ayar, eğitim ortasında değişiklik, kiraz toplama, tek tohum, sonradan tanım değiştirme)?
3. Sonuç iddiasını şişiriyor mu?
4. 31 Ocak'a sığar mı?
5. Kanıtı ne kadar güçlü?

Karar: **kabul** (olduğu gibi), **şartlı** (şart yerine gelirse), **ret**.

## B2. Kod uzmanının önerileri

| # | Öneri | Karar | Gerekçe ve şart |
|---|---|---|---|
| 1 | Ayar koruması: kayıt ile `config.json` farklıysa eğitim dursun | **kabul** | Zorunlu ve ilk iş. `gerg` hatasını kendim doğruladım. Bundan sonraki her kol buna dayanıyor |
| 2 | Ağacı dondur, beş altın çıktı üret | **kabul** | Yeniden düzenlemenin tek güvencesi. Commit kullanıcı isteyince yapılır (S10). İlk adım: küçük pilot koşusunu iki kez koşup birebirliğini görmek |
| 3 | Test tablosunu düzelt: v3 ödülü, sabit tur, harita ve model özeti | **kabul** | Sabahki zincir bittikten sonra. Sabahki tablonun "Ödül ort." sütunu hiçbir yerde alıntılanmaz |
| 4 | Mekanik sadeleştirme: yardımcılar, arşiv, `getattr`, `VARIANTS` | **kabul** | Kullanıcının açık isteği. Arşive taşınır, silinmez; forklanan dosyalara dokunulmaz. Dondurma etiketinden önce biter ya da gönderimden sonraya kalır |
| 5 | `widen_learner` sütunları ada göre eşlesin | **kabul** | Ucuz ve sessiz bir hatayı kapatıyor. Not: sıcak başlangıçlı kol zaten kanıt sayılmayacak; bu yalnız savunma |
| 6 | Yapısal sadeleştirme: ödül modülü, `build_plan` üçe, tek graf hesabı, tek röle işlevi | **şartlı** | 3 günlük, orta riskli iş; nihai kampanyanın hemen öncesi. Şart: altın çıktılarla birebir ve dondurma etiketinden (3 Ocak) önce bitmiş. Yetişmezse gönderimden sonra. Ödül kolları için gereken tek parça (germe eşiğinin ayrı alan olması) öne alınabilir |
| 7 | Öğrenme ile bölüm oynatmayı üst üste bindir | **şartlı** | Kısıt ihlali yok. Birebir aynı eğitim değil, yani bir protokol değişikliği. Şart: ayar taramasından (E1) önce karar verilir ve bütün kollar aynı döngüyle koşar; kampanya ortasında geçilmez. 1,77 kat hız bir tahmin; ölçülmeden takvime yazılmaz |
| 8 | Röle noktasında aday ile güncellemeyi eşitle | **şartlı** | Hata düzeltmesi sınıfında: ağa gösterilen nokta ile gidilen nokta röle kararlarının %8,1'inde farklı [uzman]. Yön sorusunu D38'in metni çözüyor ("röle'nin kendi alt ağacı aday olamaz"): aday da alt ağacı dışlar. Şart: yeni D numarası, sıfırdan kol |
| 9 | Karar sırasını bekleme süresine göre ver | **şartlı** | Eylem kümesini kısıtlamıyor, seçimi ezmiyor; veto değil. Ama "riskli drone önce" biçimi bir güvenlik önceliği gömer. Şart: tarafsız biçim (en uzun bekleyen önce), tek değişiklikli kol, kullanıcı teyidi (S6). Eğitilmiş modeldeki ön ölçümde fark belirsizlik içinde (`yapi_kontrolu`: +4,7 ± 6,9) |
| 10 | Hafızayı durdurmada diske yaz; isteğe bağlı 600.000 | **şartlı** | Diske yazma kabul. Kapasite ayrı bir deney konusu; buradan yan kapıyla girmez. Nihai koşularda kesinti olursa baştan koşma kuralı geçerli kalır |
| 11 | Ölü dalları kaldır | **şartlı** | Şart: bir ablasyon ya da karşılaştırma kolunun ihtiyaç duyduğu hiçbir şey kaldırılmaz. D57 (`reach_full_share`) karışık menzil kolu için, her adım karar yolu sade taban için gerekli. D55 / D56 cezasının arşive gitmesi kullanıcı kısıtıyla uyumlu. Gönderimden sonraya bırakılabilir |

## B3. Ölçek uzmanının önerileri

| # | Öneri | Karar | Gerekçe ve şart |
|---|---|---|---|
| Ö1 | Kopma bileşeninde Huber eşiğini büyüt ya da kare hata kullan | **şartlı** | En umut verici iz; kısıtlarla uyumlu (ödülün içeriği ve kime yazıldığı değişmiyor). Şartlar: (a) önce eğitimsiz tanı: kalibrasyon eğrisi (B8, itiraz 2); (b) "bütün ödülleri küçült" yolu seçilmez, yalnız kayıp değişir, yoksa ödül defteri kollar arasında kıyaslanamaz; (c) tek değişiklik; (d) süre aşımı ayrıca izlenir; (e) kısa sıcak başlangıçlı kol yalnız elemedir, kanıt sıfırdan koldan gelir |
| Ö2 | Hafıza: bölümle orantılı kota, yarı taze yarı rezervuar, 1 milyon kapasite | **şartlı** | Mekanizma koddan ve kayıttan hesaplandı, başarıya etkisi ölçülmedi. Şartlar: kural ile kapasite ayrı ayrı sınanır; 1 milyon geçiş tek kolun koşmasını gerektirir ve takvimi ikiye katlar, bu yüzden önce 300.000'de kural değişikliği; 2 ve 3 drone'lu hücreler gerileme için izlenir |
| Ö3a | "Bağı tut" eylem adayı | **şartlı** | Sınırda. Zorlama yok, maske yok; D47 / D52 / D53 / D54 ile aynı tür. Ama bağlantıyı koruyan bir hareketi elle tasarlayıp seçenek olarak sunuyor; ne kadar çok böyle ilkel eklenirse "kendisi öğrendi" iddiası o kadar zayıflar. Şartlar: kullanıcı onayı (S5); keşifte öbür adaylarla eşit; seçilmediğinde hiçbir yedek davranış yok; açık ve kapalı ablasyon; makalenin ilkel tablosunda ne gömdüğü yazılı |
| Ö3b | Adaya "sonrası" sütunları | **şartlı** | Yalnız bilgi. Şart: sıfırlama testi ve aile ablasyonu; işe yaramıyorsa dondurmadan önce çıkar |
| Ö3c | Gözlemde ekip tehlikesi | **şartlı** | Aynı şart. Ortak cezayı alan ama bağın ucunda olmayan drone için mantıklı bir açıklama; etkisi ölçülmedi |
| Ö4 | Payları "kopmaya kalan adım" birimine çevir | **şartlı (parça parça)** | Gözlem ölçeği: kabul (bilgi). İadeli potansiyel: düşük öncelikli kol. **İadesiz ceza bölgesi: ret**; ödül uzmanının hesabı ikna edici (eşik 50'de takipçi, güvenli röle ve gergin röle zaten kopmaya 2 / 1,5 / 0,5 adım uzakta duruyor). Röle aralıklarını değiştirmek (0,85 / 0,95) hareket kuralını değiştirir; kullanıcının verdiği değerler, ayrı onay ister |
| Ö5 | Müfredat kilidini aç (karışık menzil) | **şartlı** | Yalnız eğitim dağılımı; geçerlilik sorunu yok. Tek değişiklikli kol; Ö1 ve Ö2'den sonra. Önceki deneme (D57) ölçüm gücü yetmediği için sonuçsuzdu |
| Ö6 | Zincirleme kararı kıs; gergin bölgede değişime ortak bedel | **şartlı** | İlk yarı "kime ne zaman sorulur" değişikliği; kısıt içinde. Düşük öncelik: eğitilmiş modelde olayı tümüyle kapatmak fark yaratmadı (−2,7 ± 5,9, `yapi_kontrolu`), eşik 500'de 256 değişimle kopma yok [uzman]. İkinci yarı değişim maliyeti kararına bağlı (S4) |
| Ö7 | Batch 64 → 256; ağırlıkların hareketli ortalaması | **şartlı** | Batch yalnız ayar taramasının bir ekseni olarak. Hareketli ortalama: dondurmadan önce karar verilir ve bütün kollara (ablasyonlar dahil) aynen uygulanır; sonradan "daha iyi çıkıyor" diye eklenmez |
| Ö8 | Ölçüm altyapısı (r, menzil dilimleri, tavan, doğrulama boyutu) | **kabul** | r ve menzil dilimleri makalenin ölçek katkısı. Tek sınır: elle zincir tabloya yöntem olarak girmez; metinde yer alması S7 |

## B4. Ödül uzmanının önerileri

| # | Öneri | Karar | Gerekçe ve şart |
|---|---|---|---|
| Ö1 | Ödül defteri ve bileşen kaybı kaydı | **kabul** | Zorunlu. Davranışı değiştirmez; bunsuz hiçbir ödül iddiası ve ödül payı tablosu yazılamaz |
| Ö2 | Karar marjı ölçümü | **kabul** | Ucuz, eğitimsiz. Zincir bittikten sonra |
| Ö3 | Çoklu ziyaret düzeltmeleri (durma cezası, potansiyel sızıntısı) | **kabul** | Hata düzeltmesi. Makale "potansiyel tabanlı şekillendirme" diyecekse sızıntı ya düzeltilir ya açıkça yazılır. Tek kol olarak ölçülür; hata düzeltmesi olduğu için 3 puandan fazla zarar vermiyorsa nihai yapıya girer |
| Ö4 | D62'yi "yeni rekor" biçimine çevir, sonra depozito ekle | **şartlı** | Ortak, kısıtla uyumlu, sağılamıyor. Şartlar: (a) ceza geçmişe bağlı olduğu için durumu (tepe, emanet) gözlemde olmalı, yoksa ağ için ödül tutarsız görünür; (b) germe eşiği, potansiyel eşiği ve olay ayrı parametre; (c) sıfırdan, tek değişiklik; (d) "eşik 50'yi düzeltir" diye sunulmaz, uzmanın kendi beklentisi de bu değil |
| Ö5a | Değişim maliyetini ortak yaz | **şartlı** | Kullanıcı kararı (S4). İlkeyle uyum sağlar; 5 drone'da baskıyı fiilen 5 katına çıkarır, kilitlenme ve süre aşımı izlenmeli |
| Ö5b | Hızlı geri dönüşe 3 kat değişim maliyeti | **şartlı** | Bugünkü yazımla bu, kişiye yazılan bir cezayı büyütmek demektir ve kısıta aykırıdır. Yalnız Ö5a kabul edildikten sonra ya da kullanıcı değişim maliyetini açık istisna saydıktan sonra |
| Ö6 | Vazgeçme ölçümü; sonra belki ortak ceza (yalnız başka hedefe dönme) | **şartlı** | Ölçüm kabul. Ceza kolu yalnız ölçüm desteklerse. "Her bırakmaya ceza" ret (B6) |
| Ö7 | Kalan adım tabanlı iadeli potansiyel ve gözlem sütunu | **şartlı** | Zararsız, beklenen etki küçük. Kol bütçesi daralırsa ilk düşecekler arasında |
| Ö8 | Durma cezası 6 → 3 | **ret (şimdilik)** | Kullanıcı onaylı bir değer; durmanın geri gelme riski geçmişte görüldü (`pilot_v6b`). Kopma başının ölçeğine dokunan iki öneri var (bu ve ölçek Ö1); aynı anda ikisi denenmez. Önce ölçek Ö1. O işe yaramaz ve bileşen kaybı kopma başının baskın olduğunu gösterirse yeniden gündeme gelir |
| — | Dokunma listesi | **kabul** | Çalışan sıralamayı koruyor. Bir not: listedeki "ödül büyüklüğüne dokunma" ile ölçek Ö1'in "eşdeğer yol: ödülleri küçült" seçeneği çelişir; karar B3-Ö1'de (yalnız kayıp değişir) |

## B5. Plan uzmanının önerileri

| # | Öneri | Karar | Gerekçe ve şart |
|---|---|---|---|
| 1 | Test tohumunu yeniden mühürle (71004 geliştirme, 71005 nihai test, 71006 nihai seçim) | **kabul** | Zorunlu. Sabahki zincir 71004'ü nihai olmayan modelle kullanacak; o tabloya bakılıp yapı değişecek. Aksi halde "test bir kez, görülmemiş" cümlesi yazılamaz |
| 2 | Altyapıyı dondur: başlatıcı, bölüm bütçesi, sabit işçi, kod ve ayar özeti, koşu defteri | **kabul** | Zorunlu. `lr3` ve `gerg`'deki üç istenmeyen farkın (işçi sayısı, süre tavanı, boş hafıza) tekrarını önler |
| 3 | E0: eğitimsiz beş ölçüm | **kabul** | Ucuz ve karar verdirici. Sütun sıfırlama testi "gözlem veri yığını olmasın" ilkesinin karşılığı. Not: eğitilmiş modelde sıfırlama, sütuna bağımlılığı ölçer; yeniden eğitilince ne olacağını değil. Makaledeki ablasyon bunun yerine geçmez |
| 4 | E1: 2⁴⁻¹ kesirli faktöriyel ayar taraması | **şartlı** | Tasarım doğru, iki sorun var. (a) Faktörler ölçek raporu görülmeden seçildi. En az kanıtı olan faktör (güncelleme oranı; ayrıca koşuyu ~%40 uzatıyor) yerine kopma kaybı (ölçek Ö1) konmalı; hafıza faktörünün "+" düzeyi düz FIFO değil ölçek Ö2'nin kuralı olmalı (FIFO'dan kotalı rezervuara D34'te tam da unutmayı gidermek için geçilmişti; `docs/2` §5.4 "korunmalı" diyor). (b) 3 puanlık karar eşiği zayıf: aynı ayarın iki koşusu (`sifir_s_tam` ve `gerg`) 24.000 ve 28.000'de 3 ve 7 puan ayrışmış [uzman]. E1 sonucu "eleme"dir, makalede kanıt olarak kullanılmaz |
| 5 | Doğrulamayı dengeli B72 kümesine geçir; eğitim kümesi A72'yi sına | **kabul (doğrulama) / şartlı (eğitim)** | Doğrulama tarafı drone ile ortamın iç içeliğini giderir ve gürültüyü azaltır. Eğitim tarafı ancak üç kollu sınamadan sonra |
| 6 | Yapı ve ödül adayları: tek değişiklik, sıfırdan, sonra iki tohumla doğrulama | **şartlı** | Yöntem doğru. Şartlar: (a) kol listesi ölçek raporunun önerileriyle büyüyor; üst sınır konmalı ve öncelik B13'teki gibi olmalı; (b) 15 koldan en iyi ikisini seçmek bir çatallanan yollar sorunudur; bu yüzden nihai tohumlar taze olmalı (madde 8); (c) 30.000 bölümlük tek tohumlu sonuç hiçbir tabloya girmez |
| 7 | 3 Ocak'ta (en geç 6 Ocak) yapıyı dondur ve ön kayıt yaz | **kabul** | Zorunlu. Dondurma tarihi pazarlık konusu değil: kayarsa tohumlar ve ablasyon düşer |
| 8 | Nihai: en az 3, hedef 5 tohum; koşul başına 100 harita | **şartlı** | Şart: nihai tohumlar geliştirmede kullanılmamış olsun. Planda nihai tohum 0 ve 1, yapıyı seçmek için kullanılan tohumlarla aynı; bu küçük ama gereksiz bir iyimserlik yanlılığı. Maliyeti sıfır: tohum numaralarını değiştirmek yeter. 100 harita 18 hücre iddiası için yeterli (gerçek başarı ≥ %85 ise), 432 koşul için değil |
| 9 | Ablasyon: sıfırdan, 45.000 bölüm, 2 tohum; önce aileler | **şartlı** | Takvime sığan tek biçim. Şartlar: (a) dil ölçülenle sınırlı ("2 tohumda fark gösterilemedi" ya da "X puan düştü"); (b) sade taban kolu eklenir (A4); (c) yarı bütçe dipnotu; (d) kişiye yazılan cezalar koşulmaz |
| 10 | Seçim ve test betiği kol başına çalışsın; tabloyu düzelt | **kabul** | Bugünkü betik bütün kollar arasından tek model seçiyor; ablasyon için yetmez |
| 11 | `lr3` ve `gerg` sonuçlarını makale sonucu ya da D62 kanıtı diye kullanma | **kabul** | Kod uzmanının bulgusuyla güçlendi: `gerg`'de D62 hiç yok |

## B6. Kullanıcının fikri: "en gergin bağ 0,97'nin üstündeyken lider ödül almazsa, almaya çalışmazsa ya da hedefinden dönerse ceza"

Ortak ceza olarak değerlendirildi. Üç parça ayrı ayrı:

| Parça | Karar | Gerekçe |
|---|---|---|
| "Ödül almazsa" | **şartlı kabul**, depozito biçiminde | Germe bedeli kesilir, aynı gerilmede ziyaret olursa ekibe geri verilir. Ortak, sağılamaz, freni cezalandırmaz. Şartlar B4-Ö4'teki gibi |
| "Almaya çalışmazsa" (0,97 üstünde ziyaretsiz her adıma küçük kesinti) | **şartlı** | Depozito tek başına ölçüldükten sonra, onun üstüne tek bayrak. Risk: lider, zincirin gerisi yetişsin diye beklerken de kesilir |
| "Fikrini değiştirirse" | **her bırakma için ret; yalnız "başka hedefe dönme" için şartlı** | 0,97'de eşik 50'de pay 1,5 pikseldir; hedef o payla alınamıyorsa kopmamanın tek yolu bırakmaktır. Her bırakmaya ceza freni cezalandırır. Projenin kendi kilit teşhisi de bunu göstermişti (`docs/2`, 24 Aralık: lideri hedefe kilitlemek başarıyı düşürdü). "Başka hedefe dönme" önce ölçülür (eğitimsiz, yarım saat) |

**0,97 eşiği hakkında dürüst not.** Eldeki ölçümde (`uyari.json`, `gerg` 48.014 modeli; bu model D62 görmedi) eşik 50 ve 100'deki 29 kopmanın yalnız 6'sında bağ, kopmadan bir adım önce 0,97'nin üstündeydi [uzman]. 0,97 eşik 50'de 0,3 adım, eşik 100'de 0,6 adım demek. Yani bu eşikle tanımlanan her bedel, en kötü hücrelerde çoğu kopmadan önce hiç devreye girmez. Fikrin özü (gergin bölgede boşa germenin ve kararsızlığın ortak bedeli) korunabilir, ama tetikleyicinin 0,97 olması en kötü hücrelere dokunmaz. Bu fikirden zor hücrelerin açılmasını beklemiyorum [kanaat]; ödül uzmanı da beklemiyor.

**Önkoşul.** D62 hiç koşmadı. Bu fikir D62'nin üstüne kurulacaksa önce D62'nin kendisinin ya da yerine geçecek "yeni rekor" biçiminin sıfırdan ölçülmesi gerekir.

## B7. Uzmanlar arası çelişkiler

| # | Çelişki | Hakem kararı |
|---|---|---|
| 1 | Ödül ve plan raporları `gerg`'i "D62'li kol" sayıp analiz ediyor; kod raporu D62'nin hiç çalışmadığını gösterdi | Kod raporu doğru (doğruladım). Ödül raporunun 3(d) maddesindeki "temiz kıyas" ve plan raporunun "düşüş D62'den mi öğrenme hızından mı" sorusu geçersiz. `sifir_s_tam` ile `gerg` aynı ayarın iki koşusudur; farkları koşudan koşuya oynamanın ilk tahminidir |
| 2 | Hafıza için üç ayrı tasarım: ölçek (orantılı kota + yarı taze, 1 milyon), plan (düz FIFO; sonra 600.000 ve grup içi FIFO), kod (600.000 isteğe bağlı) | Tek eksen: kural. Düzeyler: bugünkü ve ölçek raporunun kuralı, ikisi de 300.000'de. Kapasite ayrı ve sonraki adım. Düz FIFO yalnız ek kol |
| 3 | 1 milyonluk hafıza tek kol koşmayı gerektirir; plan iki kolu yan yana varsayıyor | Kapasite artışı ancak kural değişikliği işe yararsa ve tek kollu bir pencere ayrılarak |
| 4 | Ölçek Ö4 iadesiz cezayı adım birimine çevirmeyi öneriyor; ödül raporu bunu "yapılmasın" listesine koyuyor | Ödül raporu haklı; iadesiz bölge genişletilmez. Adım birimi gözlemde ve iadeli potansiyelde kullanılabilir |
| 5 | Ölçek Ö1 "eşdeğer: bütün ödülleri küçült" diyor; ödül raporu büyüklüklere dokunulmasın diyor | Yalnız kayıp değişir; ödül tanımı sabit kalır |
| 6 | Kod raporu D57'yi (`reach_full_share`) arşive almak istiyor; ölçek Ö5 ve plan (`y_tam15`) onu kullanıyor | D57 kalır |
| 7 | Ölçek Ö1 ve `yapi_kontrolu` §8 aynı kayıttan kısa kol öneriyor; plan "hepsi sıfırdan" diyor | Kısa sıcak başlangıçlı kol yalnız eleme için; hiçbir tabloya ve hiçbir "işe yaradı" cümlesine girmez |
| 8 | Kod raporunun yeniden düzenleme sırası ~6,5 gün; plan altyapıya 25–26 Aralık'ı ayırıp taramayı 25 Aralık akşamı başlatıyor | Taramadan önce yalnız: ayar koruması, başlatıcı, defter, test tablosu, ödül defteri. Yapısal sadeleştirme koşularla paralel, dondurma etiketinden önce; birebirliği altın çıktılarla kanıtlanırsa girer |
| 9 | Üst üste binen eğitim döngüsü bütün süre tahminlerini değiştirir; plan eski döngüye göre hesaplandı | Karar taramadan önce (S11). Kabul edilirse plan yeniden hesaplanır; edilmezse gönderimden sonraya kalır |
| 10 | Ölçek Ö7 batch'i büyütüp güncellemeyi seyreltmeyi, plan güncellemeyi sıklaştırmayı sınamak istiyor; kod raporu büyük batch'in hız kazandırmadığını ölçtü | İkisi aynı düğme. Taramada en çok bir eksen; önerim bu ekseni kopma kaybına bırakmak (B5, madde 4) |
| 11 | Karar zamanlaması için üç ayrı öneri: sıra (kod 9), olay alıcıları (ölçek Ö6), röle bandı (`yapi_kontrolu`) | Aynı kolda birleştirilmez. Eğitilmiş modeldeki ön ölçümlerin hiçbiri belirsizliği aşmıyor; düşük öncelik |
| 12 | Plan nihai tohumları 0, 1, 2 alıyor; 0 ve 1 geliştirmede kullanılıyor | Nihai tohumlar taze olur |
| 13 | Ödül Ö5b bireysel bir cezayı büyütür; kısıt kişiye özel cezayı yasaklar | Ö5b, S4 kararına bağlandı |

## B8. Uzman bulgularına hakem itirazları

Bulguları çürütmüyor; ne kadar güçlü söylenebileceklerini sınırlıyor.

1. **Sahipsiz bağ payı taban oranla düzeltilmemiş.** "5 drone'lu kopmaların %74–84'ü sahipsiz bağda" [uzman]. Ama aynı rapora göre ağaçtaki bağların zaten %63'ü (ground yok) ile %73'ü (ground var) sahipsiz. Kopmalar bağlar arasında rastgele dağılsaydı da %63–73'ü sahipsiz bağda olurdu. Düzeltilmiş okuma: sahipsiz bir bağın kopma olasılığı sahipli bağınkinin yaklaşık 2–3 katı (38/45 kopma ve bu taban oranlarıyla hakem hesabı: 2,0 ve 3,2). Bu gerçek bir risk etkeni, ama "kopmaların dörtte üçünün nedeni" değil. Ö3'ten beklenen kazanç buna göre küçültülmeli.
2. **Kopma değeri tablosu sonuca göre seçilmiş örneklerden.** "Kopmaya ≤ 10 adım kala ağın kopma değeri −0,85, gerçekleşen −7,16" [uzman]. Satırlar kopmuş bölümlerden geriye bakılarak seçildi; iyi ayarlı bir tahminci de bu seçimde gerçekleşenden küçük görünür. Sağlam olan kısım koşulsuz ölçüm: 5 drone'da ağ ortalama +2,33 bekliyor, gerçekleşen −0,06 [uzman]. Gerekli ölçüm: kalibrasyon eğrisi (ağın kopma tahmini dilimlere ayrılır, her dilimde gerçekleşen ortalamaya bakılır). Eğitim gerektirmez.
3. **Huber tek açıklama değil.** Ölçülen iyimserliğin en az iki başka adayı var, ikisi de sınanmadı: (a) en büyüğü seçmekten gelen yanlılık; aday sayısı 2 drone'da 6,7, 5 drone'da 14,8 [uzman] ve hedef ağ çevrimiçi ağı yakından izliyor (yarılanma ~139 güncelleme [uzman]), yani çift ağ ayrımı zayıf; (b) gözlemin yetmemesi. `yapi_kontrolu` §4 (b)'ye karşı bir kanıt veriyor: aynı girdilerle eğitilen küçük ağ güvenli adayı koparandan 0,89 başarıyla ayırıyor, Q'nun kopma başı 0,70. Bilgi girdide var, Q öğrenmesi çıkaramıyor. Bu Huber açıklamasıyla uyumlu ama onu kanıtlamaz.
4. **"En kötü hücre %3–7" iki belirli koşulun sonucu.** 26 koşulluk kümede "ground var + 5 drone + eşik 50" hücresi iki koşuldur. Hücre hakkındaki genel hüküm ancak 576 koşulluk testten çıkar.
5. **Ayar taramasının karar eşiği.** 3 puanlık eşik, elimizdeki tek koşudan koşuya fark tahmininin (3 ve 7 puan) içinde. Taramadan çıkan bir "kazanan", ikinci tohumla doğrulanmadan dondurulmuş yapıya gerekçe olarak yazılmaz.
6. **Fizibilite ölçümleri birbirini tutmuyor.** Aynı tür hücre için 17/20, 19/20, %56 ve 17/24 var (`docs/2`, `yapi_kontrolu`). Betikler, haritalar ve duvar durumu farklı. Hiçbiri üst sınır değil; hepsi "şu basit strateji şu kadarını yapıyor" ölçümü. B11'deki hüküm bu belirsizliği taşıyor.
7. **Hız kazancı tahmini.** Üst üste binen döngünün 1,77 kat hızı uçtan uca ölçülmedi [uzman, kendi beyanı]. Takvim bu sayıya dayandırılmaz.
8. **Plan raporundaki `gerg` düşüşü** (−1,6 puan / 4.000 bölüm, p = 0,03, yedi nokta) [uzman]. Benim baktığımda `gerg` 56.018'de %70,0'a geri çıkmış [hakem ölçtü]. Eğimi sekiz noktayla yeniden hesaplamadım; ama yedi noktalık bir p değerine hüküm bağlanmaz.

## B9. Yapılmaması gerekenler

**Kullanıcı kısıtları (değişmez):**
1. Bağlantıyı kural, veto, kalkan ya da eylem maskesiyle korumak. Lider sayısına kural koymak. Kural katmanı üstüne RL kurmak.
2. `algorithms/current.py`, `algorithms/greedy.py`, `user_algorithms/`, `simulation_app/hardware/` dosyalarını kullanmak ya da değiştirmek.
3. Drone'lara ayrı ayrı ödül ya da ceza yazmak: D55, D56, sorumluluk payı, fark ödülü. Bugünkü tek istisnayı (değişim maliyeti) kullanıcı kararı olmadan büyütmek.
4. Kural tabanlı algoritmayı tabloya koymak. Elle yazılmış zincirin sonucunu yöntem ya da karşılaştırma satırı gibi sunmak.
5. Bir eylem adayını "seçenek" diye ekleyip seçilmediğinde devreye giren yedek davranış yazmak ya da keşifte ona öncelik vermek. Bu, seçenek kılığında kuraldır.

**Bilimsel geçerlilik:**
6. Nihai test haritalarına (71005) ve nihai seçim haritalarına (71006) dondurmadan önce dokunmak.
7. Sabahki 71004 tablosunu makale sonucu saymak. 71004'e bakıp yapı değiştirdikten sonra aynı 71004'te "görülmemiş test" demek.
8. `lr3` ve `gerg` sonuçlarını makale sonucu ya da herhangi bir bileşenin kanıtı diye kullanmak. `gerg`'i "D62" diye etiketlemek.
9. Eğitim ortasında yapı, ödül ya da ayar değiştirmek. `config.json`'ı elle düzenleyip kayıttan devam ederek dal açmak.
10. Sıcak başlangıçlı kolu kanıt saymak.
11. Tek doğrulama noktasıyla, tek tohumla ya da tepe kaydıyla hüküm vermek. En iyi kaydı küçük doğrulamada seçip aynı veride raporlamak.
12. Aynı kolda birden çok değişiklik koşmak (hata düzeltmesi paketi hariç; o da katkı diye sunulmaz).
13. Koşu defterinden kötü çıkan kolu silmek; kaç kol koşulduğunu saklamak.
14. Dondurmadan sonra yapıya, ödüle, gözleme, ayara ya da koda dokunmak. "Küçük düzeltme" de buna dahil.

**Sonradan tanım değiştirme:**
15. Hedef yerleşimini (0,8 katsayısı, alan-eşit dağılım), zaman sınırı formülünü, eşik listesini ya da ana ölçütü, sonuç görüldükten sonra değiştirmek.
16. %80'i tutan hücreleri sonradan "ana ölçüt" ilan etmek. Eşik 500'ü ana ortalamaya katmak.
17. Müfredat menzilinde ve keşifle ölçülen eğitim başarısını sonuç diye raporlamak.

**İddia şişirme:**
18. "Tüm durumlarda %80" cümlesini 432 koşul için yazmak (100 harita tek tek koşul için yetmez).
19. "Mevcut yöntemlerden iyi", "en iyi sonuç" ya da kural tabanlı yöntemlere üstünlük ima eden cümleler.
20. "Bitler düzeyinde tekrarlanır" cümlesini eğitim döngüsü iki kez koşulup karşılaştırılmadan yazmak.
21. 2 tohumlu, yarı bütçeli ablasyondan "X bileşeni gereksizdir" gibi kesin dil.
22. Test tablosundaki bugünkü "Ödül ort." sütununu herhangi bir yerde kullanmak.

**Ödül tasarımı:**
23. İadesiz ceza bölgesini eşik 50'de normal dizilimi kapsayacak kadar genişletmek.
24. 0,97 üstünde her hedef bırakmaya ceza.
25. Kopma cezasını ya da başarı ödülünü körlemesine büyütmek; uzak hedefe ek ödül.
26. Geçmişe bağlı bir ödül (rekor, emanet) koyup durumunu gözleme koymamak.
27. Toparlama ödülünü (D50) germe cezasıyla birlikte açmak.
28. Yeni bir gözlem sütununu sıfırlama testi ve ablasyon olmadan nihai yapıya almak.

**Takvim ve makine:**
29. Değer ayrıştırmaya (VDN, QMIX) 31 Ocak'tan önce geçmek. Olay bazlı eşzamansız kararla büyük yeniden yazım; ayrıca "kişiye özel kredi" sınırına yakın, kullanıcı kararı ister.
30. Bugünkü yapıyla eğitimi uzatmak.
31. Aynı anda ikiden fazla eğitim; eğitim koşarken 10 işçili test.
32. Dondurma tarihini "bir deneme daha" için 6 Ocak'ın ötesine itmek.

## B10. Kullanıcıya sorulması gereken kararlar

| # | Karar | Hakemin önerisi |
|---|---|---|
| S1 | 71004 "geliştirme testi" sayılsın, nihai test 71005 ve nihai seçim 71006 mühürlensin mi? | Evet. Sabahki zincir 71004'ü zaten kullanacak |
| S2 | "%80 tüm durumlarda" hangi birimde iddia edilecek? | 18 hücre ve 17 faktör düzeyi. 432 koşul dağılım olarak |
| S3 | Dondurma günü bazı hücreler %80'in altındaysa ne olacak? "Pilot her alanda %80–90 vermeden konferans koşusu yok" şartı (23 Aralık) sürüyor mu? | Şart sürerse bildiri büyük olasılıkla gönderilemez [kanaat]. Önerim: 6 Ocak'ta eldeki en iyi yapıyla dondur, B12'deki çerçeveyle yaz; %80 hedefi tez için sürsün |
| S4 | Değişim maliyeti ortak mı yazılsın, "eylem maliyeti" diye açık istisna mı kalsın? | Karar sizin. Bugün kişiye yazılıyor (8 Aralık'taki D7 kararından beri). İki yol da savunulabilir; makalede hangisiyse o yazılmalı. Ortak yazım bir kol olarak ölçülebilir |
| S5 | "Bağı tut" eylem adayı (ölçek Ö3a) kısıt içinde mi? | Önceki onaylarınızla (D47, D52, D53, D54) aynı tür; B3'teki şartlarla denenebilir. Sınırda olduğu için sormadan eklenmemeli |
| S6 | Karar sırasını ve olay alıcılarını değiştirmek ("kime ne zaman sorulur") kısıt içinde mi? | Evet; eylemi kısıtlamıyor. Tarafsız biçimiyle (en uzun bekleyen önce) |
| S7 | Elle yazılmış zincirin fizibilite sonucu makalede yer alsın mı? | Tabloya girmez (kararınız). Metinde yer almazsa %80 altı hücrelerde "yapılabilir mi" sorusu cevapsız kalır; yer alırsa hakem "neden bunu kullanmıyorsunuz" diye sorar. İki durumda da A4'teki açık cümle şart. Karar sizin |
| S8 | Hedef yerleşimi bugünkü tanımla kalsın mı? | Evet. Kod sizin tarifinize uyuyor: en uzak erişim yarıçaplı dairede rastgele, hepsi uçta değil. Yine de 10 hedefli haritaların %97–98'inde en az bir hedef 0,7'nin ötesinde [uzman]; bu, dairede eşit dağılımın doğal sonucu. Değişecekse dondurmadan önce, gerekçesi model sonucundan bağımsız yazılarak ve eski tanım ayrı satır olarak raporlanarak |
| S9 | Karşılaştırma satırları (rastgele politika, eğitimsiz ağ, sade taban) onaylanıyor mu? | Evet; üçü de bizim kodumuz, kural tabanlı değil. Bunlarsız bildiri savunulamaz |
| S10 | Kampanya başlarında git commit ve etiket; nihai tohum 3 mü 5 mi; nihai tohumlar taze mi olsun? | Commit evet; 3 zorunlu, 5 hedef; taze |
| S11 | Bir tur gecikmeli eğitim döngüsü protokol olarak kabul edilsin mi? | Taramadan önce hazır ve ölçülmüşse evet; değilse gönderimden sonra |
| S12 | D62 bugünkü hâliyle ayrıca koşulsun mu, doğrudan "yeni rekor + depozito" biçimine mi geçilsin? | Kol bütçesi darsa doğrudan yeni biçim; bugünkü biçimin iki kusuru koddan okunuyor (tekrar ödeme, gergin röle vergisi) |
| S13 | Bildirinin kapsamı 576 koşul mu? 10 drone ve 20 hedef teze mi kalıyor? | 576; gerisi tez |
| S14 | Çoklu ziyaret parametreleri (3 ziyaret, 100 adım bekleme) teyit ediliyor mu? | `docs/2`'de açık soru olarak duruyor |
| S15 | `docs/3_YAPI_NASIL_ISLIYOR.md` ve `tools/sorun_izle.py` yeniden üretilsin mi? | Yapı belgesi dondurma günü yeniden yazılmalı; yöntem bölümünün kaynağı o |

## B11. "%80 tüm durumlarda": hüküm

**Bugünkü yer** [hakem ölçtü; 26 koşulluk doğrulama, keşifsiz, son üç ölçüm]:
- Ana ölçüt: `lr3` %70,8, `gerg` %65,7.
- %80 ve üstü hücre: `lr3` 13/18, `gerg` 10/18.
- 576 koşulda, test haritalarında, ε = 0,05 ile bugünkü yapı hiç ölçülmedi. Sabahki tablo ilk ölçüm olacak.

**Üç grup** [kanaat; dayandığı ölçümler yanında]:

| Grup | Hücreler | Bugün | Görüş |
|---|---|---|---|
| Ulaşılır ya da korunur | 2 drone'lu bütün hücreler; ground yok + 3 drone; ground yok + eşik 100/200; ground var + eşik 100/200 + 2–3 drone | `lr3`'te %83–100 | Büyük olasılıkla. 576 koşulda birkaçı sınıra yakın düşebilir |
| Belirsiz | ground yok + 5 drone + eşik 50; ground var + 3 drone + eşik 50; ground var + 5 drone + eşik 200 | %47–62; %33–50; %57–67 | Yapısal bir iyileşmeyle mümkün; garantisi yok |
| Düşük olasılık | ground var + 5 drone + eşik 100; ground var + 5 drone + eşik 50 | 5–8/60; 1/60 | 3–6 Ocak'a kadar %80 beklemiyorum |

**Son grup için gerekçe (hepsi ölçüm):**
1. Ziyaret başına kopma tehlikesinin 5,5–22 kat düşmesi gerekiyor [uzman]. Bu bir ayar farkı değil, büyüklük sırası.
2. Bu hücreler 21 Aralık'tan beri çok koşullu (26 ve üstü) her koşuda tam menzilde %0–17'de kaldı (`docs/2` günlüğü: `gece_kucuk`, `kucuk_v6f`, `ana_v6g_*`, `ground5_*`, `sifir_*`). Tek istisna aşağıdaki 6 koşulluk pilot.
3. Bu hücrelerde %80'in ulaşılabilir olduğu gösterilmedi. Aynı röle hareketlerini kullanan basit betik tam menzilde 24 haritanın 17'sinde (ground var, eşik 50, 5 drone, 10 hedef; %71, Wilson %51–85) ve 18'inde (eşik 100, 5 drone, 3 hedef, çoklu; %75, %55–88) bitirdi (`yapi_kontrolu` §2). Bu üst sınır değil; ama elimizde bu iki koşulda %80'i geçen hiçbir strateji yok.
4. Eşik 50'de fiziksel pay 1–2 adım. Eşit aralıklı zincirde bağ başına pay 2,2–2,8 adım [uzman]; drone adımda eşiğin %10'unu gidiyor.
5. Kalan süre: dondurmaya 10–13 gün, kol başına 6 saat, aynı anda iki kol.

**Umut veren tek emsal:** `pilot_v6f` (6 ground'lu koşul, sıfırdan) eşik 100, 5 drone, 10 hedefte 12.000–29.000 bölüm arasında %65–95'e çıktı, sonra %15–55'e geriledi (`docs/2`). Yani eşik 100 hücresi umutsuz değil; sorun onu tutmak ve 26 koşulluk kümede yeniden üretmek. Eşik 50 + ground + 5 drone için hiçbir olumlu emsal yok.

**Toplam ana ölçütün %80'i geçmesi** mümkün ama güvence yok [kanaat]. Bugünkü düzeyden yaklaşık 10 puan ister; bunun çoğu 5 drone'lu hücrelerden gelmek zorunda.

**Hükmümü değiştirecek gözlemler:** (a) kopma kaybı değişince kalibrasyon eğrisinin düzelmesi ve sıfırdan bir kolun ground var + 5 drone + eşik 100 hücresini 30.000 bölümde %50'nin üstüne çıkarması; (b) herhangi bir stratejinin eşik 50 + ground + 5 drone hücresinde en az 100 haritada %80'i geçtiğinin gösterilmesi.

**Hedef hakkında.** Hedefi düşürmeyi önermiyorum. Hedef çalışmayı yönlendirsin; iddia ölçülen olsun. Asıl risk, hedefe ulaşmak için dondurmayı ertelemek. Dondurma kayarsa üç tohum ve ablasyon gider; o zaman %80 çıksa bile bildiri savunulamaz.

## B12. Hedefe ulaşılamazsa: başarısızlık makalesi olmadan dürüst çerçeve

**Çerçeve: çalışma zarfı.** "Kalkan olmadan, ortak ödülle öğrenen tek ağ, şu zarfın içinde %80'in üstünde çalışır; zarfın sınırı şu iki nicelikle tahmin edilir."

Bunu başarısızlık makalesinden ayıran dört olumlu sonuç (hepsi ölçülmek zorunda):
1. **Sade tabana göre kazanç.** Eklentisiz paylaşımlı DQN ile tam yöntem arasındaki fark. Tarihsel işaret güçlü (eski yapı zor 6 koşulda %0–3, `docs/2`) ama aynı protokolle yeniden ölçülmeli.
2. **Genelleme.** 26 (ya da 72) koşulda eğitim, 576 koşulda ve görülmemiş haritalarda test.
3. **Ablasyonla desteklenen yapı taşları.**
4. **Ölçek yasası.** Başarı ≈ r^V ve "kopmaya kalan adım" payı; hangi hücrenin neden zarfın dışında kaldığını önceden söyleyen sayısal bir bağıntı. Bu, "olmadı" demek değil, "nerede olur, nerede olmaz, neden" demektir.

**Özetin iskeleti (sayılar yerine yer tutucu):** "... 576 koşulun ana ölçütünde %A başarı; 18 hücrenin B'sinde %80'in üstünde. Kalan hücrelerde başarı, ziyaret başına güvenilirlik r ile r^V'yi izler; ... bileşeni çıkarıldığında ana ölçüt C puan düşer."

**Çerçeveyi dürüst tutan üç şart:**
1. İddia birimi (18 hücre, faktör düzeyleri) ve ana ölçüt test görülmeden yazılır. Zarfın sınırı sonuca bakılarak çizilmez; bütün hücreler aynı tabloda, başarısız olanlar da adlarıyla durur.
2. Karşılaştırma satırları (rastgele politika, eğitimsiz ağ, sade taban) açıkça aşağıda olmalı. Bir hücrede eğitimsiz ağ da yüksek alıyorsa o hücre "başarı" diye sayılmaz, "beceri ölçmüyor" diye not edilir.
3. Kapsam daraltılacaksa (örneğin eşik 50'yi "zorlu uç" satırına almak) bu dondurma günü, nihai test görülmeden ve makalede "kapsam geliştirme verisine bakılarak belirlendi" cümlesiyle yapılır. Projenin 21 Aralık tarihli kendi gerekçesi var (eşik 50'de bir adım eşiğin %10'u; `docs/2` §4.1), ama 23 Aralık'ta ana ölçüt 50 / 100 / 200 olarak belirlendi (K15). Geri dönmek kullanıcı kararıdır ve sonuç görüldükten sonra yapılamaz.

**Bu çerçeveyle de yazılamayacağı durum:** tam yöntem, sade tabanı ve eğitimsiz ağı beceri ölçen hücrelerde açıkça geçemiyorsa. O durumda ICHORA'ya gönderim önermem; çalışma tezde sürer.

**Bildiri ile tez ayrımı.** Bildiri, dondurulmuş protokolün anlık görüntüsüdür. Tez, D1–D62'nin tamamını, olumsuz denemeleri ve dondurmadan sonraki iyileştirmeleri taşır. %80 hedefi tez için açık kalabilir.

## B13. Hakemin onayladığı sıra

1. **Sabah.** Zincirin tablosu "geliştirme testi (71004), `gerg` = D62'siz ikinci koşu" diye etiketlenir. Karar: S1, S2, S3, S4, S9, S10.
2. **Altyapı (taramadan önce).** Ayar koruması; başlatıcı, `kod.json` ve koşu defteri; sabit turlu test ve v3 ödül sütunu; ödül defteri ve bileşen kaybı kaydı.
3. **Eğitimsiz ölçümler.** Salınım; eğitim ve test tekrarı; sütun sıfırlama; karar marjı; kopma değeri kalibrasyon eğrisi; taban oranlı sahipsiz bağ; 0,97 üstünde bırakma sonrası kopma; rastgele politika ve eğitimsiz ağ satırları (geliştirme haritalarında).
4. **Ayar taraması (E1), gözden geçirilmiş faktörlerle:** hafıza kuralı, öğrenme hızı, kopma kaybı, hedef ağ hızı. İlk kol aynı zamanda bugünkü yapının temiz, sıfırdan referansıdır.
5. **Yapı adayları, öncelik sırasıyla, her biri tek değişiklik ve sıfırdan:** (1) ekip tehlikesi gözlemi ve "sonrası" sütunları; (2) onaylanırsa "bağı tut" adayı; (3) çoklu ziyaret düzeltmeleri; (4) röle noktası ve tutarlılık düzeltmeleri; (5) yeni rekor + depozito; (6) karışık menzil; (7) değişim maliyeti ortak yazım (onaylanırsa). Bütçe daralırsa düşecekler: iadeli adım potansiyeli, hızlı geri dönüş cezası, karar sırası, olay alıcıları, bugünkü biçimiyle D62.
6. **İki tohumlu doğrulama, sonra dondurma (3 Ocak; en geç 6 Ocak).** Ön kayıt yazılır.
7. **Nihai:** 3 taze tohum, seçim (71006), test (71005); karşılaştırma satırları; aile ablasyonları; sonra tekler ve ek tohumlar.

---

## Ek. Bu turda yazılan betikler

İkisi de salt okunur, tek süreç, birkaç saniye; proje kökünden `.venv/bin/python` ile.

- `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/hakem_cfg.py`: kayıt dosyalarındaki ajan ayarı ile `config.json` karşılaştırması (`gerg`: 3 kayıt; `lr3`: 1 kayıt).
- `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/hakem_val.py`: `val.csv`'den ana ölçüt serisi, son üç doğrulamada hücre bazında başarı ve Wilson aralıkları.

Scratchpad klasörü yeniden başlatmada silinebilir; kalıcı olmaları istenirse proje içine taşınmalı (bu turda mevcut klasörlere dosya eklenmedi; yalnız `docs/ekip/` altına bu rapor yazıldı).
