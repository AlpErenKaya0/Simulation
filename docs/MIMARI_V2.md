# Mimari v2 — Tasarım Sözleşmesi

> Bu belge, 8 Aralık 2026'da kullanıcıyla kararlaştırılan yapının **bağlayıcı tanımıdır**. Bir karar değişirse önce bu belge güncellenir. Kararların koddaki karşılığı ve dosya:satır ayrıntıları: [KOD_DOKUMANTASYONU.md](KOD_DOKUMANTASYONU.md).
>
> **Durum (8 Aralık 2026, akşam):** D1–D23 uygulandı ve testlerle doğrulandı (37 test). D18–D23 aynı gün eklendi: çoklu ziyaret, ground, tüm hedeflerin görülmesi, tekrarlanabilir bütçe ve çoklu tohum, bölüme özgü adil zaman sınırı, göreve göre ölçeklenen eğitim bütçesi. Bu değişiklikler ızgarayı 720'den 2880 koşula çıkardı, gözlem sürümü 10 oldu. Önceki yapıyla eğitilmiş koşular (ör. `runs/ana`) bu kodla devam ettirilemez.

## 1. Kararlar (özet)

| # | Karar |
|---|---|
| D1 | **Tek global DQN modeli.** Tüm ortamlar, eşikler (threshold), drone ve hedef sayıları için aynı ağ kullanılır |
| D2 | **Koşul ızgarası:** drone {2, 3, 5, 10, 20} × hedef {1, 3, 5, 10, 20, 40, 50, 70, 100} × ortam {duvarsız-rüzgârsız, duvarlı-rüzgârsız, duvarsız-rüzgârlı, duvarlı-rüzgârlı} × eşik {50, 100, 200, 500} × ziyaret {tek, çoklu} (D18) × ground {yok, var} (D19) = **2880 koşul**. Eğitimde her koşul kendi görev süresinin aynı katı kadar adım (D23), benchmark'ta aynı sayıda bölüm koşar |
| D3 | **Ortak dünya** hem eğitimde hem benchmark'ta geçerlidir. Dünya k; drone, hedef, ortam ve eşikten bağımsız üretilir. Her koşul bu dünyanın ön ekini kullanır (3 drone = ilk 3 drone, 10 hedef = ilk 10 hedef). Duvarlar ve rüzgâr bölgeleri tüm koşullarda aynıdır |
| D4 | **Drone yerleşimi:** Sürünün merkezi (üs noktası) her dünyada sabittir. Drone'lar bu merkezden başlayıp zincir hâlinde, bir öncekine 0.3–0.9 × eşik uzaklıkta dizilir. Zincirin şekli eşik biriminde bir kez çekilir ve her eşikte ölçeklenir. Harita sınırına veya duvara çarpan konum, aynı çekiliş listesinden deterministik olarak yeniden seçilir. Merkez ve şekil korunur; mutlak konumlar harita sınırının izin verdiği kadar aynı kalır |
| D5 | **Eğitim ve test dünyaları ayrıdır.** Tohum = SHA-256("uav-world", ana tohum, bölüm, indeks). "train" ve "bench" bölümleri hiç kesişmez |
| D6 | **Her adımda karar.** 20 adımlık zorunlu karar sayacı kaldırıldı. Her drone her adımda bir eylem seçer; "keep" (kararımı koru) her zaman seçenektir |
| D7 | **Karar değiştirme maliyeti** ödülün ayrı bir bileşenidir. Rolünü veya hedefini değiştiren drone bu maliyeti kendisi öder. Diğer bileşenler takım ödülüdür |
| D8 | **Ödül ayrıştırması (decomposed Q).** Ağ her ödül bileşeni için ayrı bir Q başı üretir: ziyaret, başarı, kopma, adım, değişim. Toplam Q = başların toplamı. Eylem toplam Q'ya göre seçilir. Her baş kendi bileşeninin hedefiyle eğitilir |
| D9 | **Ağ: MLP**, attention yok. Derinlik ve genişlik yapılandırmadan gelir. Tüm hedefler ve drone'lar ayrı ayrı görülür (D20); ayrıca ben-merkezli kutupsal histogramlar ve en yakın K hedef/drone blokları vardır |
| D10 | **Roller ve hareket kuralları aynen kalır:** relay orta noktası, Slave'in 0.8 × eşikte takibi, plan uygulama sırası. RL yalnızca kurallar arasından seçim yapar |
| D11 | **Duvar:** Drone aynı hedefe gitmeye devam ettikçe duvar boyunca kayar. Hedefi veya rolü değişirse kayma hafızası silinir; yeni yol açıksa doğrudan gider. Yol bulma veya yönlendirme yoktur |
| D12 | **İterasyonlu eğitim.** Her iterasyonda her koşul global ağırlıkların bir kopyasıyla başlar ve kendi bölümlerinden yerel olarak öğrenir. Yerel kopya koşul bitince atılır. Toplanan deneyim diske yazılır. İterasyon sonunda global model, tüm koşulların verisiyle eşit ağırlıklı (koşul-dengeli) örneklemle eğitilir |
| D13 | **Bütçe:** Bir iterasyon ≈ 3 saat hedeflenir (M4, 10 çekirdek, 24 GB RAM); bütçe bir kez ölçülüp sabitlenir (D21). Her çalıştırma en fazla 10 iterasyon yapar ve durur. Hedef toplam 100 iterasyon. Kesintiye dayanıklıdır (Ctrl+C, kapanma) ve aynı komutla kaldığı yerden devam eder. Çalışırken uyku engellenir, düşük öncelikle çalışır, çekirdeklerin bir kısmı boş bırakılır |
| D14 | **Kayıt (Parquet):** her bölüm için bir satır özet; her karar değişikliği için bir satır; bölümlerin %1'inde tam konum geçmişi. Simülasyon deterministik olduğu için (dünya + karar değişiklikleri) ile her bölüm birebir yeniden oynatılabilir |
| D15 | **Klasörleme:** Her koşulun sonuçları kendi klasöründedir: `<ortam>/ziyaret_<tek\|coklu>/ground_<yok\|var>/esik_<T>/drone_<N>/hedef_<M>/`. Her koşul klasöründe kendi tablosu bulunur; ayrıca tüm sonuçları birleştiren ayrı bir tablo betiği vardır |
| D16 | **GUI ile terminal eğitimi aynı kodu kullanır.** GUI yalnızca izler ve çizer |
| D17 | **Benchmark:** aynı 2880 koşul, "bench" dünyaları, algoritma listesi parametre. Varsayılan: global DQN (her eğitim tohumu ayrı: `dqn_s0`, `dqn_s1`, …) + Greedy + Bağlantı-korumalı. Tablolar tohumları ayrı ve "ortalama ± tohumlar arası standart sapma" olarak verir |
| D18 | **Çoklu ziyaret** (`ziyaret_coklu`): her hedef **3 kez** ziyaret edilmelidir. Ziyaretten sonra hedef **100 adım** "ziyaret edildi" (bekliyor) kalır, sonra yeniden serbest olur. 3. ziyaretten sonra kalıcı olarak tamamlanır. Başarı = tüm hedefler 3 kez, ağ kopmadan. Kapsama = yapılan ziyaret / gereken ziyaret. Zaman adım sayısıyla ölçülür (motorun `clock="step"` modu), gerçek saatle değil. Bu yüzden deterministiktir. GUI'deki eski saat tabanlı devriye modu değişmedi. Ödül: her ziyaret +1; kopma cezası kalan ziyaret sayısıyla ölçeklenir |
| D19 | **Ground** (`ground_var`): yer istasyonu sürü merkezindedir ve ağın bir düğümüdür. Ağ = drone'lar + ground; drone'lar ground'dan koparsa bölüm biter. Hedefler ground'dan en fazla R = 0,8 × drone sayısı × eşik uzakta olur (0,8 = Slave takip kuralı). Hedef i, temel hedef i bu menzildeyse **aynen** kullanılır (ground'suz koşulla ortak); değilse hedef i'ye ait sıralı çekilişlerden (disk içinde alan-uniform) uygun olan ilki alınır. Böylece hedef ön eki korunur. Relay orta noktası ground ile lider arasına da düşebilir. Kopma kaydında ground'un numarası 0'dır |
| D20 | **Tüm hedefler görülür ve seçilebilir.** Lider adayları artık "en yakın 24 hedef" değil, **tüm serbest hedeflerdir**. Ağ her hedefi ve her drone'u ayrı ayrı görür: her eleman ortak bir küçük MLP'den (φ) geçer, sonra maskeli ortalama ve maksimum ile birleştirilir (Deep Sets). Bu yöntem attention değildir; MLP ve havuzlamadır, eleman sayısından ve sırasından bağımsızdır. Aday puanlamasında ilk katman ayrıştırılmıştır (W[o;c] = W_o·o + W_c·c, matematiksel olarak aynı). Gözlem kısmı drone başına bir kez hesaplanır, bu da tüm hedefleri aday yapmayı hesaplanabilir kılar. Aday özelliklerine "hedefe gidersem ekibim dışındaki en yakın ağ düğümü ne kadar uzakta kalır" eklendi; bu, kopma riskinin doğrudan ölçüsüdür |
| D21 | **Tekrarlanabilir eğitim ve çoklu tohum.** Bütçe süreye göre değil adıma göre belirlenir (D23). Bütçe katsayısı β ve global güncelleme sayısı koşu oluşturulurken **bir kez** ölçülür (kalibrasyon) ve `config.json`'a yazılır; sonra hiçbir karar süreye bağlı değildir. Eğitim tohumu (`--seed`) ağ başlangıcını, keşfi ve örneklemeyi belirler; dünyalar tohumdan bağımsızdır (tüm tohumlar aynı dünyalarda eğitilir). Makale için en az 3 tohum (`ana_s0`, `ana_s1`, `ana_s2`) eğitilir. Ayrıntı: §4 |
| D22 | **Bölüme özgü, adil zaman sınırı.** Sınır = ⌈2,5 × referans⌉ + 200 adım (tavan 30.000). Referans: tek bir sanal drone'un görevi en basit şekilde bitirme süresi; duvar ve rüzgâr dahil edilmez. Aynı bölümde tüm algoritmalar aynı sınırı alır. Sınıra ulaşmak terminaldir: ajan kalan süreyi görür, görev biter. Kopma cezası kalan sürenin adım cezasını da içerir; böylece kopmak, beklemekten hiçbir zaman ucuz değildir. Ortak 12.000 adım sınırının yerini aldı. Ayrıntı ve ölçüm: §5 |
| D23 | **Göreve göre ölçeklenen eğitim bütçesi.** Koşul c'nin iterasyon başına bütçesi = max(1000, round(β × tipik_sınır_c)). İlk bölüm hiç kesilmez; sonraki bölümler bütçe dolunca kesilir. Kesme terminal değildir: bootstrap yapılır, kesilen bölüm oranlara girmez. β, iterasyon ≈ 3 saat olacak şekilde kalibrasyonla bir kez belirlenir. Ayrıntı: §5 |

## 2. Modüller

| Modül | Parti | Görev |
|---|---|---|
| `simulation_core/worlds.py` | 1 | Ortak dünya (D3–D5), parmak izi, motora yükleme |
| `experiments/conditions.py` | 1 | Koşul ızgarası ve klasör adları (D2, D15) |
| `experiments/storage.py` | 1 | Atomik Parquet yazımı, koşu meta verisi (git commit, sürümler) |
| `simulation_core/engine.py` | 1 | Kayma hafızası anahtarı (D11), drone başına duvar sayaçları, gereksiz bağlam kurulumunun atlanması |
| `algorithms/reinforcementagent.py` | 2 | Vektörel gözlem ve aday özellikleri, decomposed-Q MLP, replay, öğrenme |
| `algorithms/model.py` | 2 | Her adımda karar, karar değişikliği kaydı, SMDP parça geçişleri |
| `train.py` | 3 | İterasyonlu eğitici (D12, D13), işçi süreçleri, global öğrenici |
| `tools/replay.py` | 3 | Bölümü kayıttan birebir yeniden oynatma |
| `benchmark.py` | 4 | D17 |
| `tablolar.py` | 4 | Tüm sonuçlardan birleşik tablolar |
| `experiments/episode.py` | 3 | Ortak bölüm koşucusu (eğitim, benchmark, yeniden oynatma) |
| `experiments/recording.py`, `experiments/stats.py` | 3–4 | Kayıt; istatistik |
| `simulation_app/ui/main_window.py` | 3 | GUI: koşul (ziyaret ve ground dahil) ve dünya seçimi, "Modeli İzle", eğitimi `train.py` ile başlatma |
| `simulation_core/config.py`, `engine.py` | 5 | Adım saati, hedef başına ziyaret sayacı, çoklu ziyaretin bekleme ve tamamlanma kuralı (D18) |

## 3. Ölçümle belirlenen parametreler

- **Bütçe katsayısı β ve global güncelleme (D21, D23):** İlk çalıştırmada kalibrasyon yapılır.
  - En ağır ortamda (duvarlı-rüzgârlı, çoklu ziyaret, ground var, eşik 200), her (drone, hedef) çifti için 1500 adım koşulur. Adım başına süre (yerel öğrenme dahil) ve global güncelleme süresi ölçülür.
  - β, Σ_c max(1000, β·tipik_sınır_c) × adım_süresi_c = 3 sa × %80 × işçi sayısı denklemini sağlayacak şekilde ikiye bölmeyle bulunur. Global güncelleme sayısı sürenin %20'sine sığacak şekilde seçilir.
  - **Kalibrasyon bilgisayar boşken yapılmalıdır.** Başka bir eğitim çalışırken ölçülen süreler şişer; kalibrasyon bunu algılayıp durur.
  - Adım süresi (boş makine, 8 işçi): 2 drone × 1 hedefte ~2 ms, 20 drone × 100 hedefte ~29 ms.
  - Tipik sınırlar: 2880 koşulun ortalaması ~3.800 adım, en büyüğü ~13.200 adım (20 drone, 100 hedef, çoklu ziyaret).
- **Gerçek iterasyon süresi:** Bütçe adım cinsinden kesin olduğu için iterasyon süresi kararlıdır (~3 saat). Tek sapma kaynağı ilk bölümdür: kesilmediği için bütçeyi aşabilir.
- **Karar değiştirme maliyeti:** 0,02. Bir değişiklik, 10 adımlık adım maliyetine eşittir.
- **Ağ:** gözlem yolu H = 256, aday/puanlama yolu 128, küme kodlayıcıları 128, 2 kodlayıcı + 2 baş katmanı. Toplam **385.925 parametre**. Ayrıştırılmış ilk katman, 20 drone × 100 hedefte adım süresini 290 ms'den ~29 ms'ye indirdi (yerel güncelleme 32 geçişte bir).
- **Bellek:** Global öğrenme son 3 iterasyonun geçişlerini RAM'de tutar: 2880 koşul × 3 × en fazla 600 ≈ 5,2 milyon ham durum. Tahmini ~4–5 GB.

## 4. Tekrarlanabilirlik (makalede yazılacak)

**Birebir tekrarlanan:**

1. **Her bölüm.** Simülasyon deterministiktir. Dünya (bölüm + indeks + ana tohum) ve karar değişikliği kaydı ile her bölüm birebir yeniden oynatılır (`tools/replay.py`; test: `RecordAndReplay`). Benchmark'taki her bölüm de aynıdır: aynı model, aynı dünya, ε = 0.
2. **Eğitimin tamamı, aynı yazılım ve donanımda.** Bütçe `config.json`'dadır; iterasyon planı yalnızca config'ten türetilir. Her koşul işi kendi tohumuyla çalışır. Global öğrenme örneklemi tohumludur ve sonuçlar gönderim sırasıyla birleştirilir. Torch deterministik modda, sabit iş parçacığı sayısıyla (işçilerde 1, global aşamada 4) çalışır. İşçi sayısı sonucu değiştirmez. Doğrulama (8 Aralık): aynı küçük eğitim 4 ve 2 işçiyle iki kez koşuldu; iki iterasyonun ağırlık özetleri (SHA-256) birebir aynı çıktı. Her iterasyonun ağırlık özeti `state.json`'da (`weights_sha256`) ve `iter_XXXX/global.json`'da durur.
3. **Kesinti.** Ctrl+C sonrası devam, kesintisiz koşuyla aynı sonucu verir. Koşul işleri bağımsızdır; global aşama `latest.pt`'den yeniden başlar.

**Birebir tekrarlanmayabilen (makalede belirtilmeli):**

- **Farklı işlemci veya kütüphane sürümü.** Kayan nokta işlemlerinin sırası ve SIMD yolları farklı olabilir; ağırlıklar bitler düzeyinde ayrışabilir. Sonuçlar istatistiksel olarak aynı kalmalıdır, ama bitler aynı olmayabilir. Bu yüzden her koşu kod commit'ini, Python, torch ve numpy sürümlerini ve makineyi `state.json`'a yazar.
- **Kalibrasyon.** Bütçe katsayısı β ilk çalıştırmada makinenin hızına göre ölçülür. Başka bir makinede aynı deneyi tekrarlamak için `config.json` kopyalanmalı veya `--budget-scale <β> --global-updates <G>` verilmelidir (değerler `config.json`'da). Bu durumda kalibrasyon yapılmaz. Zaman sınırları ve koşul bütçeleri makineden bağımsızdır; yalnızca dünya ve koşuldan hesaplanır.
- **Tohumlar arası fark.** Farklı tohumlar farklı ağırlıklar üretir; bu beklenen bir durumdur. Raporlanan sonuç, 3 tohumun ortalaması ± standart sapmasıdır (`tablolar.py` "Tohumlar arası" tablosu).

**Önerilen makale cümlesi:** "Eğitim bütçesi adım cinsinden sabitlenmiştir. Aynı yapılandırma dosyası ve yazılım ortamıyla eğitim bitler düzeyinde tekrarlanabilir; her bölüm ayrıca kayıtlı karar dizisinden birebir yeniden oynatılabilir. Sonuçlar üç bağımsız eğitim tohumunun ortalaması ve standart sapması olarak verilmiştir."

## 5. Zaman sınırı ve eğitim bütçesi: mantık ve adalet (D22, D23)

### 5.1 Sorun: ortak sınır adil değil

Tek bir sınır (önceki taslakta 12.000 adım) görevlerin büyüklüğünü hesaba katmaz:

- **1 hedefli görev** ~100 adımda biter. 12.000 adımlık sınırla başarısız bir bölüm, görevin 100 katı süre boyunca adım cezası biriktirir (−0,002 × 12.000 = −24). Bu ceza ziyaret (+1) ve başarı (+5) ödüllerini yutar.
- **Erken kopma kaçış yoluna dönüşür.** Kopma cezası yalnızca −(2 + kalan + 5) olduğundan, ajan "erken kopmak beklemekten ucuz" sonucunu öğrenebilir.
- **"Zaman aşımı" koşula göre farklı şey ölçer.** Küçük görevde "100 kat sürede bitiremedi", büyük görevde "1,5 kat sürede bitiremedi" demektir.

### 5.2 Kural: bölüme özgü sınır

Her bölüm (dünya + koşul) için, kod `experiments/timeout.py`:

```
referans = tek sanal drone'un görevi bitirme süresi (adım)
sınır    = min(30.000, ⌈κ × referans⌉ + 200),   κ = 2,5
```

**Referans** algoritmadan bağımsız, basit ve tekrarlanabilir bir ölçüdür:

- Sürü merkezinden başlar; ground varsa merkez ground'dur.
- Nominal hızda (5 px/adım), düz çizgide gider.
- Her seferinde, o an ziyaret gerektiren ve beklemede olmayan **en yakın** hedefe gider.
- Çoklu ziyarette her hedef 3 kez ziyaret edilir ve her ziyaretten sonra 100 adım bekleme vardır. Tüm hedefler beklemedeyse, ilki serbest kalana kadar bekler.

**Neden adil:**

1. **Aynı bölümde tüm algoritmalar aynı sınırı alır.** Sınır yalnızca dünya ve koşuldan hesaplanır (test: `TimeoutTests.test_same_limit_for_every_algorithm`).
2. **Sınır görevle orantılıdır.** Hedef sayısı, ziyaret sayısı ve hedeflerin dağınıklığı (ground varsa menzil) arttıkça büyür. "Zaman aşımı" her koşulda aynı anlama gelir: *referansın 2,5 katında bitiremedi*.
3. **Duvar ve rüzgâr referansa girmez.** Aynı dünyanın duvarlı ve duvarsız hâli aynı sınırı alır. Ortamın zorluğu sonuçlarda görünür, sınırda saklanmaz (test: `test_limit_depends_only_on_task`).
4. **Drone sayısı referansa girmez.** Çok drone işi bölüşebilir; bu algoritmanın kazanımıdır, sınır onu cezalandırmaz. Bağlantı kısıtı sürüyü birlikte hareket etmeye zorladığında ise sürü tek drone gibidir. Tek drone en kötü durumun doğal ölçüsüdür.
5. **Ödül ölçeği tutarlıdır.** En fazla adım cezası (0,002 × sınır) görevle orantılı kalır. **Kopma cezasına kalan sürenin adım cezası eklendi:** −(2 + kalan ziyaret + 5 + 0,002 × kalan adım). Kopmak, zaman aşımına kadar beklemekten hiçbir durumda ucuz değildir (test: `test_disconnect_never_cheaper_than_waiting`).
6. **Sınıra ulaşmak terminaldir.** Ajan "geçen süre / sınır" oranını gözleminde görür; sınır görevin gerçek sonudur (ölçüm ile eğitim tutarlı). Eğitim bütçesi kesmesi ise yapaydır ve terminal değildir (§5.4).

### 5.3 κ = 2,5 nasıl seçildi (ölçüm, 8 Aralık 2026)

Bağlantı-korumalı taban algoritma geniş bir sınırla (10 × referans) koşuldu ve başarılı bölümlerin `adım / referans` oranına bakıldı:

| Ölçüm | Bölüm | Başarılı | Oran (ortanca / %95 / %99 / en büyük) |
|---|---|---|---|
| Eşik 100 ve 500 · 2 ve 5 drone · 5/20/100 hedef · iki ortam · tek/çoklu · ground yok/var · 4 dünya | 164 | 152 | 0,70 / 1,01 / 1,23 / 1,32 |
| Eşik 50 · 2 ve 5 drone · 5/20 hedef · aynı diğer boyutlar | 128 | 47 | 0,96 / 1,46 / 1,55 / **1,60** |

- **Oran çoğu zaman 1'in altında.** Birden çok drone işi bölüşüyor. Eşik küçüldükçe sürü birlikte hareket etmek zorunda kalıyor ve oran 1'e yaklaşıyor.
- **Seçim: κ = 1,60 × 1,5 ≈ 2,5.** Başarılı bölümlerin en kötüsüne %50 pay eklendi. Öğrenen ajanın referans algoritmadan daha yavaş başlayabileceği hesaba katıldı. +200 adım sabit pay sürü kurulumu ve ilk relay yerleşimi içindir.
- **Kilitlenmeler sınırdan bağımsız.** Zaman aşımına düşen taban bölümler (eşik 50'de 78/128) 10 × referansta bile bitmedi. Bunlar yavaşlık değil, algoritmanın kilitlenmesidir; sınırın değeri bu sonucu değiştirmez.

### 5.4 Eğitim bütçesi: görev süresiyle ölçekli (D23)

Kullanıcı kararı: her iterasyon ≈ 3 saat sürmeli, tüm koşullar adil pay almalıdır. Koşul başına eşit adım (ör. herkese 2.500) adil değildir:

- 1 hedefli görev için 25 bölüm demektir.
- 100 hedefli çoklu ziyaret için tek bölümün çeyreği demektir. O koşul görevin sonunu (başarıyı) hiç göremez.

**Kural:**

```
tipik_sınır_c = koşulun ilk 8 eğitim dünyasındaki bölüm sınırlarının ortalaması
bütçe_c       = max(1000, round(β × tipik_sınır_c))      (iterasyon başına adım)
```

- **Eşit pay.** Her koşul kendi görev süresinin **aynı katı (β)** kadar deneme alır; eşitlik görev birimindedir. 1000 adımlık taban çok küçük görevlere yeterli veri verir; ucuz olduğu için süreyi etkilemez.
- **İlk bölüm hiç kesilmez.** Her koşul her iterasyonda en az bir tam bölüm görür; başarı ve zaman aşımı deneyimi büyük görevlerde de oluşur.
- **Kesme.** Sonraki bölümler bütçe dolunca kesilir (`budget_cut`). Kesme görevin değil eğitimin sınırıdır: ajanın geçişleri bootstrap ile kapanır (terminal değildir). Kesilen bölüm başarı, kopma ve zaman aşımı oranlarına **girmez**; iterasyon özetinde ayrıca sayılır.
- **β.** İterasyon ≈ 3 saat olacak şekilde kalibrasyonla bir kez bulunur ve `config.json`'a yazılır. Sonra değişmez; tekrarlanabilirlik korunur (D21).
- **Veri dengesi.** Global öğrenme zaten koşul-dengelidir: önce koşul eşit olasılıkla, sonra o koşulun bir geçişi seçilir. Büyük görevlerin daha çok adım alması global modelde ağırlık farkı yaratmaz; yalnızca o koşulların verisini zenginleştirir.

### 5.5 Benchmark'ta

- Benchmark'ta bütçe kesmesi yoktur; her bölüm başarı, kopma ya da bölüme özgü zaman sınırıyla biter.
- Tablolar her koşul için ortalama sınırı ("Sınır (adım, ort.)") ve sürenin ne kadarının kullanıldığını ("Sürenin kullanılan %") gösterir.
- Protokol bölümü kuralı (κ, pay, tavan) yazar. `benchmark.json` kuralı kilitler; farklı kuralla üretilmiş sonuçlar aynı klasöre karışmaz.
