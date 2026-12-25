# 6 — Bağımsız doğrulama raporu

25 Aralık 2026, 00:30. Rol: bağımsız doğrulayıcı. Dört uzman raporundaki (`1_KOD_SADELESTIRME.md`, `2_OLCEK_ANALIZI.md`, `3_ODUL_ANALIZI.md`, `4_KOSU_PLANI.md`) en önemli olgusal iddiaları çürütmeye çalıştım.

**Nasıl çalıştım.** Kodu kendim okudum, CSV dosyalarını kendim saydım, kayıt dosyalarını kendim açtım. Simülasyon koşturmadım. Her komut tek süreçti ve 60 saniyenin altında kaldı. Mevcut hiçbir dosyayı değiştirmedim, hiçbir süreci başlatıp durdurmadım; iki eğitim 00:00'da koşuyordu (`lr3` 64.404, `gerg` 57.068 bölüm). Yazdığım tek proje dosyası bu rapor. Betiklerim: `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/dog/` (d1–d12).

**Sonuç etiketleri.** DOĞRU = kendi sayımım ya da kod okumam aynı sonucu verdi. KISMEN = sayı doğru ama yorum ya da kapsam hatalı, ya da sayının bir kısmı tutmuyor. YANLIŞ = iddia veriyle ya da kodla çelişiyor. DOĞRULANAMADI = simülasyon gerektirdiği için ya da veri olmadığı için sınayamadım.

---

## 0. En önemli sonuçlar

