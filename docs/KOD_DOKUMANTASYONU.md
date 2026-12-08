# Kod Dokümantasyonu (Mimari v2)

> **Amaç.** Kodun her parçasının ne yaptığını, nerede durduğunu (dosya:satır) ve neden öyle yazıldığını anlatır. Makale yazacak kişi, kodu değiştirecek kişi ve yeni deney kuracak kişi için tek başvuru kaynağıdır.
>
> **Bağlayıcı tasarım kararları** (D1–D17): [MIMARI_V2.md](MIMARI_V2.md). Bu belge o kararların koddaki karşılığını anlatır.
>
> **Gerekçe etiketleri.** **Gerekçe (karar)** = kullanıcıyla kararlaştırılan ve MIMARI_V2'de numaralı olan gerekçe. **Gerekçe (kodda)** = kaynak koddaki yorumda yazan gerekçe. **Gerekçe (çıkarım)** = kodda yazmayan, davranıştan çıkarılan gerekçe; makalede kullanmadan önce teyit edilmeli.
>
> Satır numaraları 8 Aralık 2026 tarihli çalışma ağacına göredir; kod değişirse kayabilir.

---

## İçindekiler

0. [Tek paragrafta proje](#0-tek-paragrafta-proje)
1. [Dosya haritası](#1-dosya-haritası)
2. [Nasıl çalıştırılır](#2-nasıl-çalıştırılır)
3. [Bir simülasyon adımı](#3-bir-simülasyon-adımı)
4. [Ortam ve fizik](#4-ortam-ve-fizik)
5. [Ortak dünya ve koşul ızgarası](#5-ortak-dünya-ve-koşul-ızgarası)
6. [DQN ajanı](#6-dqn-ajanı)
7. [Ortak bölüm koşucusu ve metrikler](#7-ortak-bölüm-koşucusu-ve-metrikler)
8. [İterasyonlu eğitim](#8-iterasyonlu-eğitim)
9. [Kayıt sistemi ve yeniden oynatma](#9-kayıt-sistemi-ve-yeniden-oynatma)
10. [Benchmark ve tablolar](#10-benchmark-ve-tablolar)
11. [Karşılaştırma algoritmaları](#11-karşılaştırma-algoritmaları)
12. [GUI](#12-gui)
13. [Testler](#13-testler)
14. [Tüm sabitler](#14-tüm-sabitler)
15. [Sürüm tarihçesi](#15-sürüm-tarihçesi)
16. [Bilinen sınırlılıklar ve makalede dikkat](#16-bilinen-sınırlılıklar-ve-makalede-dikkat)

---

## 0. Tek paragrafta proje

960 × 760 piksellik 2B bir alanda N drone, M sabit hedefin hepsini birer kez ziyaret etmeye çalışır. Bu sırada drone'ların haberleşme grafı hiç kopmamalıdır. İki drone arasındaki mesafe ≤ eşik ise aralarında kenar vardır. Her drone dört rolden birindedir: **Free** (bekliyor), **Leader** (hedefe gidiyor), **Slave** (lideri takip ediyor), **Relay** (lider ile ağ arasında ara noktada duruyor). Hareket kuralları sabittir. Rolleri **tek bir global DQN** seçer ve bu ağ 4 ortam × 4 eşik × 5 drone sayısı × 9 hedef sayısı = **720 koşulun** hepsinde kullanılır. Her drone **her adımda** karar verir; "kararımı koru" (keep) seçeneği her zaman vardır. Ödül beş bileşene ayrılmıştır: ziyaret, başarı, kopma, adım, karar değişimi. Ağ her bileşen için ayrı bir Q tahmini üretir. Ajana gösterilmeyen iki bozucu vardır: **duvarlar** (hareketi engeller) ve **rüzgâr bölgeleri** (hızı yarıya indirir). Eğitim iterasyonludur: her koşul global ağın bir kopyasıyla kendi içinde öğrenir; iterasyon sonunda tüm koşulların verisi global ağı eşit ağırlıkla eğitir. Değerlendirme, eğitimde hiç görülmemiş ama tüm koşul ve algoritmalar için aynı olan dünyalarda yapılır.

---

## 1. Dosya haritası

| Dosya | Görev |
|---|---|
| [simulation_core/engine.py](../simulation_core/engine.py) | Simülasyon motoru: adım döngüsü, plan uygulama, hareket, duvar kayması, rüzgâr, ölçüm kancaları |
| [simulation_core/walls.py](../simulation_core/walls.py) | Duvar geometrisi, üretimi, duvar boyunca kayma |
| [simulation_core/slow_zones.py](../simulation_core/slow_zones.py) | Rüzgâr (yavaşlatma) bölgeleri |
| [simulation_core/worlds.py](../simulation_core/worlds.py) | **Ortak dünya üretici** (eğitim + benchmark + GUI), parmak izleri, motora yükleme |
| [simulation_core/algorithm_api.py](../simulation_core/algorithm_api.py) | Algoritma arayüzü: salt-okunur görünümler, plan nesneleri |
| [simulation_core/registry.py](../simulation_core/registry.py) | Algoritmaları paketlerden otomatik keşfeder |
| [simulation_core/topology.py](../simulation_core/topology.py) | Mesafe matrisi, bağlı bileşenler, riskli bağlantılar |
| [simulation_app/domain/uav.py](../simulation_app/domain/uav.py), [goal.py](../simulation_app/domain/goal.py) | Drone ve hedef sınıfları, hareket primitifi, ziyaret |
| [algorithms/reinforcementagent.py](../algorithms/reinforcementagent.py) | Ajanın çekirdeği: yapılandırma, ödül, ham durum (Snapshot), vektörel özellikler, sanal rol denetimi, ödül ayrıştırmalı ağ, replay, öğrenici, kayıt |
| [algorithms/model.py](../algorithms/model.py) | `DroneDQNAlgorithm`: motor ile ajan arasındaki köprü (her adımda karar, geçiş biriktirme, karar kaydı, yeniden oynatma) |
| [algorithms/greedy.py](../algorithms/greedy.py), [current.py](../algorithms/current.py) | Karşılaştırma algoritmaları |
| [experiments/conditions.py](../experiments/conditions.py) | Koşul ızgarası ve sonuç klasör adları |
| [experiments/episode.py](../experiments/episode.py) | **Ortak bölüm koşucusu** (eğitim, benchmark, yeniden oynatma aynı kodu kullanır) |
| [experiments/recording.py](../experiments/recording.py) | Koşul başına kayıt (Parquet/NPZ), rezervuar örnekleme |
| [experiments/training.py](../experiments/training.py) | İterasyonlu eğitici: toplama, global öğrenme, bütçe, devam etme, uyku engeli |
| [experiments/storage.py](../experiments/storage.py) | Atomik yazım, kod sürümü ve ortam bilgisi |
| [experiments/stats.py](../experiments/stats.py) | Wilson, t-GA, McNemar, Wilcoxon + rank-biserial, Holm |
| [train.py](../train.py) | Eğitimin komut satırı girişi |
| [benchmark.py](../benchmark.py) | Benchmark'ın komut satırı girişi |
| [tablolar.py](../tablolar.py) | Benchmark sonuçlarından birleşik ve koşul başına tablolar |
| [tools/replay.py](../tools/replay.py) | Bölümü karar kaydından birebir yeniden oynatma |
| [simulation_app/ui/main_window.py](../simulation_app/ui/main_window.py) | Tkinter GUI (koşul ve dünya seçimi, model izleme, eğitimi başlatma) |
| [tests/](../tests/) | 27 birim testi (§13) |

---

## 2. Nasıl çalıştırılır

```bash
cd Simulation && source .venv/bin/activate          # Python 3.13, torch, numpy, scipy, pyarrow

# Eğitim (yeni koşu ya da kaldığı yerden devam; her çalıştırma en fazla 10 iterasyon)
python train.py --name ana

# Benchmark (eğitimde görülmemiş ortak dünyalar) + tablolar
python benchmark.py --run runs/ana --out results/bench_ana --episodes 200
python tablolar.py results/bench_ana                 # yalnızca tabloları yeniden üret

# Bir bölümü kayıttan yeniden oynat
python tools/replay.py --run runs/ana --iteration 12 \
    --condition duvarli_ruzgarli/esik_200/drone_05/hedef_010 --episode 3

# GUI
python ground_main.py

# Testler
python -m unittest discover -s tests -t .
```

**Eğitimi durdurmak:** Ctrl+C güvenlidir. Aynı komut kaldığı yerden devam eder. Mac'in kapağını kapatmayın; ekran kapanabilir (§8.6).

---

## 3. Bir simülasyon adımı

`engine.move_uavs()` ([engine.py:297](../simulation_core/engine.py#L297)) bir adımdır:

```
1. context = _build_context()          salt-okunur görünüm; duvar ve bölge YOK
2. plan    = algorithm.build_plan(ctx)  DQN: tüm drone'lar karar verir (§6.4)
3. _apply_plan(plan)                   sıra: free → goal → relay → slave; değişen drone'lar ölçülür
4. _advance_uavs()                     drone'lar SIRAYLA bir adım hareket eder (rüzgâr, duvar, kurallar)
5. next_context = _build_context()
6. algorithm.finish_step(ctx, next)    DQN: ödül bileşenleri, terminal kontrolü (§6.6)
```

- **Plan uygulama sırası** sabittir ([_apply_plan_inner](../simulation_core/engine.py#L398)). Her atama önce `_free_uav` çağırır ([:505](../simulation_core/engine.py#L505)); bu çağrı ekibi dağıtır ve hedefi bırakır.
- `_apply_plan` ([:390](../simulation_core/engine.py#L390)), **plan yüzünden** görevi değişen drone'ları `last_plan_changes` alanına yazar. Bu ölçüm algoritmadan bağımsızdır; karar değişimi bileşeni tüm algoritmalar için bununla hesaplanır (§7).
- **Hareket sıralıdır.** Kalkanı olan bir algoritma (Bağlantı-korumalı) her drone'dan önce güncel bağlamı görür. Kalkanı olmayan algoritmalarda bağlam kurulmaz ([vetoes, :461](../simulation_core/engine.py#L461)). Gerekçe (kodda): gereksiz hesap; davranış aynıdır.

---

## 4. Ortam ve fizik

### 4.1 Roller ve hareket kuralları (D10: aynen korundu)

| Rol | Hareket ([_advance_uavs, engine.py:457](../simulation_core/engine.py#L457)) |
|---|---|
| Leader | Hedefine düz çizgide `hız` kadar ilerler; kalan mesafe ≤ hız ise hedefe oturur ve hedef `Visited` olur ([uav.py:50-69](../simulation_app/domain/uav.py#L50-L69)). Ardından drone ve ekibi `Free` olur |
| Slave | **Yalnızca** liderine uzaklığı > 0.8 × eşik ise liderine doğru gider ([engine.py:499](../simulation_core/engine.py#L499)) |
| Relay | Relay noktasına gider. Nokta = lider ile liderin ekibi dışındaki en yakın düğümün orta noktası ([compute_relay_point](../algorithms/reinforcementagent.py#L208)). Her adım yeniden hesaplanır ve 10 px'den fazla kaydıysa güncellenir ([_dynamic_relay_updates, model.py:293](../algorithms/model.py#L293)) |
| Free | Hareket etmez |

**Gerekçe (karar D10):** RL yalnızca bu kurallar arasından seçim yapmayı öğrenir; kuralların kendisi el yazımıdır. Makalede "el yazımı politika yok" denirken bu kurallar ayrıca belirtilmelidir.

### 4.2 Haberleşme ve kopma

- **Darboğaz oranı:** `b = (en küçük yayılan ağacın en uzun kenarı) / eşik` ([bottleneck_edge](../algorithms/reinforcementagent.py#L142)). Graf ancak ve ancak `b ≤ 1` ise bağlıdır.
- **Kopma:** `b > 1`. Kopma bölümü bitirir. Bölüm koşucusu, kopmanın gerçekleştiği adımı ve en zayıf halkanın iki ucunu (drone numarası ve konumu) kaydeder.
- **Riskli adım:** `b > 0.9`.

### 4.3 Duvarlar ([walls.py](../simulation_core/walls.py))

- **Biçim:** Doğru parçasıdır; sayı 2–4, uzunluk 80–250 px. Drone, hedef ve merkeze en az 25 px, birbirine en az 25 px uzaktadır.
- **Haberleşme:** Duvarlar haberleşmeyi engellemez, yalnızca hareketi engeller.
- **Kayma:** Hareket bir duvarı keserse drone duvar boyunca **tam hızla kayar**. Kayma yönü, hareketin duvara paralel bileşeninin işaretidir. Dik çarpmada hedefe giden yolu kısa tutan uç seçilir.
- **Kayma hafızası ve görev anahtarı:** Kayma yönü hafızada tutulur, ama hafıza **görev anahtarına** bağlıdır: rol + hedef + lider ([_task_key, engine.py:203](../simulation_core/engine.py#L203); [_step, :211](../simulation_core/engine.py#L211)). Drone'un görevi değişirse hafıza silinir; yeni yol açıksa drone doğrudan gider.
  - **Gerekçe (karar D11):** Duvar drone'u "karşıya geçene kadar hapsetmez". Yol bulma veya yönlendirme yoktur.
  - **Gerekçe (kodda):** Hafıza olmazsa drone, hedefin duvar üzerindeki dik iz düşümünde salınır ([walls.py:11-13](../simulation_core/walls.py#L11-L13)).
- **Ölçüm:** Temas ve takılma drone başına sayılır ([_on_wall_contact, :237](../simulation_core/engine.py#L237)).

### 4.4 Rüzgâr bölgeleri ([slow_zones.py](../simulation_core/slow_zones.py))

- **Biçim:** Daire; sayı 2–4, yarıçap 60–140 px. İçindeki drone'un hızı × 0.5 olur. Bölgeler üst üste binerse çarpan bir kez uygulanır.
- **Makalede dikkat:** Bu gerçek bir rüzgâr modeli değildir; yönü yoktur, drone'u sürüklemez, yalnızca hızı düşürür.

### 4.5 Gözlemlenmezlik

- Bağlam duvar ve bölge alanı içermez. Bağlamdaki hız alanı nominal hızdır; rüzgâr çarpanı yalnızca o hareket için uygulanır, sonra geri alınır.
- Ajanın bozucuları hissettiği **tek kanal** gerçekleşen hareket vektörüdür: konum farkı / nominal hız ([model.py finish_step](../algorithms/model.py#L356); gözlem §6.2).
- Ajanın hafızası (yinelemeli ağ, inanç durumu) yoktur.

---

## 5. Ortak dünya ve koşul ızgarası

### 5.1 Dünya ([worlds.py](../simulation_core/worlds.py))

Bir dünya yalnızca **(ana tohum, bölüm, indeks)** ile belirlenir. Drone sayısından, hedef sayısından, ortamdan ve eşikten bağımsızdır.

| Öğe | Nasıl üretilir |
|---|---|
| Tohum | `SHA-256("uav-world", ana tohum, bölüm, indeks)` ([derive_seed, :64](../simulation_core/worlds.py#L64)). Bölüm ∈ {`train`, `bench`}; iki tohum uzayı kesişmez (D5) |
| Rastgele akışlar | Her katmanın ayrı akışı vardır: merkez, duvar, bölge, drone, hedef. Biri değişirse diğerleri değişmez |
| Merkez (sürü üssü) | Tuvalin ortadaki %50'lik bölgesinde |
| Duvarlar, bölgeler | §4.3, §4.4. Duvarlar yalnızca merkezden uzak tutulur |
| Hedefler | 100 hedef, sıralı. Kenardan ≥ 40 px, duvardan ≥ 25 px, birbirinden ≥ 50 px, merkezden ≥ 30 px uzakta |
| Drone çekilişleri | 20 drone × 64 çekiliş (ebeveyn seçici, açı, uzaklık çarpanı), **eşik biriminde** |

**Drone yerleşimi** ([uav_layout, :116](../simulation_core/worlds.py#L116)):
- Drone 0, merkezin 0–0.3 × eşik yakınına konur.
- Drone i, daha önce yerleşmiş bir drone'a 0.3–0.9 × eşik uzaklığa konur.
- Çekiliş geçersizse (harita dışı, duvara < 25 px, başka drone'a < 8 px) aynı listedeki bir sonraki çekiliş denenir. Hiçbiri olmazsa deterministik halka taraması yapılır.
- **Sonuç:** Merkez ve zincirin şekli tüm eşiklerde aynıdır. Mutlak konumlar harita sınırının izin verdiği kadar aynı kalır (D4). Ölçülen oran: drone'ların ilk çekilişini kullanabildiği oran eşik 50'de %85, 100'de %93, 200'de %89, 500'de %61'dir. 500'de zincir harita sınırına dayanır.
- **Ön ek özelliği:** Drone i yalnızca 0..i−1'e bağlıdır. Bu yüzden 3 drone'luk düzen, 5 drone'luğun ilk 3'üdür ve **her ön ek her eşikte bağlı bir ağdır**. Bu özellik testle doğrulanır.

**Parmak izleri:**
- `fingerprint` ([:96](../simulation_core/worlds.py#L96)): eşikten bağımsız dünya içeriğinin SHA-256'sı, ilk 16 hex.
- `layout_fingerprint(eşik)`: o eşikteki drone yerleşiminin özeti.
- Her bölüm satırına ikisi de yazılır. `tablolar.py` aynı bölüm numarasında tüm hücrelerin aynı dünyayı, aynı eşikte aynı yerleşimi kullandığını doğrular (§10.3).

**Motora yükleme** ([load_into_engine, :223](../simulation_core/worlds.py#L223)): Koşulun ön ekini motora yükler, eşiği ayarlar ve duvar/bölge katmanlarını ortama göre açıp kapatır. Eğitim, benchmark ve GUI bu tek fonksiyonu kullanır.

### 5.2 Koşullar ([conditions.py](../experiments/conditions.py))

| Faktör | Değerler |
|---|---|
| Ortam | `duvarsiz_ruzgarsiz`, `duvarli_ruzgarsiz`, `duvarsiz_ruzgarli`, `duvarli_ruzgarli` |
| Eşik | 50, 100, 200, 500 |
| Drone | 2, 3, 5, 10, 20 |
| Hedef | 1, 3, 5, 10, 20, 40, 50, 70, 100 |

- Toplam 720 koşul vardır.
- Her koşulun klasörü: `<ortam>/esik_<TTT>/drone_<NN>/hedef_<MMM>/` (D15). Örnek: `duvarli_ruzgarli/esik_200/drone_05/hedef_010/`.
- Komut satırında ızgara `--envs --thresholds --uavs --goals` ile daraltılabilir.

---

## 6. DQN ajanı

### 6.1 Yapılandırma ([AgentConfig, reinforcementagent.py:67](../algorithms/reinforcementagent.py#L67))

Tüm hiperparametreler bu nesnededir. Nesne kayıt dosyasına yazılır ve yüklemede karşılaştırılır. Tablo: §14.

### 6.2 Ham durum ve gözlem

**Snapshot** ([:228](../algorithms/reinforcementagent.py#L228)) bir adımın ham durumudur:
- **Drone başına:** konum, gerçekleşen hareket, rol, hedef, lider, relay noktası, rolde geçen süre, son kendi karar değişikliğinden beri geçen süre.
- **Hedef başına:** durum.
- **Ayrıca:** eşik, hız, adım.

**Gözlem ve adaylar yalnızca Snapshot'tan üretilir.** Bu yüzden global öğrenici, diske yazılmış ham durumlardan özellikleri aynen yeniden hesaplayabilir. `pack` ve `unpack` ile aynı sonucun çıktığı testle doğrulanır.

**Gözlem: 217 boyut** ([Features.observations, :366](../algorithms/reinforcementagent.py#L366)). Mesafeler hem harita köşegenine göre (yön için) hem eşik birimine göre (bağlantı için, 10'da kırpılır) verilir.

| Blok | Boyut | İçerik |
|---|---|---|
| Genel | 10 | Ziyaret oranı; kalan hedef/100; log(kalan); drone/20; eşik/500; log(eşik/50); darboğaz oranı; alarm (b > 0.9); adım/maks; hız/eşik |
| Kendi | 13 | Rol one-hot (4); rolde süre; son değişimden beri süre; gerçekleşen hareket / hız (2; **duvar ve rüzgârı hissetmenin tek kanalı**); en yakın drone uzaklığı; darboğaz kenarının ucu mu; eklem noktası mı (Tarjan); konum (2) |
| Kendi hedef noktası | 4 | Rolüne göre hedef / lider / relay noktası |
| Diğer drone'ların merkezi | 2 | Göreli konum |
| En yakın 6 drone | 6 × 14 | Göreli konum ve uzaklık, rol, "lideri ben miyim", "benim liderim o mu", onun hedef noktası |
| En yakın 8 ziyaret edilmemiş hedef | 8 × 8 | Göreli konum ve uzaklık, atanmış mı, benim hedefim mi, bana en yakın diğer drone'un hedefe uzaklığı, hedefe en yakın drone ben miyim |
| Hedef histogramı | 24 | **Tüm** ziyaret edilmemiş hedefler: 8 yön × 3 halka (< 150, 150–400, > 400 px), log sayı |
| Drone histogramı | 16 | Tüm diğer drone'lar: 8 yön × 2 halka (< eşik, ≥ eşik) |

**Gerekçe (karar D9):** Attention yok. "En yakın K" blokları yerel ayrıntıyı verir. Kutupsal histogramlar ise 100 hedefin ve 20 drone'un **hepsini** sabit boyutta özetler. v1'de yalnızca en yakın 6 hedef görünüyordu, geri kalanlar tek bir ortalama noktaya gömülüyordu.

### 6.3 Adaylar: 24 boyut ([candidates, :485](../algorithms/reinforcementagent.py#L485); [candidate_features, :520](../algorithms/reinforcementagent.py#L520))

Bir drone'un aday eylemleri:
- `keep`: **her zaman var** ve her drone'un ilk adayı.
- `free`: drone `Free` değilse.
- `leader+g`: en yakın 24 `Free` hedef için birer aday; drone'un kendi hedefi hariç.
- `slave+v`, `relay+v`: diğer her drone için birer aday. Takip döngüsü oluşturacaksa ya da drone zaten o bağdaysa hariç.

En fazla 2 + 24 + 2 × 19 = 64 aday olur.

Aday özellikleri şunlardır:
- tür one-hot ve "değişim mi" bayrağı,
- adayın hedef noktası,
- lider adayı için: hedefe başka bir drone'un uzaklığı, en yakın diğer hedef, hedefin çevresindeki hedef yoğunluğu,
- slave/relay adayı için: karşı drone'un rolü, bağları, takipçi sayısı ve hedef noktası,
- keep adayı için: rolde geçen süre.

### 6.4 Her adımda karar ([build_plan, model.py:155](../algorithms/model.py#L155))

1. Bağlamdan Snapshot kurulur. Tüm drone'ların gözlemi ve adayları **tek seferde** çıkarılır, ağ tüm adayları **tek toplu ileri geçişle** puanlar: (aday sayısı × 5) Q değeri.
2. Drone'lar **en yüksek toplam Q'ya göre** sıralanır. Her drone, kendinden önce atanan drone'ların bu adımdaki seçimlerinden sonra hâlâ geçerli olan en yüksek Q'lu adayını alır.
   - Geçerliliği [VirtualRoles](../algorithms/reinforcementagent.py#L558) denetler. Bu sınıf motorun plan uygulama sırasını ve `_free_uav` yan etkilerini sanal olarak uygular. Aynı adımda iki drone aynı hedefe gidemez, takip döngüsü oluşmaz, motorun işleme sırasıyla çelişen atama yapılmaz.
   - **Doğrulama:** Rastgele politikayla binlerce adımda, ajanın beklediği roller ile motorun uyguladığı roller arasında **0 uyuşmazlık** ölçüldü (test).
3. **Keşif (eğitimde):** Her drone her adımda ε olasılıkla keşfeder. Keşifte 0.95 olasılıkla `keep`, aksi hâlde rastgele geçerli bir aday seçilir.
4. **Plan:** Yalnızca kararı **değişen** drone'lar plana yazılır, **karar sırasıyla**. Motor aynı türdeki atamaları tuple sırasıyla işler; sanal denetim de aynı sırayı varsayar.

**Gerekçe (karar D6):** 20 adımlık zorunlu karar sayacı kaldırıldı. Ajan her an fikir değiştirebilir; fikir değiştirmenin bedelini ödülden öğrenir (§6.5).

### 6.5 Ödül bileşenleri ([team_reward, reinforcementagent.py:115](../algorithms/reinforcementagent.py#L115))

| Bileşen | Kim alır | Değer |
|---|---|---|
| visit | Takım | +1 × bu adımda yeni ziyaret edilen hedef |
| success | Takım | +5, tüm hedefler kopmadan bittiğinde |
| disconnect | Takım | −(2 + kalan hedef + 5), graf koptuğunda (terminal) |
| step | Takım | −0.002, her adım |
| switch | **Yalnızca değiştiren drone** | −0.02, drone kararını değiştirdiği adımda |

- **Gerekçe (kodda), kopma cezası:** Ceza, kalan potansiyel ödülden büyük olmalı; yoksa erken kopma, gelecekteki adım maliyetinden kaçmanın yolu olur. γ = 0.995 ile adım maliyetlerinin sonsuza kadar indirimli toplamı 0.4'tür; kopma cezası en az 8'dir.
- **Gerekçe (karar D7), değişim maliyeti:** "Sürekli fikir değiştirmek zararlı" bilgisi kural olarak değil, ödülden öğrenilir. 0.02, 10 adımlık adım maliyetine eşittir. Motorun kendi yaptığı rol değişiklikleri (ör. ziyaret sonrası Free olma) drone'un kararı olmadığı için **ceza almaz**.

### 6.6 Geçişler ve terminal ([model.py](../algorithms/model.py))

- **SMDP parçaları:** Bir drone'un geçişi şu durumlarda kapanır:
  - drone yeni bir karar (keep dışı) verdiğinde, ya da
  - adım numarası `keep_chunk = 10`'un katı olduğunda (tüm drone'lar için hizalı).

  Bileşen ödülleri geçiş boyunca γ^i ile birikir ([finish_step, :356](../algorithms/model.py#L356)); hedefte γ^k kullanılır.
- **Gerekçe (çıkarım):** Her adımı ayrı geçiş yapmak veriyi 10 kat büyütür. Ardışık keep'ler aynı seçeneğin devamıdır.
- **Terminal ve kesme ayrımı:** Kopma ve başarı gerçek terminaldir (bootstrap yok). Adım sınırı (4000) terminal **değildir**; sonraki durumdan bootstrap yapılır ([:408](../algorithms/model.py#L408)).

### 6.7 Ağ: ödül ayrıştırmalı Q ([DecomposedQNet, reinforcementagent.py:656](../algorithms/reinforcementagent.py#L656))

```
gözlem (217) ─ MLP [Linear·LayerNorm·ReLU] × enc_layers ─► o (H) ─┐
                                                                   ├─ MLP × head_layers ─ Linear(H → 5) ─► Q_visit, Q_success, Q_disconnect, Q_step, Q_switch
aday   (24)  ─ MLP [Linear·LayerNorm·ReLU] × enc_layers ─► c (H) ─┘
```

- **Varsayılan boyut:** H = 256, enc_layers = 2, head_layers = 2 → **395.269 parametre**. Derinlik ve genişlik yapılandırmadan gelir (`train.py --hidden --enc-layers --head-layers`).
- **Eylem seçimi:** Toplam Q = Σ bileşenler.
- **Öğrenme hedefi** ([train_batch, :766](../algorithms/reinforcementagent.py#L766)): Double DQN. Sonraki eylem `a* = argmax_a Σ_c Q_c^online(s', a)` ile seçilir. Her bileşenin hedefi `y_c = r_c + γ^k (1 − done) Q_c^target(s', a*)`. Kayıp = Σ_c Huber(Q_c(s, a), y_c).
- **Diğer bileşenler:** Polyak τ = 0.005, AdamW (3·10⁻⁴, wd 10⁻⁴), gradyan kırpma 10.
- **Gerekçe (karar D8):** Ajan her bileşeni ayrı öğrenir. Karar kaydında her seçimin bileşen Q'ları tutulur. Böylece "bu seçimi kopma riski yüzünden yapmadı" gibi açıklamalar veriyle gösterilebilir (literatür: reward decomposition, Juozapaitis ve ark. 2019).

### 6.8 Kayıt dosyası

- **Tam kayıt** ([save_checkpoint, :817](../algorithms/reinforcementagent.py#L817)): yapılandırma + online + hedef ağ + optimizer + sayaçlar.
- **İterasyon kayıtları** (`model_iter_XXXX.pt`): yalnızca ağırlıklar.
- **Yükleme:** Gözlem sürümü (9) ve yapılandırma uyuşmazsa kayıt reddedilir.

---

## 7. Ortak bölüm koşucusu ve metrikler

[run_episode, episode.py:49](../experiments/episode.py#L49). Eğitim, benchmark ve yeniden oynatma bu tek fonksiyonu kullanır (D16).

- **Bitiş kuralı** her algoritma için aynıdır: kopma (`b > 1`) → başarı (tüm hedefler) → zaman aşımı (`max_steps`).
- **Ödül ayrışımı** tüm algoritmalar için DQN'in ödül fonksiyonuyla aynı hesaplanır. Değişim bileşeni motorun `last_plan_changes` ölçümünden gelir.

**Bölüm satırındaki alanlar:**

| Grup | Alanlar |
|---|---|
| Kimlik | ortam, eşik, drone, hedef, dünya bölümü ve indeksi, dünya ve yerleşim parmak izi, (eğitimde) iterasyon, bölüm, ε, yerel güncelleme sayısı ve kayıp; (benchmark'ta) algoritma, model sha256, kod commit'i |
| Sonuç | bitiş, başarı, kopma, zaman aşımı, ziyaret, kapsama, adım |
| Ödül | r_visit, r_success, r_disconnect, r_step, r_switch, toplam, ceza toplamı |
| Davranış | karar değişikliği sayısı, toplam yol, duvar teması ve takılma, rüzgârdaki drone-adım, riskli adım, en büyük darboğaz oranı |
| Kopma yeri | kopma adımı, en zayıf halkanın iki drone'u ve konumları, kenar uzunluğu (kopma yoksa −1 / NaN) |
| Süre | toplam süre, ms/adım |

---

## 8. İterasyonlu eğitim

[training.py](../experiments/training.py), giriş [train.py](../train.py).

### 8.1 Bir iterasyon

1. **Plan** ([_plan_iteration, :424](../experiments/training.py#L424)): koşul başına bölüm sayısı E_t, global güncelleme sayısı G_t ve ε_t belirlenir.
2. **Toplama** ([collect_condition, :183](../experiments/training.py#L183)): 720 koşulun her biri ayrı bir iştir; ağır işler önce çalıştırılır. Her iş:
   - Global modelin iterasyon başındaki ağırlıklarının bir kopyasıyla başlar.
   - E_t bölüm koşar. Bölüm j'nin dünyası `build_world("train", t·1000 + j)`'dir ve **tüm koşullarda aynıdır**.
   - Kendi bölümlerinden **yerel olarak öğrenir**: yerel replay, 500 geçiş ısınma, her 8 geçişte 1 güncelleme (batch 64). Böylece 2. bölüm 1.'den faydalanır.
   - Yerel kopyayı iş sonunda atar.
   - Geçişleri (ham durum) diske yazar: koşul başına en fazla 2000, deterministik rezervuar örneklemeyle.
3. **Global öğrenme** ([global_phase, :316](../experiments/training.py#L316)):
   - Son 3 iterasyonun geçişleri yüklenir ([TransitionPool, :275](../experiments/training.py#L275)).
   - **Koşul-dengeli** örnekleme: önce koşul eşit olasılıkla seçilir, sonra o koşulun bir geçişi. Böylece 100 hedefli koşullar veriyi domine etmez.
   - Özellikler işçi süreçlerde ham durumdan yeniden hesaplanır ([featurize, :245](../experiments/training.py#L245)).
   - Global model G_t güncellemeyle eğitilir (batch 256).
   - `latest.pt` (optimizer dahil) ve `model_iter_t.pt` (yalnızca ağırlıklar) yazılır.
   - Pencereden çıkan iterasyonun geçiş dosyaları silinir ([:573](../experiments/training.py#L573)); gerekirse karar kaydından yeniden üretilebilirler.
4. **Özet:** `iter_t/ozet.md` (ortam / eşik / drone / hedef kırılımları), `ilerleme.parquet` (her iterasyon × koşul için ortalama metrikler; öğrenme eğrileri buradan çizilir), `state.json`.

**Gerekçe (karar D12):** "Her koşul kendi içinde öğrenir, iterasyon sonunda hepsi global modeli eğitir." Ağırlık ortalaması (federated averaging) yerine birleşik ve dengeli veriyle eğitim seçildi; daha kararlıdır.

### 8.2 Keşif

ε_t, 1.0'dan 0.05'e 40 iterasyonda doğrusal düşer; sonra 0.05'te kalır. Bir iterasyon içinde tüm koşullar için aynıdır.

### 8.3 Bütçe (D13)

- **Hedef:** Bir iterasyon ≈ 3 saat. Bunun %80'i toplamaya, %20'si global öğrenmeye ayrılır.
- **İlk iterasyon:** E = 2, G = 1500.
- **Sonraki iterasyonlar:** E ve G, bir önceki iterasyonun ölçülen sürelerinden hesaplanır. Toplama için 0,85 güvenlik payı uygulanır; artış iterasyon başına en fazla 2 kattır.
- **Adalet:** Bir iterasyon içinde **tüm koşullar aynı sayıda bölüm** koşar; E yalnızca iterasyonlar arasında değişir.
- **Gerekçe (kodda):** Politika iyileştikçe bölümler uzar (daha az erken kopma); bu yüzden sabit bir E, iterasyon süresini kontrolsüz büyütürdü.

### 8.4 Ölçülen performans (M4, 10 çekirdek)

| Ölçüm | Değer |
|---|---|
| Karar adımı, 20 drone / 100 hedef, eğitimsiz | ~3,5 ms (H = 256), ~2,7 ms (H = 128) |
| Yerel güncelleme (batch 64) | ~10–40 ms |
| Global güncelleme (batch 256, 6 özellik işçisi) | ~0,07 s |
| Dünya üretimi | ~1,3 ms |

### 8.5 Klasör yapısı

```
runs/<isim>/
  config.json            deney tanımı (ızgara, ajan, bütçe) — devam ederken bu esas alınır
  state.json             tamamlanan iterasyonlar, iterasyon geçmişi, her çalıştırmanın kod sürümü ve ortamı
  train.log              zaman damgalı log
  ilerleme.parquet       iterasyon × koşul ortalamaları
  global/latest.pt, global/model_iter_XXXX.pt
  iter_XXXX/plan.json, global.json, ozet.md, collect_times.jsonl
  iter_XXXX/<ortam>/esik_<T>/drone_<N>/hedef_<M>/
      episodes.parquet   bölüm başına 1 satır (en son yazılır = tamamlandı işareti)
      decisions.parquet  karar değişiklikleri
      transitions.npz    global öğrenme için ham durumlar (yalnızca son 3 iterasyon)
      trajectories.npz   örnek bölümlerin adım adım konum ve rolleri (~%1)
```

### 8.6 Kesinti, devam ve makineyi koruma

| Konu | Davranış |
|---|---|
| Çalıştırma başına iterasyon | Varsayılan **en fazla 10** iterasyon, sonra durur. Aynı komut kalınan yerden devam eder; toplam hedef 100 |
| Ctrl+C / SIGTERM | Bekleyen işler iptal edilir, işçiler hemen sonlandırılır ([_Pool, :446](../experiments/training.py#L446)). Ölçüldü: 0,3 sn |
| Atomik yazım | Yarım dosya hiçbir zaman "tamamlanmış" görünmez. Devam edince yalnızca eksik koşullar ve eksik aşamalar yapılır |
| Uyku engeli | `caffeinate -ims`, yalnızca eğitim süreci yaşarken ([_start_caffeinate, :473](../experiments/training.py#L473)). Başladığı loga yazılır. Ekran kapanabilir. **Kapak kapatılırsa macOS yine uyur**; eğitim duraklar, veri bozulmaz, uyanınca devam eder |
| Makineyi korumak | İşçiler düşük öncelikle (nice 10) ve tek iş parçacığıyla çalışır. Varsayılan işçi sayısı çekirdek − 2'dir. Geçişler diskte tutulur; RAM sınırlıdır |

---

## 9. Kayıt sistemi ve yeniden oynatma

[recording.py](../experiments/recording.py) (D14). Alan kontrolü şöyle sağlanır:

| Dosya | İçerik | Boyut kontrolü |
|---|---|---|
| `episodes.parquet` | Bölüm başına 1 satır (§7) | Küçük |
| `decisions.parquet` | **Yalnızca karar değişiklikleri**: adım, drone, karar sırası, tür, referans, keşif mi, bileşen Q'ları (5), toplam Q, en iyi alternatifin Q'su, konum, darboğaz oranı | float32, zstd; keep yazılmaz |
| `transitions.npz` | Ham durum çiftleri + eylem + bileşen ödülleri | Koşul başına ≤ 2000; yalnızca son 3 iterasyon tutulur |
| `trajectories.npz` | Örnek bölümlerde her adımın konumu (float16) ve rolü | Bölümlerin ~%1'i |

**Kanıtlanabilirlik:** Simülasyon deterministiktir. Bu yüzden **dünya + karar değişiklikleri kaydı** ile herhangi bir bölüm, ağ ağırlıkları olmadan, adım adım birebir yeniden oynatılabilir ([tools/replay.py](../tools/replay.py)). Bu, bölüm sırasında yerel model her birkaç adımda bir güncellense de geçerlidir. Araç, kayıttaki özetle yeniden oynatmayı alan alan karşılaştırır. Eğitimden alınan bölümlerde sonuç: **"BİREBİR AYNI"**.

---

## 10. Benchmark ve tablolar

### 10.1 Benchmark ([benchmark.py](../benchmark.py))

- **Koşullar:** Eğitimle aynı ızgara.
- **Dünyalar:** `bench` bölümünden k = 0..N−1. Eğitimde hiç kullanılmamış ama tüm koşul ve algoritmalar için aynı.
- **Algoritmalar:** Varsayılan `dqn` (global model, ε = 0), `greedy_distance`, `connectivity_current`. Liste bir parametredir (D17).
- **Kanıt:** Her satırda dünya ve yerleşim parmak izi, DQN için model dosyasının SHA-256'sı ve kod commit'i bulunur.
- **Protokol kilidi:** Çıktı klasörü ilk çalıştırmada ana tohum, adım sınırı ve model özetiyle kilitlenir; başka bir modelle aynı klasöre yazmak reddedilir.
- **Kesinti:** Parça parça (varsayılan 25 bölüm) atomik yazılır; aynı komut devam eder.
- **Ölçülen hız:** Küçük bir ızgarada 960 bölüm 0,7 dakikada koştu. Tam ızgara (720 koşul × 3 algoritma × N) çok daha uzun sürer; 20 drone / 100 hedef hücreleri en ağırlarıdır.

### 10.2 Çıktılar

```
<out>/benchmark.json                                   protokol kilidi, model, kod, ortam
<out>/<ortam>/esik_<T>/drone_<N>/hedef_<M>/<algoritma>/ep_*.parquet, decisions_*.parquet (DQN)
<out>/<ortam>/esik_<T>/drone_<N>/hedef_<M>/tablo.md    KOŞULUN KENDİ TABLOSU
<out>/tablolar/genel.md, genel.tex                     protokol, doğrulama, kırılımlar, test özeti
<out>/tablolar/matrisler.md                            her ortam × eşik için drone × hedef matrisleri
<out>/tablolar/ozet.csv, testler.csv
```

### 10.3 Tablolar ve istatistik ([tablolar.py](../tablolar.py), [stats.py](../experiments/stats.py))

- **Doğrulama** ([verify, :93](../tablolar.py#L93)): aynı bölümde tüm hücrelerin aynı dünyayı, aynı eşikte aynı yerleşimi kullandığı ve tüm hücrelerin aynı bölüm kümesini koştuğu kontrol edilir. Sonuç `genel.md`'nin protokol bölümüne yazılır.
- **Koşul tablosu:** Her algoritma için N, başarı % [Wilson %95 GA], kopma %, zaman aşımı %, kapsama %, tamamlama süresi, hedef/100 adım, yol/hedef, ödül ve **bileşenleri** (+ziyaret, +başarı, −kopma, −adım, −değişim), değişim/100 adım, duvar teması, rüzgâr maruziyeti, riskli adım. Altında eşleştirilmiş karşılaştırmalar yer alır.
- **Eşleştirilmiş testler** ([paired, :112](../tablolar.py#L112)), aynı dünyalar üzerinde:
  - başarı: McNemar kesin testi,
  - kapsama ve ödül: Wilcoxon işaretli sıra testi + rank-biserial etki büyüklüğü,
  - her metrik için tüm testler tek aile kabul edilip Holm–Bonferroni düzeltmesi.
- **Kırılımlar:** Ortam / eşik / drone / hedef gruplarında, gruptaki koşulların eşit ağırlıklı ortalaması. Test özeti: DQN'in her tabana göre "daha iyi / daha kötü / fark yok" sayıları.

---

## 11. Karşılaştırma algoritmaları

- **Greedy** ([greedy.py](../algorithms/greedy.py)): Her Free drone en yakın Free hedefe gider. Bağlantı mantığı yoktur. "Bağlantıyı hiç düşünmeyen" alt sınırdır.
- **Bağlantı-korumalı** ([current.py](../algorithms/current.py)): Kural tabanlıdır; her adım sıfırdan plan kurar. Bileşenleri 0.9 × eşikte hesaplar ve riskli bağlantıları Slave atamasıyla çözer.
  - **Kalkan** ([allow_movement](../algorithms/current.py#L98)): Bir drone'un nominal sonraki konumu ağı 0.99 × eşikte koparıyorsa hareket veto edilir.
  - **Makalede dikkat:** Kalkan merkezi bir kontroldür; DQN'de böyle bir kontrol yoktur. Kalkan duvar kaymasını tahmin etmez; bu yüzden duvarlı ortamlarda kopma ve takılma görülebilir. Karar gereği kalkan düzeltilmedi.

---

## 12. GUI

[main_window.py](../simulation_app/ui/main_window.py) (D16):

- **Koşul ve dünya paneli:** ortam, eşik (50 / 100 / 200 / 500), drone, hedef, dünya bölümü (eğitim/test) ve numarası seçilir. "Dünyayı Yükle" düğmesi eğitim ve benchmark ile **aynı üreticiyi** kullanır.
- **"Modeli İzle":** Seçilen koşunun son global modelini (`runs/<koşu>/global/latest.pt`) seçili dünyada ε = 0 ile canlı oynatır.
- **"Yapay Zeka Eğit":** `train.py --name <koşu>`'yu alt süreç olarak başlatır; yani **aynı kod** çalışır. Durdurma düğmesi Ctrl+C ile aynı güvenli yolu kullanır. Eğitimin son log satırı panelde görünür.
- **Algoritma listesi:** Greedy, Bağlantı-korumalı ve (eğitilmemiş) Drone DQN. Eğitilmiş model "Modeli İzle" ile kullanılır.

---

## 13. Testler

`python -m unittest discover -s tests -t .` → **27 test, hepsi geçiyor.**

| Test dosyası | Doğrulanan |
|---|---|
| [test_worlds.py](../tests/test_worlds.py) | Dünya determinizmi; eğitim ve test tohumlarının ayrılığı; **her ön ekin her eşikte bağlı olması**; konum geçerliliği (sınır, duvar mesafesi); merkezin tüm eşiklerde ortak olması; motora ön ek yüklemesi; 720 benzersiz klasör; görev değişince kayma hafızasının silinmesi (drone hapsedilmez) |
| [test_agent.py](../tests/test_agent.py) | **Sanal roller = motorun rolleri** (rastgele politika, binlerce kontrol, 0 uyuşmazlık); gözlem/aday boyutları ve ham durumdan aynen yeniden üretim; **karar kaydından birebir yeniden oynatma**; ödül ayrışımının tutarlılığı; yerel eğitim ve kayıt dosyası gidiş-dönüşü |
| [test_simulation.py](../tests/test_simulation.py) | Kayıt sistemi, kaydet/yükle, hız, algoritma değişimi, kenar durumları |

---

## 14. Tüm sabitler

| Sabit | Değer | Yer |
|---|---|---|
| Tuval | 960 × 760 px | [worlds.py:39-40](../simulation_core/worlds.py#L39-L40) |
| Hız | 5 px/adım | [episode.py:33](../experiments/episode.py#L33) |
| Adım sınırı | 4000 | `TrainerConfig.max_steps` |
| Gizli genişlik / kodlayıcı katmanı / baş katmanı | 256 / 2 / 2 | [AgentConfig](../algorithms/reinforcementagent.py#L67) |
| lr / weight decay / γ / τ / gradyan kırpma | 3·10⁻⁴ / 10⁻⁴ / 0.995 / 0.005 / 10 | AgentConfig |
| Ödül: ziyaret / başarı / adım / kopma tabanı / değişim | +1 / +5 / −0.002 / −2 / −0.02 | AgentConfig |
| keep_chunk / keşifte keep olasılığı | 10 / 0.95 | AgentConfig |
| K drone / K hedef / en fazla lider adayı | 6 / 8 / 24 | AgentConfig |
| Gözlem / aday boyutu / parametre | 217 / 24 / 395.269 | – |
| Yerel: replay / ısınma / güncelleme sıklığı / batch | 30.000 / 500 / 8 geçişte 1 / 64 | `TrainerConfig` |
| Global: batch / pencere / koşul başına geçiş tavanı | 256 / 3 iterasyon / 2000 | `TrainerConfig` |
| ε programı | 1.0 → 0.05, 40 iterasyon | `TrainerConfig` |
| Bütçe | 3 sa/iterasyon, %20 global, ilk E = 2, ilk G = 1500, güvenlik payı 0.85, artış ≤ ×2 | [_plan_iteration](../experiments/training.py#L424) |
| Çalıştırma başına iterasyon / toplam | 10 / 100 | `train.py` |
| Slave takip / relay güncelleme / alarm | 0.8 × eşik / 10 px / b > 0.9 | engine.py, model.py |
| Duvar / bölge | 2–4, 80–250 px, 25 px boşluk / 2–4, 60–140 px, × 0.5 | [worlds.py:52-62](../simulation_core/worlds.py#L52-L62) |
| Ana tohum / benchmark N | 2026 / 200 (varsayılan) | train.py, benchmark.py |

---

## 15. Sürüm tarihçesi

| Sürüm | Tarih | Özet |
|---|---|---|
| v1 (`700cdca`…`9c7924f`) | 18 Kasım – 7 Aralık 2026 | Ortam başına ayrı DQN modelleri, olay tabanlı karar (20 adım sayacı), takım ödülü, müfredatlı eğitim. Duvar fiziği üç kez değişti: dur → iz düşümü kadar kayma → tam hızla kayma. Modeller ve sonuçlar silindi; kodu git geçmişinde |
| **v2** (bu belge) | 8 Aralık 2026 | Tek global model, 720 koşul, ortak dünya (eğitim ve test ayrı), her adımda karar + değişim maliyeti, ödül ayrıştırmalı Q, iterasyonlu eğitim, Parquet kayıt + birebir yeniden oynatma, koşul klasörleri ve tablolar, GUI aynı kodla |

v1'in benchmark'ında DQN, kural tabanlı Bağlantı-korumalı algoritmayı hiçbir koşulda anlamlı biçimde geçemedi. Sonuçlar üç farklı duvar fiziğiyle üretilmişti. v2'nin gerekçesi budur.

---

## 16. Bilinen sınırlılıklar ve makalede dikkat

- **Tek eğitim tohumu.** Yapı tek bir koşu üretir. Tohumlar arası varyans için aynı yapılandırmayla farklı `--master-seed` değerleriyle ek koşular gerekir. Bu koşular farklı eğitim dünyaları da kullanır; benchmark dünyaları aynı kalır.
- **Eğitim dünyası boyutu, bütçeye bağlı.** İterasyon başına koşul başına bölüm sayısı ölçümle belirlenir; erken iterasyonlarda azdır. Raporlarken `state.json` içindeki gerçek değerler verilmelidir.
- **El yazımı kurallar** (relay orta noktası, Slave 0.8 × eşik, plan uygulama sırası) ajanın kontrolünde değildir.
- **Rüzgâr**, yalnızca hızı düşüren bölgelerdir; **duvarlar** haberleşmeyi engellemez.
- **Kalkan:** Bağlantı-korumalı algoritmanın kalkanı merkezi bir kontroldür; karşılaştırmada belirtilmelidir.
- **Kredi ataması:** Değişim maliyeti dışında ödül takım ödülüdür (bireysel kredi ataması ayrı bir çalışma başlığıdır).
- **Eşik 500:** 960 × 760'lık haritada ağ nadiren kopar. Bu koşul görece kolaydır; ayrıca drone yerleşim şekli eşik 500'de harita sınırı yüzünden en çok değişen koşuldur (%61).
