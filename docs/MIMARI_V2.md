# Mimari v2 — Tasarım Sözleşmesi

> Bu belge, 8 Aralık 2026'da kullanıcıyla kararlaştırılan yapının **bağlayıcı tanımıdır**. Bir karar değişirse önce bu belge güncellenir. Kararların koddaki karşılığı ve dosya:satır ayrıntıları: [KOD_DOKUMANTASYONU.md](KOD_DOKUMANTASYONU.md).
>
> **Durum (8 Aralık 2026):** D1–D17 uygulandı ve testlerle doğrulandı (27 test). Uçtan uca deneme yapıldı: küçük ızgarada eğitim, Ctrl+C ile kesip devam etme, benchmark, tablolar, yeniden oynatma.

## 1. Kararlar (özet)

| # | Karar |
|---|---|
| D1 | **Tek global DQN modeli.** Tüm ortamlar, eşikler (threshold), drone ve hedef sayıları için aynı ağ kullanılır |
| D2 | **Koşul ızgarası:** drone {2, 3, 5, 10, 20} × hedef {1, 3, 5, 10, 20, 40, 50, 70, 100} × ortam {duvarsız-rüzgârsız, duvarlı-rüzgârsız, duvarsız-rüzgârlı, duvarlı-rüzgârlı} × eşik {50, 100, 200, 500} = **720 koşul**. Her koşul aynı sayıda bölüm koşar |
| D3 | **Ortak dünya** hem eğitimde hem benchmark'ta geçerlidir. Dünya k; drone, hedef, ortam ve eşikten bağımsız üretilir. Her koşul bu dünyanın ön ekini kullanır (3 drone = ilk 3 drone, 10 hedef = ilk 10 hedef). Duvarlar ve rüzgâr bölgeleri tüm koşullarda aynıdır |
| D4 | **Drone yerleşimi:** Sürünün merkezi (üs noktası) her dünyada sabittir. Drone'lar bu merkezden başlayıp zincir hâlinde, bir öncekine 0.3–0.9 × eşik uzaklıkta dizilir. Zincirin şekli eşik biriminde bir kez çekilir ve her eşikte ölçeklenir. Harita sınırına veya duvara çarpan konum, aynı çekiliş listesinden deterministik olarak yeniden seçilir. Merkez ve şekil korunur; mutlak konumlar harita sınırının izin verdiği kadar aynı kalır |
| D5 | **Eğitim ve test dünyaları ayrıdır.** Tohum = SHA-256("uav-world", ana tohum, bölüm, indeks). "train" ve "bench" bölümleri hiç kesişmez |
| D6 | **Her adımda karar.** 20 adımlık zorunlu karar sayacı kaldırıldı. Her drone her adımda bir eylem seçer; "keep" (kararımı koru) her zaman seçenektir |
| D7 | **Karar değiştirme maliyeti** ödülün ayrı bir bileşenidir. Rolünü veya hedefini değiştiren drone bu maliyeti kendisi öder. Diğer bileşenler takım ödülüdür |
| D8 | **Ödül ayrıştırması (decomposed Q).** Ağ her ödül bileşeni için ayrı bir Q başı üretir: ziyaret, başarı, kopma, adım, değişim. Toplam Q = başların toplamı. Eylem toplam Q'ya göre seçilir. Her baş kendi bileşeninin hedefiyle eğitilir |
| D9 | **Ağ: MLP**, attention yok. Derinlik ve genişlik yapılandırmadan gelir. Gözleme tüm hedefleri ve drone'ları özetleyen sabit boyutlu, ben-merkezli kutupsal histogramlar eklenir |
| D10 | **Roller ve hareket kuralları aynen kalır:** relay orta noktası, Slave'in 0.8 × eşikte takibi, plan uygulama sırası. RL yalnızca kurallar arasından seçim yapar |
| D11 | **Duvar:** Drone aynı hedefe gitmeye devam ettikçe duvar boyunca kayar. Hedefi veya rolü değişirse kayma hafızası silinir; yeni yol açıksa doğrudan gider. Yol bulma veya yönlendirme yoktur |
| D12 | **İterasyonlu eğitim.** Her iterasyonda her koşul global ağırlıkların bir kopyasıyla başlar ve kendi bölümlerinden yerel olarak öğrenir. Yerel kopya koşul bitince atılır. Toplanan deneyim diske yazılır. İterasyon sonunda global model, tüm koşulların verisiyle eşit ağırlıklı (koşul-dengeli) örneklemle eğitilir |
| D13 | **Bütçe:** Bir iterasyon ≈ 3 saat (M4, 10 çekirdek, 24 GB RAM). Her çalıştırma en fazla 10 iterasyon yapar ve durur. Hedef toplam 100 iterasyon. Kesintiye dayanıklıdır (Ctrl+C, kapanma) ve aynı komutla kaldığı yerden devam eder. Çalışırken uyku engellenir, düşük öncelikle çalışır, çekirdeklerin bir kısmı boş bırakılır |
| D14 | **Kayıt (Parquet):** her bölüm için bir satır özet; her karar değişikliği için bir satır; bölümlerin %1'inde tam konum geçmişi. Simülasyon deterministik olduğu için (dünya + karar değişiklikleri) ile her bölüm birebir yeniden oynatılabilir |
| D15 | **Klasörleme:** Her koşulun sonuçları kendi klasöründedir: `<ortam>/esik_<T>/drone_<N>/hedef_<M>/`. Her koşul klasöründe kendi tablosu bulunur; ayrıca tüm sonuçları birleştiren ayrı bir tablo betiği vardır |
| D16 | **GUI ile terminal eğitimi aynı kodu kullanır.** GUI yalnızca izler ve çizer |
| D17 | **Benchmark:** aynı 720 koşul, "bench" dünyaları, algoritma listesi parametre. Varsayılan: global DQN + Greedy + Bağlantı-korumalı |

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
| `simulation_app/ui/main_window.py` | 3 | GUI: koşul ve dünya seçimi, "Modeli İzle", eğitimi `train.py` ile başlatma |

## 3. Ölçümle belirlenen parametreler

- **İterasyon başına koşul başına bölüm sayısı (E):** İlk iterasyonda 2. Sonraki her iterasyonda, bir önceki iterasyonun ölçülen süresinden ~3 saate sığacak şekilde hesaplanır (güvenlik payı 0,85; artış iterasyon başına en fazla 2 kat). Bir iterasyon içinde tüm koşullar için aynıdır.
- **Global güncelleme sayısı (G):** İlk iterasyonda 1500. Sonra iterasyon süresinin %20'sine sığacak şekilde hesaplanır (en fazla 40.000).
- **Karar değiştirme maliyeti:** 0.02. Bir değişiklik, 10 adımlık adım maliyetine eşittir.
- **Ağ:** H = 256, 2 kodlayıcı + 2 baş katmanı, 395.269 parametre. H = 128'e göre karar adımı yalnızca ~%30 daha yavaş ölçüldü.