1. **`gerg` kolunda D62 gerçekten hiç çalışmadı (kod raporu haklı).** `runs/sifir_s_tam_gerg/model/` altındaki `latest.pt` (bölüm 56.018), `oyuncu.pt` ve `val_0024002.pt` … `val_0056018.pt` kayıtlarının hepsinde ajan ayarı `v3_stretch_frac = 0.0`, `stretch_event = False`. `config.json`'da 0.5 ve True yazıyor. Eğitici devamda ajanı kayıttan kuruyor (`experiments/pilot.py:281-284`, `algorithms/reinforcementagent.py:1574-1580`), işçiler de aynı kaydı okuyor (`experiments/mufredat.py:101-106`).
2. **Bu bulgu ödül ve plan raporlarının bir bölümünü geçersiz kılıyor.** Ödül raporu `gerg`'i "D62 var" diye, plan raporu `lr3` ile `gerg` farkını "öğrenme hızı, D62, işçi sayısı" diye yazıyor. Fiilen D62 farkı yok. `sifir_s_tam` ile `gerg` kıyası bir D62 kıyası değil, aynı ayarın iki koşusu.
3. **`lr3` ile `gerg` arasında raporlarda geçmeyen bir fark daha var: bellekteki kod sürümü.** `lr3` kayıtlarında D62'nin iki alanı hiç yok, `gerg` kayıtlarında var (değerleri 0.0 ve False). Yani `lr3` süreci D62 yazılmadan önceki kodla, `gerg` süreci sonraki kodla çalışıyor. İki sürümün `s_tam` yolunda birebir aynı davrandığını doğrulayamadım; arada commit yok.
4. **Test tohumu 71004 "hiç kullanılmadı" iddiası tam doğru değil.** 24 Aralık 11:40'ta zincirin duman denemesi 71004 haritalarında 6 bölüm, 71003 haritalarında 12 bölüm koşmuş (`/private/tmp/claude-501/s/922264864103/scratchpad/hat/out/test/tablo.csv`; `zor` kümesi, tur 0, eğitimsiz duman modeli). Hiçbir kararı etkilemedi, ama makalede "hiç kullanılmadı" cümlesi bu notla birlikte yazılmalı.
5. **`gerg` kolundaki "düşüş" (p = 0,03) yeni ölçümle kayboldu.** Plan raporu yazıldığında 7 nokta vardı (eğim −1,64 puan / 4.000 bölüm, p = 0,030; yeniden hesapladım, aynı). 56.018 ölçümü %70,0 geldi; 8 noktayla eğim −1,02, p = 0,10. `lr3`'te 64.000 ölçümü %67,1; plato sürüyor (10 nokta, eğim −0,11, p = 0,76).
6. **Ölçek raporunun kök neden sıralamasına karşı bir kanıt var.** Eski `pilot_v6f` kolu (varyant `v6f`, 6 ground'lu koşul, 22 Aralık) aynı Huber kaybı, aynı ortak ödül büyüklükleri ve aynı temel hareket kurallarıyla eğitildi; bugünkü yapıdan eksiği D49, D52–D54, D58 ve D59. Bu kol "ground var + eşik 100 + 5 drone + 10 hedef" koşulunda tam menzilde doğrulamada %70–75 almış (`runs/pilot_v6f/val.csv`, 14.400–36.000 arası, ölçüm başına 20 harita; sonra geriliyor). Bugünkü iki kol aynı koşulda %17. Demek ki Huber sıkışması ve "sahipsiz bağ" bu hücreyi tek başına kapatmıyor; koşul karışımı, hafıza payı ve müfredat daha güçlü aday. Eşik 50 için böyle bir karşı kanıt yok (o kolda eşik 50 koşulu yoktu).
7. **"Sahipsiz bağ" sayımları doğru, ama tanım dar.** Üç ölçüm de (38/45, 31/41, 23/31) yalnız "takipçi ile kendi lideri" bağını sahipli sayıyor. Oysa relay kuralı relay ile taban düğümü ve aynı liderin komşu relay'leri arasındaki aralığı da sınırlıyor (`reinforcementagent.py:435-466`, `hold` parametresi). Bu bağlar "sahipsiz" diye sayılmış. Üç ölçümün tutarlı çıkması tanımı doğrulamaz; üçü de aynı tanımı kullanıyor.
8. **Ölçek raporundaki ilişkiler koşul içi; koşullar arası karışıklık değil.** Değişim hızı ile kopma ilişkisini koşul içinde yeniden kurdum, sürüyor. Kopma değerinin kopma yaklaşırken değişmediğini aynı bölümün içinde de sınadım, tutuyor. İki istisna: "aynı model, yalnız eşik değişince" tablosu ve eski tam çapraz koşudaki ortam tablosu (aşağıda).
9. **Koşu planının süre hesapları `egitim.log` ile tutarlı, ama başka yüke çok duyarlı.** Aritmetik doğru. Yalnız iki kol koşarken (18:17 sonrası) saatlik hız `lr3`'te 5.300–5.800, `gerg`'de 5.000–5.700 bölüm/sa; planın 5.100–5.600 varsayımı tutuyor. Ama 15:00–18:17 arasında üçüncü kol ve teşhis koşuları varken hız 2.200–4.700 bölüm/sa'e düştü. Yani 474 kol-saatlik bütçe "iki kol, başka ağır iş yok" şartına bağlı.
10. **Tek tohumlu 3 puanlık karar eşikleri zayıf.** Aynı ayarın iki koşusu (`sifir_s_tam` ve `gerg`; fark işçi sayısı ve kod sürümü) 28.000. bölümde %62,9 ve %70,0 verdi: 7,1 puan. Planın E1 ve Y kollarındaki "+3 puan" kuralı tek tohumla bu farkın altında.

---

## 1. Kod raporu (`1_KOD_SADELESTIRME.md`)

| # | İddia | Sonuç | Kanıt (kendi ölçümüm) | Düzeltme |
|---|---|---|---|---|
| K1 | `gerg` kolunda D62 hiç çalışmadı | DOĞRU | `d1_cfg.py`: `gerg` `latest.pt`, `oyuncu.pt`, `val_0024002.pt`, `val_0052016.pt`, `val_0056018.pt` → 0.0 / False. `config.json` 0.5 / True. Kod yolu: `pilot.py:281-284`, `reinforcementagent.py:266-269`, `:1574-1580`, `mufredat.py:101-106`, `model.py:72-73`. `config.json`'daki ajan yalnız `pilot.py:291-293`, `:389`, `:393`, `:395`'te kullanılıyor | – |
| K2 | 33 koşuda kayıt ile `config.json` yalnız iki koşuda ayrışıyor; `lr3` öğrenme hızı çizelgesi sayesinde doğru çalışıyor | DOĞRU | Uzmanın `ck_all.py` betiğini yeniden koştum: 31 koşu farksız, fark yalnız `gerg` (D62 alanları) ve `lr3` (`lr` 3e-4 / 1e-4). `lr3` `latest.pt` (bölüm 64.000) optimizer hızı 5,0225e-5 = 1e-4 + (3e-5 − 1e-4) × 64.000/90.000 | – |
| K3 | `gerg`, `sifir_s_tam`'ın 3 işçili tekrarı; ana ölçüt 58,8 / 62,1 ve 62,9 / 70,0 | DOĞRU | İki `config.json` arasında fark yalnız ad, varyant etiketi ve işçi sayısı. `val.csv` (240 bölüm): `sifir_s_tam` 24.000'de %58,8, 28.000'de %62,9; `gerg` 24.002'de %62,1, 28.004'te %70,0 | Eksik: iki süreç farklı kod sürümüyle bellekte (bkz. §0 madde 3) |
| K4 | Test tablosundaki "Ödül ort." v2 ödülü | DOĞRU | `experiments/episode.py:162-164` `team_reward` + `switch_penalty`; `tools/tablo_kosusu.py:11`, `:68`. `sonuclar/tablo_ana_v6g_pilot/tablo.csv`: 11.520 bölümün 7.556'sı başarılı, en büyük `reward_total` 2,906 | – |
| K5 | `widen_learner` ortaya giren sütunda ağırlıkları yanlış sütuna taşıyor | DOĞRU (mekanizma) | `d9_widen.py`, `lr3` `val_0056000.pt`: `s_tam` → `s_tam` + `v3_carry_frac`. `tension` sütunu 46'dan 48'e gidiyor; yeni ağda 48. sütunun ağırlıkları 0, eski `tension` ağırlıkları (mutlak toplam 34,3) yeni `carry` sütununda (46). Test (`tests/test_v6.py:514-535`) yalnız sona eklenen durumu sınıyor | "En büyük Q farkı 3,36" sayısını yeniden ölçmedim |
| K6 | Relay noktası üç yerde hesaplanıyor, güncelleme formülü farklı | KISMEN | Kod doğru: aday özelliği `reinforcementagent.py:1073-1084` ve `VirtualRoles.apply` `:1245-1255` alt ağacı dışlamıyor; `model.py:477-489` dışlıyor | "%8,1'inde 10 pikselden fazla fark" simülasyon ölçümü; yeniden üretmedim |
| K7 | Sıralı kararda öncelik Q'ya göre; en uzun bekleme 123 adım | KISMEN | Mekanizma doğru: `model.py:323-331`; karar veremeyen drone'un `last_decision` değeri güncellenmediği için `event_max_wait` devreye girmiyor | 123 adım ve %1,8 sayıları simülasyon ölçümü; yeniden üretmedim |
| K8 | Tur 2,81 sn = 1,22 + 1,59; tur başına 82,3 güncelleme; `gerg` 2,20 / 1,03 | DOĞRU | `d4_hiz.py`: `lr3` doğrulamasız 92 aralıkta tur 2,83 sn; en uzun bölüm ortalaması 1,21 sn; dört işçinin toplamı 2,53 sn; tur başına 82,2 güncelleme. `gerg` 2,24 sn / 1,02 sn | – |
| K9 | Öğrenme ile oynatmayı üst üste bindirmek 5.290 → ~9.300 bölüm/sa | KISMEN | Taban makul: 5.290 kümülatif hız; iki kol yan yana kararlı hız `lr3`'te 5.300–5.800 bölüm/sa (18:17 sonrası saatlik pencereler). Oran hesabı (2,81 / 1,59 = 1,77) aritmetik olarak doğru | Kazanç ölçülmedi; uzman da "tahmin" diyor. Öğrenme ile oynatma aynı anda işlemci paylaşınca ikisinin de yavaşlaması hesaba katılmamış |
| K10 | `VARIANTS` 23 varyant, 323 anahtar-değer | DOĞRU | `d9_widen.py`: 23 ve 323. `AgentConfig` 63 alan | "43 anahtarla yazılabilir" kısmını sınamadım. `getattr(cfg…)` sayımım 42 (29 + 13); uzman 43 diyor |
| K11 | `tools/replay.py` pilot koşularını oynatamıyor | DOĞRU | `tools/replay.py:39-53` `iter_XXXX/.../episodes.parquet` ve `master_seed` bekliyor | – |
| K12 | Ana süreç 1,8 GB, işçi ~265 MB | DOĞRU | `ps` (23:58): 1.806 MB ve 1.794 MB; işçiler 268–279 MB | – |
| K13 | `reach` ground'suz koşullarda etkisiz ama yazılıyor; ortalama 0,912 / 0,915 | DOĞRU | `runs/sifir_s_tam_lr3/durum.json`: `yok\|50\|5\|3` 0,35; `yok\|50\|5\|10` 0,45; tüm koşullar 0,912; yalnız ground'lu 0,915 | – |
| K14 | `gerg/model/val_0024000.pt`, `lr3` dosyasının kopyası | DOĞRU | md5 aynı (`3d961838…`) | – |
| K15 | Sabahki test zinciri geçerli kalır | KISMEN | Test kaydın kendi ayarıyla koşar; bu doğru. Ama `lr3` süreci eski kodla bellekte çalışıyor, test diskteki kodla koşacak. İki sürümün `s_tam` yolunda aynı olduğunu doğrulayamadım | Eğitimler bitince bir doğrulama ölçümü diskteki kodla tekrar edilip `val.csv` ile karşılaştırılmalı |

---

## 2. Ölçek raporu (`2_OLCEK_ANALIZI.md`)

| # | İddia | Sonuç | Kanıt (kendi ölçümüm) | Düzeltme |
|---|---|---|---|---|
| O1 | Hata kütlesi: `lr3` %64 / %18 / %10 / %6; `gerg` %53 / %17 / %15 / %13 | DOĞRU | `d2_val.py`: `lr3` 52.000/56.000/60.000, 720 bölüm, 200 hata (176 kopma, 24 süre aşımı); `gerg` 44.012/48.014/52.016, 246 hata. Paylar birebir | – |
| O2 | Eski tam çapraz koşuda ground'lu koşullarda dört ortam aynı: %92 / %26–28 / %10–11 | KISMEN | `d8_fak.py`, `runs/ana_v6g_bilgi/val.csv`, 120.024 sonrası 4.608 bölüm: sayılar birebir. Ama ground'lu 432 dörtlünün %71'inde dört ortam birebir aynı sonucu (başarı ve adım sayısı) veriyor, %97'sinde başarı aynı | Dört ortam dört bağımsız ölçüm değil; aynı 2 haritanın kopyası. "Ortam etkisi yok" sonucu bu veride neredeyse tanım gereği. Bugünkü model için 576 koşullu testle yeniden kurulmalı |
| O3 | Başarı ≈ r^V; r hedef sayısıyla değişmiyor | DOĞRU | Aynı betik: `yok, 2` 0,971 / 0,987 / 0,971 → %92 / %94 / %75; `var, 5` 0,664 / 0,775 / 0,768 → tahmin %29 / %28 / %7, gerçek %23 / %25 / %2 | r ve başarı aynı veriden; süre aşımı az olduğunda eşitlik kısmen yapısal. "Tehlike 5–22 kat düşmeli" aritmetiği doğru |
| O4 | Ağın kopma değeri kopma yaklaşırken değişmiyor (−0,85 / −0,87 / −0,85 / −0,75; başarılı −0,17) | DOĞRU | `d6_sim.py`, uzmanın ham `sim_*.json` dosyaları (`lr3` `val_0056000.pt`, 248 bölüm, 39.128 karar): aynı sayılar; −3'ün altı %0,14. Ek sınama: kopan 44 bölümün her birinde "kopmaya ≤ 10 adım" ile "> 100 adım" farkı ortalama 0,00 | Tek model, 45 kopma (5 drone). `gerg`'de tekrarlanmadı |
| O5 | Sıkışmanın nedeni Huber (δ = 1) | DOĞRULANAMADI | Formül doğru (türevle `−p/(1−p)` çıkıyor). Ama "ölçülen değer eğriye oturuyor" bir kanıt değil: p serbest seçilmiş. Karşı kanıt: `pilot_v6f` aynı kayıpla (Huber 15 ve 23 Aralık commit'lerinde de var) "ground var + 100 + 5 drone + 10 hedef"te %70–75 almış | Uzman da "tahmin" diyor. Öncelik 1'e konması kanıtın gücünü aşıyor; önce ucuz sınama yapılmalı |
| O6 | Hafıza: en zor koşulun geçişlerinin %1,4'ü giriyor; her koşulun gradyan payı sabit %3,85 | DOĞRU | `d3_bolum.py`, `lr3` 20.108–62.355: 6.993.986 karar anı; güncelleme × 8 / karar anı 0,994; 5 drone bölümlerin %62,7'si, geçişlerin %82,9'u. `çoklu, var, 50, 5, 5` 811.493 geçiş → 11.538 / 811.493 = %1,4. En az üreten koşul 17.232 geçiş > kota 11.538; yani bütün kovalar dolu, pay eşit. Kod: `reinforcementagent.py:1402-1430`, `butceli.py:103` | Canlı hafıza içeriği kayda yazılmıyor; uzman da belirtmiş. Başarıya etkisi ölçülmedi |
| O7 | 5 drone'lu kopmaların %74–84'ü "kuralın korumadığı" bağda | KISMEN | Sayımlar doğru: `sim_*.json` 38/45; `yapisal2.json` 31/41; `gui_ornek.json` 23/31. Ama tanım yalnız "takipçi ile kendi lideri". `compute_relay_point` (`:435-466`) relay ile taban düğümü ve aynı liderin komşu relay'leri arasını `hold × eşik` ile sınırlıyor; bu bağlar sahipsiz sayılmış. 45 kopmada sahipsiz sayılan uçlar: lider–relay 14, slave–ground 6, relay–slave 5, lider–lider 4, lider–ground 2, serbest–lider 2, serbest–relay 2, relay–relay 2, lider–slave 1 | Geniş tanımla (relay–taban ve kardeş relay bağları sahipli) yeniden sayılmalı. Ö3'ün beklenen etkisi buna bağlı |
| O8 | Kopan bağın ucundaki drone'a 45 kopmanın 40'ında son 4 adımda soruldu | DOĞRU (yaklaşık) | `d10_sim2.py`: 38/45 (son 4 adım), 44/45 (son 10 adım). Fark sınırın dahil edilip edilmemesinden | – |
| O9 | "Aynı model, yalnız eşik değişince" 1000 adımda kopma 3,11 / 0,60 / 0,38 / 0 | KISMEN | Sayılar birebir. Ama her eşikte koşullar farklı: eşik 50'de çoklu-5 hedef ve tek-10; eşik 100'de çoklu-3 ve tek-10; eşik 200'de çoklu-3 ve tek-5; ortamlar da farklı | "Yalnız eşik" doğru değil. 26 koşulluk tasarımda eşik etkisi hedef sayısı ve ziyaret tipiyle karışık |
| O10 | Değişim hızı ile kopma koşul içinde ilişkili (0,46 / 0,70 / 1,33) | DOĞRU | `d7_cirp.py`, eğitim son 20.000 bölüm, koşul içi üçe bölme: `lr3` 5 drone 0,52 / 0,79 / 1,61; en az 150 adımlık bölümlerde kopma oranı %23 / %37 / %61. Karar anı başına değişimle bölünce de %22 / %38 / %61. `gerg` %19 / %28 / %53 | Koşullar arası karışıklık değil. Ama koşul içinde bölüm uzunluğu ile değişim hızı −0,49 (`lr3`) ve −0,64 (`gerg`) korelasyonlu; kısa bölümler "1000 adımda" ölçüsünü şişiriyor. Yön belirsiz (uzman da söylüyor) |
| O11 | Dallanma katsayısı 5 drone'da 2,4 | KISMEN | Paylar doğru: başka drone'un değişiminden sonra sorulan karar %28 / %50 / %80; o kararlarda değişim %45 / %48 / %66 | "2,4" ölçülmüş bir çoğalma değil, (n − 1) × değişim olasılığı formülü. Sıralı kararda adım başına tek drone karar verdiği için gerçek çoğalma bu kadar olamaz |
| O12 | Zor hücreler 0,65–0,80 menzilde kilitli; o menzilde eğitim başarısı %17 / %45 / %31 | DOĞRU | `egitim.log` MENZIL satırları birebir (12.792, 19.788, 13.292, 35.424, 26.988). Eğitim başarısı güncel son 10.000 bölümde %12 / %43 / %25 / %48 / %47 (rapor %17 / %45 / %31 / %52 / %46; pencere kaydı) | – |
| O13 | İlk 20 adımda kopma %2,0 / %4,5 (`lr3`), %10,0 / %6,9 (`gerg`); ortanca kopma adımı 195 ve 80 | KISMEN | İlk 20 adım: %1,8 / %4,1 ve %10,0 / %6,7 (yeni ölçümlerle). Ortanca 195 ve 80 yalnız "ground var + eşik 50 + 5 drone" hücresi için doğru | Ana ölçütteki bütün kopmalarda ortanca `lr3` 319, `gerg` 195 adım. Metin bunu ayırmıyor |
| O14 | 5 drone 8.000'de %54, 60.000'de %51 | DOĞRU | `val.csv`: 54 → 51; 64.000'de 48 | – |
| O15 | 0,97 eşiği kopmadan bir adım önce 5/16, 1/13, 3/3 | DOĞRU | `uyari.json`: aynı. Model `gerg` `val_0048014.pt`; bu model D62'siz | – |
| O16 | En kötü hücrelerde eğitim menzili 0,91 değil 0,65–0,70 | DOĞRU | `durum.json`: `var\|50\|5\|5` 0,65; `var\|50\|5\|10` 0,70 | – |
| O17 | En uzak hedef ÷ (drone × eşik): eşik 50'de 0,72–0,78; eşik 200 + 5 drone'da 0,47–0,58 | DOĞRU (yaklaşık) | `d12_geo.py`, 10 doğrulama dünyası (71002): eşik 50, 5 drone 0,76 / 0,78 / 0,78; eşik 200, 5 drone 0,51 / 0,54 / 0,57. Uzman 60 dünya kullanmış | – |
| O18 | Daha uzun eğitim bu yapıda zor hücreleri açmaz | KISMEN | `lr3` platosu doğru (aşağıda P6). Ama "bu yapıda" genellemesi `pilot_v6f` verisiyle çelişiyor: daha sade bir yapı, 6 koşulla, aynı hücrede %70–75 | Doğru ifade: "bu koşul karışımı, hafıza ve müfredat ayarıyla açmaz" |

---

## 3. Ödül raporu (`3_ODUL_ANALIZI.md`)

| # | İddia | Sonuç | Kanıt (kendi ölçümüm) | Düzeltme |
|---|---|---|---|---|
| R1 | Ödül sıralaması her durumda doğru; L = 550, 110. adımda −8,0 / −6,19 / −1,88 | DOĞRU | `model.py:648-659`, `config.json` sabitleri: kopma −(1 + 1 + 7,5k). İndirimli toplamı elle yeniden hesapladım: durma 5,39 + 0,80 = 6,19; gezinme 1,08 + 0,80 = 1,88. Deneme eşiği formülü de doğru (%63 ve %50) | – |
| R2 | γ, 5 adımlı getiri, parça birleştirme doğru | DOĞRU | `model.py:536-548`, `:556-576`, `:726-730`; `reinforcementagent.py:1513-1520`. Hata bulmadım. Aday listesi geçersizleri üretimde eliyor (`:958-1000`) | – |
| R3 | Değişim maliyeti 5 drone'lu koşullarda bölüm başına 2,16–6,40; doğrulamada 12,25 | DOĞRU | `d3_bolum.py`, `gerg` eğitim 45.543–55.543 (10.001 bölüm): 13 koşulda 2,16–6,40. `d2_val.py`, `lr3` doğrulama çoklu, var, 100, 5 drone, 3 hedef: 221 değişim = 12,25 | – |
| R4 | Başarılı bölümlerde ziyaret başına değişim 2 drone 1,8–2,9; 5 drone ground'lu 9,2–12,0 | DOĞRU | Aynı betik: 2 drone 1,8–2,9; 3 drone 2,3–5,0; 5 drone ground'lu 9,1–12,0. Karar anı başına değişim 0,40 / 0,40 / 0,49 | – |
| R5 | Değişim maliyeti yalnız değiştiren drone'a yazılıyor | DOĞRU | `model.py:726-730` ve dosya başı satır 17 | Kullanıcı kararı gerekir (bkz. §6) |
| R6 | Değişim sayısı ödüle değil eğitim dağılımına (D61) tepki veriyor: 57 → 117–136 | KISMEN | `val.csv`, 5 drone'lu doğrulama bölümleri (eşik 500 dahil): 20.000'de 62; 24.000'de 116 / 129 / 140 (üç kol) | 20.108'de D61 ile aynı anda hafıza da boşaldı (üç kol da yeniden başlatıldı). Artış D61'e tek başına bağlanamaz |
| R7 | Zor dört hücrede doğrulamada kopma %63–97; süre aşımı `gerg`'de %0–3 | DOĞRU | `d2_val.py`: `gerg` kopma %97 / %93 / %87 / %83, süre aşımı %0 / %0 / %3 / %0; `lr3` %97 / %93 / %63 / %80 | – |
| R8 | D62 eşik 50'de kopmayla aynı adıma düşüyor: 16 kopmanın 9'unda bağ en çok 1 adım 0,9 üstünde | KISMEN | `uyari.json`: 16 kopmanın 9'unda en çok 1 adım, 3'ünde hiç. Sayı doğru | Ölçülen model D62'siz eğitildi. Bu, D62 altındaki davranış değil; D62'nin tasarım hesabı olarak geçerli |
| R9 | "Temiz kıyas: `sifir_s_tam` (D62 yok) ile `gerg` (D62 var)" | YANLIŞ | Sayılar doğru (%59 / %62, %63 / %70). Ama `gerg`'de D62 yok (K1). Kıyas aynı ayarın iki koşusu | Raporun 2.1'deki "`lr3` aynı ödülü kullanır, yalnız D62 satırı yoktur" cümlesi, 3(d) madde 5 ("çekingenlik görülmedi") ve madde 7 düzeltilmeli. Doğru cümle: D62 hiç denenmedi |
| R10 | Çoklu ziyarette yaklaşma potansiyeli sızdırıyor | DOĞRU (kod) | `simulation_core/engine.py:346-358`: hedef durumları adım başında güncelleniyor, sonra bağlam kuruluyor. `model.py:604-616`, `:649`: Φ "ziyaret edilebilir" hedeflere bakıyor. İki adım arasındaki fark hiçbir geçişe yazılmıyor | Büyüklüğü ölçülmedi (uzman da söylüyor) |
| R11 | Durma cezası zorunlu beklemede de kesiliyor; bir değişim 5–20 adımlık durma cezası | DOĞRU | `model.py:679-684`: koşul yalnız kalan ziyaret. Oran L / (12V): `gerg` eğitim L ortalamalarıyla 4,6 (tek, var, 50, 5, 10) ile 18 (çoklu, yok, 50, 5, 3) arası | "Sahte hareket kârlı" bir teşvik hesabı; davranışta görüldüğü ölçülmedi |
| R12 | Test tablosundaki ortalama ödül v3 değil | DOĞRU | K4 ile aynı | – |
| R13 | 30.000 bölüm ≈ 6 saat, 50.000 ≈ 10 saat | DOĞRU (yaklaşık) | Bkz. P10 | – |

---

## 4. Koşu planı (`4_KOSU_PLANI.md`)

| # | İddia | Sonuç | Kanıt (kendi ölçümüm) | Düzeltme |
|---|---|---|---|---|
| P1 | Doğrulama haritaları müfredata ve odağa girmiyor | DOĞRU | `pilot.py:310-319`, `:360-371` yalnız eğitim satırlarını kullanıyor; `validate` (`:326-343`) yalnız `val.csv` ve log yazıyor | – |
| P2 | 71003 ve 71004 bugüne dek hiç kullanılmadı | KISMEN | `scratchpad/hat/out/`: 24 Aralık 11:40 duman denemesi, `zor` kümesi (6 koşul), tur 0. 71003 ile 12 bölüm, 71004 ile 6 bölüm; model eğitimsiz (`_duman_a/val_0000054.pt`), başarı %0 | Karar etkilenmedi. Ama "hiç" doğru değil; koşu defterine yazılmalı |
| P3 | Test süreyle sınırlı; seçim ε = 0, test ε = 0,05; zincir 71004'ü nihai olmayan modelle kullanacak | DOĞRU | `tools/egitim_sonrasi.py:21-29`; `scratchpad/zincir_d62.sh` `--minutes 120` | – |
| P4 | 24 ana koşulda drone sayısı ortamla iç içe | DOĞRU | `config.json` koşul listesi: 2 drone 6/6 duvarlı_rüzgârlı; 3 drone 6/6 duvarsız_rüzgârsız; 5 drone öbür ikisi. Çoklu-3 hedef 7, çoklu-10 hedef 1 | – |
| P5 | A72, B72, C72 dengeli ve ayrık | DOĞRU | `d11_plan.py`: üç kümede bütün faktör çiftlerinde en büyük − en küçük = 0; kesişimler 0; hücre başına 4 koşul | – |
| P6 | `lr3` platosu: ortalama %70,0, SS 3,1, beklenen gürültü 2,1, eğim +0,06, p = 0,88 | KISMEN | `d2_val.py`: %70,0; 3,09; +0,06; p = 0,887 doğru. "Beklenen 2,09" yalnız koşul bazında katmanlı hesapla çıkıyor; düz binom 2,96; (koşul, harita) katmanlı 1,73 | "Salınımın yarısı gürültü" seçilen modele bağlı. Haritalar sabit ve ε = 0 olduğu için ölçümler arası fark örnekleme değil, ağırlık değişimidir. Güvenli cümle: "eğilim yok" |
| P7 | `gerg`'de düşüş var (−1,64 puan / 4.000 bölüm, p = 0,03) | KISMEN | 7 noktayla aynı sonucu buldum. 56.018 ölçümü (%70,0) eklenince 8 nokta: −1,02, p = 0,10 | Düşüş hükmü geri çekilmeli. "Nedeni D62 mi" sorusu da geçersiz; D62 yok |
| P8 | `lr3` ve `gerg` üç şeyde farklı: öğrenme hızı, D62, işçi sayısı | KISMEN | `config.json`'a göre doğru. Fiilen D62 farkı yok (K1). Gerçek farklar: öğrenme hızı, işçi sayısı, bellekteki kod sürümü | Planın §1 olgu 9, §5.1 ve §11 madde 1 düzeltilmeli |
| P9 | İki kol 16 saat sınırına takılacak: ~85 bin ve ~83 bin bölüm | DOĞRU | Sınır: `max_hours` 16, `pilot.py:418`. 00:10'da `lr3` 12,31 saatte 65.340, `gerg` 11,35 saatte 58.634 bölüm. Son altı saatin hızıyla (5.500 ve 5.400 bölüm/sa) ~85–86 bin ve ~83–84 bin | Öğrenme hızı ve ε takvimi 90.000'e göre kurulu; iki kol takvimin sonuna varmadan bitecek |
| P10 | 30.000 ≈ 6 sa, 45.000 ≈ 9 sa, 90.000 ≈ 18 sa; zorunlu paket ~474 kol-saat, ~13 gün | DOĞRU (şartlı) | Aritmetik doğru (58 + 12 + 24 + 54 + 72 = 220; + 54 + 200 = 474; 237 saat = 9,9 gün; %75 kullanımda 13,2 gün). `egitim.log`: sıfırdan ilk 20.108 bölüm 3,07 saat (iki kol yan yana); sonrası kararlı 5.300–5.800 bölüm/sa. Buradan 30.000 ≈ 4,9 sa; 45.000 ≈ 7,6 sa; 90.000 ≈ 15,8 sa (4 işçi). Planın sayıları paylı | Şart: yalnız iki kol. 15:00–18:17 arasında üçüncü kol ve teşhis koşuları varken hız 2.200–4.700 bölüm/sa'e düştü; o gün olsa 90.000 bölüm 18 saate sığmazdı. "4 geçişe 1 güncelleme" kolları için 8,5 saat makul (öğrenme tur süresinin %57'si; 4,9 saat × 1,57 ≈ 7,7 saat), ama ölçülmedi. A72, 760 bölümlük doğrulama ve düz FIFO'nun süreye etkisi ölçülmedi |
| P11 | Bölüm başına 19,4 güncelleme | DOĞRU | `lr3/bolumler.csv`: 19,46 (tümü); dal sonrası 20,6 | – |
| P12 | "%80 üstü" için etkin deneme: 368 / 795; Wilson 100 denemede %88 | DOĞRU | Elle yeniden hesap: 367,5 ve 795; Wilson alt sınırı 88/100 için %80,2 | Etkin sayı tasarım etkisi 2,3 varsayımına bağlı (P13) |
| P13 | Testte hücre düzeyinde tasarım etkisi ortanca 0,97, en büyük 2,28 | DOĞRULANAMADI | Yeniden hesaplamadım. Uzman da "tahmin" diyor; eski harita düzeninden | Sabahki tablodan ölçülmeli |
| P14 | Test hızı 11.520 bölüm 10,3 dk | DOĞRU | `sonuclar/tablo_ana_v6g_pilot/tablo.md` | Boş makinede, 10 işçi, eski model |
| P15 | İzleme ağırlığıyla %70,5, eşit ağırlıkla %76,3 | DOĞRU | (94 + 82 + 2 × 53) / 4 = 70,5; (94 + 82 + 53) / 3 = 76,3 | – |
| P16 | Karar kuralı: "+3 puan" (E1, Y, A72 kolları), tek tohum | KISMEN | Aynı ayarın iki koşusu 28.000'de 7,1 puan ayrıştı (`sifir_s_tam` %62,9, `gerg` %70,0; 240'ar bölüm) | Eşik, tohumlar arası fark ölçülmeden karar için kullanılmamalı. `s_ref_30k_s1` E1'den önce koşulmalı |

---

## 5. Raporlar arası çelişkiler

| Konu | Kim ne diyor | Doğrusu |
|---|---|---|
| `gerg`'de D62 | Kod: çalışmadı. Ödül ve plan: çalışıyor sayıyor | Çalışmadı (K1) |
| `sifir_s_tam` ile `gerg` kıyası | Ödül: "D62'nin tek temiz kıyası". Kod: "aynı ayarın tekrarı" | Aynı ayarın tekrarı. Fark işçi sayısı ve kod sürümü |
| `gerg`'deki düşüşün nedeni | Plan: "D62 mi, 3e-4 mü ayrılamaz" | D62 aday değil. Düşüş de yeni ölçümle anlamlı değil (P7) |
| Kök neden sırası | Ölçek: 1. Huber sıkışması, 2. sahipsiz bağ. Ödül: "ana kaldıraçlar hafıza dağılımı ve tam menzil deneyimi" | `pilot_v6f` verisi ödül raporunun sırasını destekliyor (eşik 100 için). Eşik 50 için karar verecek veri yok |
| Eğitim hızı | Kod 5.290, plan 5.296 / 5.136, ödül ~5.100 bölüm/sa | Hepsi kümülatif ve birbirine yakın. Yalnız iki kol koşarken saatlik hız 5.000–5.800; başka yük varken 2.200–4.700 |
| Bölüm başına güncelleme | Plan 19,4; kod 20,6 | İkisi de doğru: 19,46 tüm koşu, 20,6 dal sonrası |

---

## 6. Kullanıcının bağlayıcı kısıtlarını delen ya da sınırında duran öneriler

Yasak dosyalara (`algorithms/current.py`, `algorithms/greedy.py`, `user_algorithms/`, `simulation_app/hardware/`) dokunan öneri bulmadım. Veto, kalkan, eylem maskesi, hiyerarşi, lider sayısı kuralı ya da tabloya kural tabanlı yöntem öneren yok. Aşağıdakiler dikkat ister:

| # | Öneri | Durum | Neden |
|---|---|---|---|
| 1 | Ödül Ö5(b) ve plandaki `y_o5b`: hızlı geri dönüşe 3 kat değişim maliyeti | **Deliyor (bu haliyle)** | Değişim maliyeti bugün yalnız değiştiren drone'a yazılıyor (`model.py:728-729`). Onu büyütmek kişiye özel cezayı büyütmektir. Plan `y_o5a` için onay şartı koymuş, `y_o5b` için koymamış. Ancak ortak yazımla (Ö5a) birlikte ya da kullanıcı onayıyla koşulabilir |
| 2 | Mevcut kod: değişim maliyeti kişiye özel | Mevcut durum, öneri değil | "Drone'lara ayrı ayrı ceza verilmez" kararıyla harfiyen çelişiyor. İki rapor da kullanıcıya soruyor. Karar verilmeden ablasyon tablosu "ödül tümüyle ortak" diye sunulamaz |
| 3 | Ölçek Ö8 ve plan K6: fizibilite tavanını elle yazılmış ideal zincirle, her zor hücrede en az 100 haritada ölçmek | Sınırda | Elle zincir kural tabanlı bir denetleyicidir. Yalnız iç teşhis olarak kalırsa sorun yok. Makalede "tavan" satırı olarak yer alırsa fiilen kural tabanlı karşılaştırma olur. Yasak dosyalar kullanılmamalı |
| 4 | Ölçek Ö4: güvenli ve gergin relay aralığını (0,85 / 0,95) "kalan adım"a çevirmek | Sınırda | Ödül ve gözlem tarafı kısıtlara uygun. Relay aralığını eşiğe göre genişletmek ise hareket kuralının koruma payını büyütür; "kendisi öğrenecek" ilkesini zayıflatır. Kullanıcı kararı |
| 5 | Ölçek Ö3a: "bağı tut" adayı | Uygun, koşullu | Seçenek olduğu sürece uygun (D52–D54 ile aynı tür). Zorunlu hale getirilirse ya da varsayılan seçilirse kural olur. Ablasyonla ölçülmeli |
| 6 | Kod öneri 9: karar sırasını bekleme süresine göre vermek | Uygun, karar gerekir | Eyleme ve ödüle dokunmuyor; bağlantı koruma kuralı değil. Olay bazlı karar korunuyor. Uzman da onaya bırakmış |
| 7 | Plan: 71004'ü "geliştirme testi" yapıp 71005 / 71006 açmak | Kısıt değil, protokol değişikliği | Kullanıcının tanımında test tohumu 71004. Değişiklik kullanıcı onayı ister. Sabahki zincir 71004'ü nihai olmayan modelle kullanacak; kullanıcı 71004'ün mühürlü kalmasını istiyorsa zinciri testten önce kendisi durdurmalı |
| 8 | Ödül (ii-3b): 0,97 üstünde başka hedefe dönen lider için ortak ceza | Uygun | Herkese yazılıyor. Uzman önce ölçüm şartı koymuş; şart yerinde |

---

## 7. Doğrulayamadıklarım

- Kod raporundaki simülasyon ölçümleri: relay formül farkı (%8,1), karar bekleme süresi (en uzun 123 adım), `widen_learner` Q farkı (3,36), profil payları, üç mikro iyileştirme, belirlenimcilik özeti.
- Ölçek raporundaki Huber nedenselliği ve hafıza kuralının başarıya etkisi (uzman da "sınanmadı" diyor).
- Ölçek raporundaki elle ideal zincir sonuçları (17/20, 19/20, %56); belgelerde geçiyor, ham veriyi bulmadım.
- Plan raporundaki küme tasarım etkisi (0,97 / 2,28) ve 600.000'lik hafızanın bellek tahmini.
- `lr3` sürecinin bellekteki kodu ile diskteki kodun `s_tam` yolunda aynı davrandığı.
- Sonuçların çoğu tek model (`lr3` `val_0056000.pt`), tek tohum ve 10 doğrulama haritasına dayanıyor.

---

## 8. Betikler

Hepsi `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/dog/` altında; salt okunur, tek süreç, proje kökünden `.venv/bin/python` ile.

| Betik | Ne sınar |
|---|---|
| `d1_cfg.py` | Üç kolun kayıtlarındaki ajan ayarı ile `config.json` |
| `d2_val.py` | Doğrulama eğrileri, hata kütlesi, plato ve eğim, ilk 20 adım, zor dört hücre |
| `d3_bolum.py` | Hafıza payları, kabul oranı, kilitli menzilde eğitim başarısı, değişim defteri |
| `d4_hiz.py` | Tur süresi ve dal sonrası ortalama hız (saatlik pencereler ayrıca `egitim.log`'dan hesaplandı) |
| `d5_json.py`, `d6_sim.py`, `d10_sim2.py` | Önceki ham çıktılar: sahipsiz bağ, 0,97, kopma değeri, eşik etkisi, zincirleme |
| `d7_cirp.py` | Koşul içinde değişim hızı ile kopma; ek denetimlerle |
| `d8_fak.py` | Eski tam çapraz koşu: ortam tablosu, ortam kopyalarının aynılığı, r^V |
| `d9_widen.py` | `widen_learner` sütun kayması, `VARIANTS` sayımı |
| `d11_plan.py` | A72 / B72 / C72 dengesi, beklenen gürültü |
| `d12_geo.py` | En uzak hedef oranı (10 doğrulama dünyası) |
