# Kod Dokümantasyonu (Mimari v2)

> **Amaç.** Kodun her parçasının ne yaptığını, nerede durduğunu (dosya:satır) ve neden öyle yazıldığını anlatır. Makale yazacak kişi, kodu değiştirecek kişi ve yeni deney kuracak kişi için tek başvuru kaynağıdır.
>
> **Bağlayıcı tasarım kararları** (D1–D22): [MIMARI_V2.md](MIMARI_V2.md). Bu belge o kararların koddaki karşılığını anlatır.
>
> **Gerekçe etiketleri.** **Gerekçe (karar)** = kullanıcıyla kararlaştırılan ve MIMARI_V2'de numaralı olan gerekçe. **Gerekçe (kodda)** = kaynak koddaki yorumda yazan gerekçe. **Gerekçe (çıkarım)** = kodda yazmayan, davranıştan çıkarılan gerekçe; makalede kullanmadan önce teyit edilmeli.
>
> Satır numaraları 8 Aralık 2026 akşamki çalışma ağacına göredir (v2.1: çoklu ziyaret, ground, Deep Sets, adım bütçesi); kod değişirse kayabilir.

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

960 × 760 piksellik 2B bir alanda N drone, M sabit hedefi ziyaret etmeye çalışır: **tek ziyaret** modunda her hedef bir kez, **çoklu ziyaret** modunda her hedef 3 kez (ziyaretler arasında en az 100 adım bekleme). Bu sırada haberleşme grafı hiç kopmamalıdır. İki düğüm arasındaki mesafe ≤ eşik ise aralarında kenar vardır; düğümler drone'lar ve (varsa) sürü merkezindeki **yer istasyonudur (ground)**. Her drone dört rolden birindedir: **Free** (bekliyor), **Leader** (hedefe gidiyor), **Slave** (lideri takip ediyor), **Relay** (lider ile ağ arasında ara noktada duruyor). Hareket kuralları sabittir. Rolleri **tek bir global DQN** seçer ve bu ağ 4 ortam × 2 ziyaret modu × 2 ground durumu × 4 eşik × 5 drone sayısı × 9 hedef sayısı = **2880 koşulun** hepsinde kullanılır. Her drone **her adımda** karar verir; "kararımı koru" (keep) seçeneği her zaman vardır ve **tüm serbest hedefler** lider adayıdır. Ağ tüm hedefleri ve tüm drone'ları Deep Sets kodlayıcılarıyla ayrı ayrı görür. Ödül beş bileşene ayrılmıştır: ziyaret, başarı, kopma, adım, karar değişimi. Ağ her bileşen için ayrı bir Q tahmini üretir. Ajana gösterilmeyen iki bozucu vardır: **duvarlar** (hareketi engeller) ve **rüzgâr bölgeleri** (hızı yarıya indirir). Eğitim iterasyonludur ve adım bütçesiyle tekrarlanabilirdir: her koşul global ağın bir kopyasıyla sabit sayıda adım boyunca kendi içinde öğrenir; iterasyon sonunda tüm koşulların verisi global ağı eşit ağırlıkla eğitir. Makale için en az 3 eğitim tohumu koşulur. Değerlendirme, eğitimde hiç görülmemiş ama tüm koşul ve algoritmalar için aynı olan dünyalarda yapılır.

---

## 1. Dosya haritası

| Dosya | Görev |
|---|---|
| [simulation_core/engine.py](../simulation_core/engine.py) | Simülasyon motoru: adım döngüsü, adım saati, çoklu ziyaret sayacı, plan uygulama, hareket, duvar kayması, rüzgâr, ölçüm kancaları |
| [simulation_core/config.py](../simulation_core/config.py) | `SimulationConfig`: ziyaret modu, bekleme süresi, saat türü (`clock`), hedef başına ziyaret sayısı (`revisit_visits`) |
| [simulation_core/walls.py](../simulation_core/walls.py) | Duvar geometrisi, üretimi, duvar boyunca kayma |
| [simulation_core/slow_zones.py](../simulation_core/slow_zones.py) | Rüzgâr (yavaşlatma) bölgeleri |
| [simulation_core/worlds.py](../simulation_core/worlds.py) | **Ortak dünya üretici** (eğitim + benchmark + GUI), ground'lu hedef yerleşimi, parmak izleri, motora yükleme |
| [simulation_core/algorithm_api.py](../simulation_core/algorithm_api.py) | Algoritma arayüzü: salt-okunur görünümler, plan nesneleri |
| [simulation_core/registry.py](../simulation_core/registry.py) | Algoritmaları paketlerden otomatik keşfeder |
| [simulation_core/topology.py](../simulation_core/topology.py) | Mesafe matrisi, bağlı bileşenler, riskli bağlantılar |
| [simulation_app/domain/uav.py](../simulation_app/domain/uav.py), [goal.py](../simulation_app/domain/goal.py) | Drone ve hedef sınıfları, hareket primitifi, ziyaret, bekleme sonrası yeniden serbest kalma |
| [algorithms/reinforcementagent.py](../algorithms/reinforcementagent.py) | Ajanın çekirdeği: yapılandırma, ödül, ham durum (Snapshot), vektörel özellikler ve kümeler, sanal rol denetimi, Deep Sets kodlayıcıları, ödül ayrıştırmalı ağ, replay, öğrenici, kayıt |
| [algorithms/model.py](../algorithms/model.py) | `DroneDQNAlgorithm`: motor ile ajan arasındaki köprü (her adımda karar, ziyaret kuralı, geçiş biriktirme, karar kaydı, yeniden oynatma) |
| [algorithms/greedy.py](../algorithms/greedy.py), [current.py](../algorithms/current.py) | Karşılaştırma algoritmaları |
| [experiments/conditions.py](../experiments/conditions.py) | Koşul ızgarası (ziyaret ve ground dahil) ve sonuç klasör adları |
| [experiments/episode.py](../experiments/episode.py) | **Ortak bölüm koşucusu** (eğitim, benchmark, yeniden oynatma aynı kodu kullanır); koşula göre motor kurulumu |
| [experiments/recording.py](../experiments/recording.py) | Koşul başına kayıt (Parquet/NPZ), rezervuar örnekleme |
| [experiments/training.py](../experiments/training.py) | İterasyonlu eğitici: kalibrasyon, toplama, global öğrenme, adım bütçesi, devam etme, uyku engeli |
| [experiments/storage.py](../experiments/storage.py) | Atomik yazım, kod sürümü ve ortam bilgisi |
| [experiments/stats.py](../experiments/stats.py) | Wilson, t-GA, McNemar, Wilcoxon + rank-biserial, Holm |
| [train.py](../train.py) | Eğitimin komut satırı girişi |
| [benchmark.py](../benchmark.py) | Benchmark'ın komut satırı girişi (birden çok eğitim tohumu) |
| [tablolar.py](../tablolar.py) | Benchmark sonuçlarından birleşik, koşul başına ve tohumlar arası tablolar |
| [tools/replay.py](../tools/replay.py) | Bölümü karar kaydından birebir yeniden oynatma |
| [simulation_app/ui/main_window.py](../simulation_app/ui/main_window.py) | Tkinter GUI (koşul ve dünya seçimi, model izleme, eğitimi başlatma) |
| [tests/](../tests/) | 32 birim testi (§13) |

---

## 2. Nasıl çalıştırılır

```bash
cd Simulation && source .venv/bin/activate          # Python 3.13, torch, numpy, scipy, pyarrow

# Eğitim: 3 tohum (yeni koşu ya da kaldığı yerden devam; her çalıştırma en fazla 10 iterasyon)
python train.py --name ana_s0 --seed 0
python train.py --name ana_s1 --seed 1
python train.py --name ana_s2 --seed 2
# Kalibrasyonu atlayıp bütçeyi elle vermek (başka makinede tekrar için, §8.3):
python train.py --name ana_s0 --seed 0 --budget-scale <β> --global-updates <G>   # kalibrasyonsuz (değerler config.json'da)

# Benchmark (eğitimde görülmemiş ortak dünyalar; her koşu dqn_s<tohum> olur) + tablolar
python benchmark.py --run runs/ana_s0 runs/ana_s1 runs/ana_s2 --out results/bench_ana
python tablolar.py results/bench_ana                 # yalnızca tabloları yeniden üret

# Bir bölümü kayıttan yeniden oynat
python tools/replay.py --run runs/ana_s0 --iteration 12 \
    --condition duvarli_ruzgarli/ziyaret_tek/ground_var/esik_200/drone_05/hedef_010 --episode 3

# GUI
python ground_main.py

# Testler
python -m unittest discover -s tests
```

**Eğitimi durdurmak:** Ctrl+C güvenlidir. Aynı komut kaldığı yerden devam eder. Mac'in kapağını kapatmayın; ekran kapanabilir (§8.6).

---

## 3. Bir simülasyon adımı

`engine.move_uavs()` ([engine.py:302](../simulation_core/engine.py#L302)) bir adımdır:

```
0. saat: clock="step" ise current_time = adım sayısı (deneyler); "wall" ise gerçek saat (GUI'nin eski modları)
   revisit modunda _update_goal_states(): bekleme süresi dolan hedef yeniden Free olur
1. context = _build_context()          salt-okunur görünüm; duvar ve bölge YOK
2. plan    = algorithm.build_plan(ctx)  DQN: tüm drone'lar karar verir (§6.4)
3. _apply_plan(plan)                   sıra: free → goal → relay → slave; değişen drone'lar ölçülür
4. _advance_uavs()                     drone'lar SIRAYLA bir adım hareket eder (rüzgâr, duvar, kurallar);
                                       ziyarette goal.visit_count += 1, zaman damgası motorun saatiyle
5. next_context = _build_context()
6. algorithm.finish_step(ctx, next)    DQN: ödül bileşenleri, terminal kontrolü (§6.6)
7. bitiş: tek ziyarette tüm hedefler Visited; çoklu ziyarette tüm hedeflerde visit_count ≥ revisit_visits
```

- **Adım saati** ([config.py:13](../simulation_core/config.py#L13), `clock`): Deney koşucusu `clock="step"` kullanır; bekleme süresi ve ziyaret zamanları adım birimindedir, bu yüzden simülasyon deterministiktir (D18). GUI'nin eski saat tabanlı devriye modu `clock="wall"` ile değişmeden çalışır.
- **Plan uygulama sırası** sabittir ([_apply_plan_inner, :423](../simulation_core/engine.py#L423)). Her atama önce `_free_uav` çağırır ([:535](../simulation_core/engine.py#L535)); bu çağrı ekibi dağıtır ve hedefi bırakır.
- `_apply_plan` ([:415](../simulation_core/engine.py#L415)), **plan yüzünden** görevi değişen drone'ları `last_plan_changes` alanına yazar. Bu ölçüm algoritmadan bağımsızdır; karar değişimi bileşeni tüm algoritmalar için bununla hesaplanır (§7).
- **Hareket sıralıdır.** Kalkanı olan bir algoritma (Bağlantı-korumalı) her drone'dan önce güncel bağlamı görür. Kalkanı olmayan algoritmalarda bağlam kurulmaz ([vetoes, :486](../simulation_core/engine.py#L486)). Gerekçe (kodda): gereksiz hesap; davranış aynıdır.

---

## 4. Ortam ve fizik

### 4.1 Roller ve hareket kuralları (D10: aynen korundu)

| Rol | Hareket ([_advance_uavs, engine.py:482](../simulation_core/engine.py#L482)) |
|---|---|
| Leader | Hedefine düz çizgide `hız` kadar ilerler; kalan mesafe ≤ hız ise hedefe oturur ve hedef `Visited` olur ([uav.py:50-69](../simulation_app/domain/uav.py#L50-L69)). Motor hedefin ziyaret sayacını artırır ([engine.py:517](../simulation_core/engine.py#L517)). Ardından drone ve ekibi `Free` olur |
| Slave | **Yalnızca** liderine uzaklığı > 0.8 × eşik ise liderine doğru gider ([engine.py:529](../simulation_core/engine.py#L529)) |
| Relay | Relay noktasına gider. Nokta = lider ile liderin ekibi dışındaki en yakın **ağ düğümünün** (drone ya da ground) orta noktası ([compute_relay_point](../algorithms/reinforcementagent.py#L221)). Her adım yeniden hesaplanır ve 10 px'den fazla kaydıysa güncellenir ([_dynamic_relay_updates, model.py:321](../algorithms/model.py#L321)); ground varsa düğüm listesine eklenir ([model.py:325](../algorithms/model.py#L325)) |
| Free | Hareket etmez |

**Gerekçe (karar D10):** RL yalnızca bu kurallar arasından seçim yapmayı öğrenir; kuralların kendisi el yazımıdır. Makalede "el yazımı politika yok" denirken bu kurallar ayrıca belirtilmelidir.

### 4.2 Haberleşme ve kopma

- **Ağ düğümleri:** drone'lar + (ground koşullarında) yer istasyonu. Darboğaz, eklem noktaları ve kopma bu düğümler üzerinden hesaplanır ([Features.nodes](../algorithms/reinforcementagent.py#L338); bölüm koşucusu [episode.py:131-132](../experiments/episode.py#L131-L132)).
- **Darboğaz oranı:** `b = (en küçük yayılan ağacın en uzun kenarı) / eşik` ([bottleneck_edge](../algorithms/reinforcementagent.py#L155)). Graf ancak ve ancak `b ≤ 1` ise bağlıdır.
- **Kopma:** `b > 1`. Kopma bölümü bitirir. Bölüm koşucusu, kopmanın gerçekleştiği adımı ve en zayıf halkanın iki ucunu (drone numarası 1..N, **ground = 0**, ve konumu) kaydeder ([episode.py:153](../experiments/episode.py#L153)).
- **Riskli adım:** `b > 0.9`.

### 4.3 Duvarlar ([walls.py](../simulation_core/walls.py))

- **Biçim:** Doğru parçasıdır; sayı 2–4, uzunluk 80–250 px. Drone, hedef ve merkeze en az 25 px, birbirine en az 25 px uzaktadır.
- **Haberleşme:** Duvarlar haberleşmeyi engellemez, yalnızca hareketi engeller.
- **Kayma:** Hareket bir duvarı keserse drone duvar boyunca **tam hızla kayar**. Kayma yönü, hareketin duvara paralel bileşeninin işaretidir. Dik çarpmada hedefe giden yolu kısa tutan uç seçilir.
- **Kayma hafızası ve görev anahtarı:** Kayma yönü hafızada tutulur, ama hafıza **görev anahtarına** bağlıdır: rol + hedef + lider ([_task_key, engine.py:205](../simulation_core/engine.py#L205); [_step, :213](../simulation_core/engine.py#L213)). Drone'un görevi değişirse hafıza silinir; yeni yol açıksa drone doğrudan gider.
  - **Gerekçe (karar D11):** Duvar drone'u "karşıya geçene kadar hapsetmez". Yol bulma veya yönlendirme yoktur.
  - **Gerekçe (kodda):** Hafıza olmazsa drone, hedefin duvar üzerindeki dik iz düşümünde salınır ([walls.py:11-13](../simulation_core/walls.py#L11-L13)).
- **Ölçüm:** Temas ve takılma drone başına sayılır ([_on_wall_contact, :239](../simulation_core/engine.py#L239)).

### 4.4 Rüzgâr bölgeleri ([slow_zones.py](../simulation_core/slow_zones.py))

- **Biçim:** Daire; sayı 2–4, yarıçap 60–140 px. İçindeki drone'un hızı × 0.5 olur. Bölgeler üst üste binerse çarpan bir kez uygulanır.
- **Makalede dikkat:** Bu gerçek bir rüzgâr modeli değildir; yönü yoktur, drone'u sürüklemez, yalnızca hızı düşürür.

### 4.5 Gözlemlenmezlik

- Bağlam duvar ve bölge alanı içermez. Bağlamdaki hız alanı nominal hızdır; rüzgâr çarpanı yalnızca o hareket için uygulanır, sonra geri alınır.
- Ajanın bozucuları hissettiği **tek kanal** gerçekleşen hareket vektörüdür: konum farkı / nominal hız ([model.py finish_step](../algorithms/model.py#L391); gözlem §6.2).
- Ajanın hafızası (yinelemeli ağ, inanç durumu) yoktur.

### 4.6 Çoklu ziyaret (D18)

`ziyaret_coklu` koşullarında her hedef **3 kez** ziyaret edilmelidir ([REVISIT_VISITS, conditions.py:51](../experiments/conditions.py#L51)); ziyaretten sonra hedef **100 adım** ([REVISIT_COOLDOWN, :52](../experiments/conditions.py#L52)) `Visited` (bekliyor) kalır, sonra yeniden `Free` olur.

- **Motor kurulumu** ([sim_config, episode.py:42](../experiments/episode.py#L42)): `target_eval_mode="revisit"`, `clock="step"`, `threshold1 = 100` (bekleme), `revisit_visits = 3`. Tek ziyarette `single_visit` + `clock="step"`.
- **Sayaç:** Motor her ziyarette `goal.visit_count`'u artırır ve `last_visited_time`'ı adım numarasıyla yazar ([engine.py:517](../simulation_core/engine.py#L517)).
- **Bekleme ve tamamlanma** ([_update_goal_states, engine.py:348](../simulation_core/engine.py#L348)): Gereken sayıya ulaşmamış hedefte bekleme süresi dolunca hedef `Free` olur ([goal.py:95](../simulation_app/domain/goal.py#L95)); 3. ziyaretten sonra hedef kalıcı olarak `Visited` kalır.
- **Başarı:** tüm hedefler 3 kez, ağ kopmadan ([engine.py:341](../simulation_core/engine.py#L341); bölüm koşucusu `remaining_visits` ile, [episode.py:64](../experiments/episode.py#L64); başarı kontrolü [:143](../experiments/episode.py#L143)). **Kapsama** = yapılan ziyaret / gereken ziyaret.
- **Ödül:** her ziyaret +1; kopma cezası kalan **ziyaret** sayısıyla ölçeklenir (§6.5).
- **Ajan tarafı:** [visit_rule, model.py:120](../algorithms/model.py#L120) koşuldan (K, C) = (gereken ziyaret, bekleme) çıkarır; [goal_need, :128](../algorithms/model.py#L128) hedef başına kalan ziyareti verir. Snapshot bunları ve kalan bekleme süresini taşır (§6.2).
- **Makalede dikkat:** GUI'deki eski saat tabanlı devriye modu (sınırsız ziyaret, gerçek saat) bu deney modundan ayrıdır ve değişmedi.

---

## 5. Ortak dünya ve koşul ızgarası

### 5.1 Dünya ([worlds.py](../simulation_core/worlds.py))

Bir dünya yalnızca **(ana tohum, bölüm, indeks)** ile belirlenir. Drone sayısından, hedef sayısından, ortamdan, eşikten, ziyaret modundan ve ground'dan bağımsızdır.

| Öğe | Nasıl üretilir |
|---|---|
| Tohum | `SHA-256("uav-world", ana tohum, bölüm, indeks)` ([derive_seed, :73](../simulation_core/worlds.py#L73)). Bölüm ∈ {`train`, `bench`}; iki tohum uzayı kesişmez (D5) |
| Rastgele akışlar | Her katmanın ayrı akışı vardır: merkez, duvar, bölge, drone, hedef, ground hedefleri ([build_world, :260](../simulation_core/worlds.py#L260)). Biri değişirse diğerleri değişmez |
| Merkez (sürü üssü) | Tuvalin ortadaki %50'lik bölgesinde. Ground koşullarında yer istasyonu buradadır |
| Duvarlar, bölgeler | §4.3, §4.4. Duvarlar yalnızca merkezden uzak tutulur |
| Hedefler | 100 temel hedef, sıralı. Kenardan ≥ 40 px, duvardan ≥ 25 px, birbirinden ≥ 50 px, merkezden ≥ 30 px uzakta |
| Ground hedef çekilişleri | 100 hedef × 64 çekiliş (u, açı); yalnızca ground koşullarında kullanılır (§5.3) |
| Drone çekilişleri | 20 drone × 64 çekiliş (ebeveyn seçici, açı, uzaklık çarpanı), **eşik biriminde** |

**Drone yerleşimi** ([uav_layout, :207](../simulation_core/worlds.py#L207)):
- Drone 0, merkezin 0–0.3 × eşik yakınına konur.
- Drone i, daha önce yerleşmiş bir drone'a 0.3–0.9 × eşik uzaklığa konur.
- Çekiliş geçersizse (harita dışı, duvara < 25 px, başka drone'a < 8 px) aynı listedeki bir sonraki çekiliş denenir. Hiçbiri olmazsa deterministik halka taraması yapılır.
- **Sonuç:** Merkez ve zincirin şekli tüm eşiklerde aynıdır. Mutlak konumlar harita sınırının izin verdiği kadar aynı kalır (D4). Ölçülen oran: drone'ların ilk çekilişini kullanabildiği oran eşik 50'de %85, 100'de %93, 200'de %89, 500'de %61'dir. 500'de zincir harita sınırına dayanır.
- **Ön ek özelliği:** Drone i yalnızca 0..i−1'e bağlıdır. Bu yüzden 3 drone'luk düzen, 5 drone'luğun ilk 3'üdür ve **her ön ek her eşikte bağlı bir ağdır**. Drone 0 merkezin 0.3 × eşik yakınında olduğundan ground'lu ağ da başlangıçta bağlıdır. Bu özellikler testle doğrulanır.

**Parmak izleri:**
- `fingerprint` ([:107](../simulation_core/worlds.py#L107)): eşikten bağımsız dünya içeriğinin SHA-256'sı, ilk 16 hex.
- `layout_fingerprint(eşik)`: o eşikteki drone yerleşiminin özeti.
- `goal_fingerprint(drone, eşik, ground)` ([:125](../simulation_core/worlds.py#L125)): koşulda kullanılan hedef yerleşiminin özeti.
- Her bölüm satırına üçü de yazılır (`world_hash`, `layout_hash`, `goal_hash`). `tablolar.py` aynı bölüm numarasında tüm hücrelerin aynı dünyayı, aynı eşikte aynı drone yerleşimini, aynı (ground, drone, eşik) için aynı hedef yerleşimini kullandığını doğrular (§10.3).

**Motora yükleme** ([load_into_engine, :320](../simulation_core/worlds.py#L320)): Koşulun ön ekini motora yükler, eşiği ayarlar, `ground=True` ise yer istasyonunu merkeze koyar, hedefleri `goal_layout`'tan alır ve duvar/bölge katmanlarını ortama göre açıp kapatır. Eğitim, benchmark ve GUI bu tek fonksiyonu kullanır; deneylerde [load_condition, episode.py:59](../experiments/episode.py#L59) üzerinden çağrılır.

### 5.2 Koşullar ([conditions.py](../experiments/conditions.py))

| Faktör | Değerler |
|---|---|
| Ortam | `duvarsiz_ruzgarsiz`, `duvarli_ruzgarsiz`, `duvarsiz_ruzgarli`, `duvarli_ruzgarli` |
| Ziyaret | `tek`, `coklu` (§4.6) |
| Ground | `yok`, `var` (§5.3) |
| Eşik | 50, 100, 200, 500 |
| Drone | 2, 3, 5, 10, 20 |
| Hedef | 1, 3, 5, 10, 20, 40, 50, 70, 100 |

- Toplam 4 × 2 × 2 × 4 × 5 × 9 = **2880 koşul** vardır.
- `Condition` alanları: ortam, eşik, drone, hedef, `visit`, `ground` ([Condition, :59](../experiments/conditions.py#L59)). Türetilen özellikler: `revisit`, `has_ground`, `visits_required`, `cooldown`.
- Her koşulun klasörü: `<ortam>/ziyaret_<tek|coklu>/ground_<yok|var>/esik_<TTT>/drone_<NN>/hedef_<MMM>/` (D15; [folder, :101](../experiments/conditions.py#L101)). Örnek: `duvarli_ruzgarli/ziyaret_tek/ground_var/esik_200/drone_05/hedef_010/`.
- Anahtar ve klasörden geri dönüş: [from_key, :115](../experiments/conditions.py#L115), [from_folder, :120](../experiments/conditions.py#L120).
- Komut satırında ızgara `--envs --visits --grounds --thresholds --uavs --goals` ile daraltılabilir ([add_grid_arguments, :151](../experiments/conditions.py#L151)).

### 5.3 Ground ve hedef yerleşimi (D19)

- **Konum:** Yer istasyonu sürü merkezindedir ve ağın bir düğümüdür. Drone'lar ground'dan koparsa bölüm biter (§4.2).
- **Hedef menzili:** Hedefler ground'dan en fazla R = 0,8 × drone sayısı × eşik uzakta olur ([GROUND_REACH, conditions.py:55](../experiments/conditions.py#L55); [worlds.py:58](../simulation_core/worlds.py#L58)). **Gerekçe (karar D19):** 0,8, Slave takip kuralının katsayısıdır; zincir hâlinde N drone'un erişebileceği uzaklığın bir tahmini.
- **Yerleşim** ([goal_layout, worlds.py:132](../simulation_core/worlds.py#L132)): Hedef i için temel hedef i diskin içindeyse **aynen** kullanılır (ground'suz koşulla ortak). Değilse hedef i'ye ait sıralı çekilişlerden (disk içinde alan-uniform, r = R·√u) uygun olan ilki alınır; önce hedefler arası mesafe şartıyla, sonra şartsız. Hiçbiri olmazsa deterministik halka taraması yapılır ([_goal_fallback, :180](../simulation_core/worlds.py#L180)). Küçük disklerde hedefler arası en küçük mesafe ve merkez mesafesi diskle orantılı küçültülür.
- **Ön ek:** Yerleşim yalnızca (drone, eşik) ve önceki hedeflere bağlıdır; hedef ön eki korunur. Disk tüm haritayı kapsıyorsa (ör. 20 drone × eşik 500) yerleşim temel hedeflerle aynıdır (test).
- **Makalede dikkat:** Ground'lu koşullarda hedef konumları (drone, eşik) çiftine bağlıdır; aynı bölüm numarasında ground'lu ve ground'suz hücreler aynı hedefleri kullanmayabilir.

---

## 6. DQN ajanı

### 6.1 Yapılandırma ([AgentConfig, reinforcementagent.py:76](../algorithms/reinforcementagent.py#L76))

Tüm hiperparametreler bu nesnededir. Nesne kayıt dosyasına yazılır ve yüklemede karşılaştırılır. Tablo: §14.

### 6.2 Ham durum ve gözlem

**Snapshot** ([:241](../algorithms/reinforcementagent.py#L241)) bir adımın ham durumudur:
- **Drone başına:** konum, gerçekleşen hareket, rol, hedef, lider, relay noktası, rolde geçen süre, son kendi karar değişikliğinden beri geçen süre.
- **Hedef başına:** durum, kalan ziyaret (`goal_need`), yeniden serbest olmaya kalan bekleme (`goal_cool`).
- **Ayrıca:** eşik, hız, adım, ground konumu (yoksa `None`), gereken ziyaret sayısı (`visits_required`), bekleme süresi (`cooldown`).

Snapshot'ı motor bağlamından [snapshot, model.py:134](../algorithms/model.py#L134) kurar.

**Gözlem ve adaylar yalnızca Snapshot'tan üretilir.** Bu yüzden global öğrenici, diske yazılmış ham durumlardan özellikleri aynen yeniden hesaplayabilir. `pack` ve `unpack` ile aynı sonucun çıktığı testle doğrulanır.

**Bekleyen hedef:** kalan ziyareti > 0 olan hedef (bekleme sürecindeki hedefler dahil). **Serbest hedef:** durumu `Free` olan bekleyen hedef.

**Gözlem: 242 boyut** ([Features.observations, :426](../algorithms/reinforcementagent.py#L426)); formül `14 + 13 + 4 + 2 + 5 + k_uavs·14 + k_goals·10 + 40` ([obs_dim, :108](../algorithms/reinforcementagent.py#L108)). Mesafeler hem harita köşegenine göre (yön için) hem eşik birimine göre (bağlantı için, 10'da kırpılır) verilir.

| Blok | Boyut | İçerik |
|---|---|---|
| Genel | 14 | Yapılan/gereken ziyaret oranı; kalan ziyaret/300; log(kalan); drone/20; eşik/500; log(eşik/50); darboğaz oranı; alarm (b > 0.9); adım/maks; hız/eşik; çoklu ziyaret mi; K/3; bekleme/200; ground var mı |
| Kendi | 13 | Rol one-hot (4); rolde süre; son değişimden beri süre; gerçekleşen hareket / hız (2; **duvar ve rüzgârı hissetmenin tek kanalı**); en yakın drone uzaklığı; darboğaz kenarının ucu mu; eklem noktası mı (Tarjan, ground dahil grafta); konum (2) |
| Kendi hedef noktası | 4 | Rolüne göre hedef / lider / relay noktası |
| Diğer drone'ların merkezi | 2 | Göreli konum |
| Ground | 5 | Göreli konum ve uzaklık (4); ground uzaklığı / menzil R. Ground yoksa sıfır |
| En yakın 6 drone | 6 × 14 | Göreli konum ve uzaklık, rol, "lideri ben miyim", "benim liderim o mu", onun hedef noktası |
| En yakın 8 bekleyen hedef | 8 × 10 | Göreli konum ve uzaklık, atanmış mı, benim hedefim mi, bana en yakın diğer drone'un hedefe uzaklığı, hedefe en yakın drone ben miyim, kalan ziyaret/K, kalan bekleme/C |
| Hedef histogramı | 24 | **Tüm** bekleyen hedefler: 8 yön × 3 halka (< 150, 150–400, > 400 px), log sayı |
| Drone histogramı | 16 | Tüm diğer drone'lar: 8 yön × 2 halka (< eşik, ≥ eşik) |

Gözleme ek olarak her drone iki **küme** görür (§6.8):

| Küme | Eleman başına boyut | İçerik |
|---|---|---|
| Hedef kümesi ([goal_set, :560](../algorithms/reinforcementagent.py#L560)) | 11 | **Tüm bekleyen hedefler:** göreli konum (2) ve uzaklık; durum bayrakları (serbest, atanmış, bekliyor, kalan ziyaret/K, kalan bekleme/C); benim hedefim mi; bana en yakın diğer drone'un uzaklığı; ground uzaklığı |
| Drone kümesi ([uav_set, :583](../algorithms/reinforcementagent.py#L583)) | 15 | **Tüm diğer drone'lar:** göreli konum (2) ve uzaklık; rol (4); beni mi takip ediyor; ben onu mu takip ediyorum; hedef noktası (var mı, göreli konum, uzaklık); eklem noktası mı; darboğaz ucu mu |

**Gerekçe (karar D9, D20):** Attention yok. Kümeler her hedefi ve her drone'u ayrı ayrı gösterir; "en yakın K" blokları ve kutupsal histogramlar yerel ayrıntıyı ve sabit boyutlu bir özeti ek olarak verir. v1'de yalnızca en yakın 6 hedef görünüyordu, geri kalanlar tek bir ortalama noktaya gömülüyordu.

### 6.3 Adaylar: 32 boyut ([candidates, :614](../algorithms/reinforcementagent.py#L614); [candidate_features, :651](../algorithms/reinforcementagent.py#L651))

Bir drone'un aday eylemleri:
- `keep`: **her zaman var** ve her drone'un ilk adayı.
- `free`: drone `Free` değilse.
- `leader+g`: **tüm serbest hedefler** için birer aday; drone'un kendi hedefi hariç (`max_goal_candidates = 0`; > 0 verilirse en yakın o kadarı, D20).
- `slave+v`, `relay+v`: diğer her drone için birer aday. Takip döngüsü oluşturacaksa ya da drone zaten o bağdaysa hariç.

En fazla 2 + 100 + 2 × 19 = 140 aday olur.

Aday özellikleri (indeksler):
- 0–4: tür one-hot; 5: "değişim mi" bayrağı; 6–9: adayın hedef noktası (göreli),
- lider adayı için: 10 hedefe başka bir drone'un uzaklığı, 11 en yakın diğer bekleyen hedef, 12 hedefin çevresindeki hedef yoğunluğu, 24 kalan ziyaret/K, 25–26 hedefin ground'a uzaklığı (eşik biriminde ve R'ye oranla), **27 hedefe gidersem ekibim (ben + takipçilerim) dışındaki en yakın ağ düğümünün (ground dahil) hedefe uzaklığı**,
- slave/relay adayı için: 13–16 karşı drone'un rolü, 17 beni mi takip ediyor, 18 takipçi sayısı, 19–22 onun hedef noktası,
- keep adayı için: 23 rolde geçen süre,
- tüm adaylar için: 28 benim takipçi sayım, 29 eklem noktası mıyım, 30 ground var mı, 31 çoklu ziyaret mi.

**Gerekçe (karar D20):** f27 kopma riskinin doğrudan ölçüsüdür: bu değer eşiği aşarsa o hedefe gitmek ağı koparır.

### 6.4 Her adımda karar ([build_plan, model.py:180](../algorithms/model.py#L180))

1. Bağlamdan Snapshot kurulur. Tüm drone'ların gözlemi, kümeleri ve adayları **tek seferde** çıkarılır, ağ tüm adayları **tek toplu ileri geçişle** puanlar: (aday sayısı × 5) Q değeri ([q_flat, :966](../algorithms/reinforcementagent.py#L966)). Gözlem kısmı drone başına bir kez kodlanır (§6.7).
2. Drone'lar **en yüksek toplam Q'ya göre** sıralanır. Her drone, kendinden önce atanan drone'ların bu adımdaki seçimlerinden sonra hâlâ geçerli olan en yüksek Q'lu adayını alır.
   - Geçerliliği [VirtualRoles](../algorithms/reinforcementagent.py#L706) denetler. Bu sınıf motorun plan uygulama sırasını ve `_free_uav` yan etkilerini sanal olarak uygular; relay noktasını ground dahil düğümlerle (`feats.nodes`) hesaplar. Aynı adımda iki drone aynı hedefe gidemez, takip döngüsü oluşmaz, motorun işleme sırasıyla çelişen atama yapılmaz.
   - **Doğrulama:** Rastgele politikayla binlerce adımda, ajanın beklediği roller ile motorun uyguladığı roller arasında **0 uyuşmazlık** ölçüldü (test).
3. **Keşif (eğitimde):** Her drone her adımda ε olasılıkla keşfeder. Keşifte 0.95 olasılıkla `keep`, aksi hâlde rastgele geçerli bir aday seçilir.
4. **Plan:** Yalnızca kararı **değişen** drone'lar plana yazılır, **karar sırasıyla**. Motor aynı türdeki atamaları tuple sırasıyla işler; sanal denetim de aynı sırayı varsayar.

**Gerekçe (karar D6):** 20 adımlık zorunlu karar sayacı kaldırıldı. Ajan her an fikir değiştirebilir; fikir değiştirmenin bedelini ödülden öğrenir (§6.5).

### 6.5 Ödül bileşenleri ([team_reward, reinforcementagent.py:128](../algorithms/reinforcementagent.py#L128))

| Bileşen | Kim alır | Değer |
|---|---|---|
| visit | Takım | +1 × bu adımda yapılan yeni ziyaret (çoklu ziyarette her ziyaret ayrı sayılır) |
| success | Takım | +5, gereken tüm ziyaretler kopmadan bittiğinde |
| disconnect | Takım | −(2 + kalan ziyaret + 5), graf koptuğunda (terminal) |
| step | Takım | −0.002, her adım |
| switch | **Yalnızca değiştiren drone** | −0.02, drone kararını değiştirdiği adımda |

- **Ziyaret birimi:** "kalan" ve "yeni", gereken ziyaretler üzerinden sayılır; tek ziyaret modunda bu hedef sayısıdır ([finish_step, model.py:401-405](../algorithms/model.py#L401-L405)).
- **Gerekçe (kodda), kopma cezası:** Ceza, kalan potansiyel ödülden büyük olmalı; yoksa erken kopma, gelecekteki adım maliyetinden kaçmanın yolu olur. γ = 0.995 ile adım maliyetlerinin sonsuza kadar indirimli toplamı 0.4'tür; kopma cezası en az 7'dir.
- **Gerekçe (karar D7), değişim maliyeti:** "Sürekli fikir değiştirmek zararlı" bilgisi kural olarak değil, ödülden öğrenilir. 0.02, 10 adımlık adım maliyetine eşittir. Motorun kendi yaptığı rol değişiklikleri (ör. ziyaret sonrası Free olma) drone'un kararı olmadığı için **ceza almaz**.

### 6.6 Geçişler ve terminal ([model.py](../algorithms/model.py))

- **SMDP parçaları:** Bir drone'un geçişi şu durumlarda kapanır:
  - drone yeni bir karar (keep dışı) verdiğinde, ya da
  - adım numarası `keep_chunk = 10`'un katı olduğunda (tüm drone'lar için hizalı).

  Bileşen ödülleri geçiş boyunca γ^i ile birikir ([finish_step, :391](../algorithms/model.py#L391)); hedefte γ^k kullanılır.
- **Geçiş içeriği** ([Transition, reinforcementagent.py:872](../algorithms/reinforcementagent.py#L872)): gözlem, hedef ve drone kümeleri (`gset`, `uset`), adaylar, eylem, bileşen ödülleri, indirim, terminal bayrağı ve aynı alanların sonraki durum karşılıkları (`next_gset`, `next_uset` …). Kümeler ve adaylar değişken uzunluktadır; [collate, :921](../algorithms/reinforcementagent.py#L921) bunları maskeyle doldurur.
- **Gerekçe (çıkarım):** Her adımı ayrı geçiş yapmak veriyi 10 kat büyütür. Ardışık keep'ler aynı seçeneğin devamıdır.
- **Terminal ve kesme ayrımı:** Kopma, başarı ve bölüme özgü zaman sınırı (D22; ajan kalan süreyi gözleminde görür) gerçek terminaldir. Eğitim bütçesi kesmesi (`cut_steps`, D23) terminal **değildir**; sonraki durumdan bootstrap yapılır (`finish_step`, [algorithms/model.py](../algorithms/model.py)). Kopma cezası kalan sürenin adım cezasını da içerir (`team_reward(..., steps_left)`).

### 6.7 Ağ: ödül ayrıştırmalı Q ([DecomposedQNet, reinforcementagent.py:826](../algorithms/reinforcementagent.py#L826))

```
hedef kümesi (P × 11) ─ SetEncoder ─► 256 ─┐
drone kümesi (U × 15) ─ SetEncoder ─► 256 ─┼─ concat ─ MLP [Linear·LayerNorm·ReLU] × enc_layers ─► (H) ─ obs_proj ─► o (HH)
gözlem (242) ──────────────────────────────┘                                                                      │
aday   (32)  ─ MLP [Linear·LayerNorm·ReLU] × enc_layers ─► (HH) ─ cand_proj ─► c (HH) ────────────────── o + c ─┤
                                                                     LayerNorm · ReLU ─ MLP × (head_layers − 1) ─ Linear(HH → 5)
                                                                     ─► Q_visit, Q_success, Q_disconnect, Q_step, Q_switch
```

- **Varsayılan boyut:** H = 256 (gözlem yolu), HH = 128 (aday/puanlama yolu, `head_hidden`), küme kodlayıcıları 128 (`set_hidden`), enc_layers = 2, head_layers = 2 → **385.925 parametre**. Derinlik ve genişlik yapılandırmadan gelir (`train.py --hidden --enc-layers --head-layers`).
- **Ayrıştırılmış ilk baş katmanı:** W[o; c] = W_o·o + W_c·c. Matematiksel olarak birleştirme (concat) ile aynıdır; ama W_o·o drone başına **bir kez** hesaplanır ([encode, :850](../algorithms/reinforcementagent.py#L850)), aday başına yalnızca W_c·c eklenir ([_score, :855](../algorithms/reinforcementagent.py#L855)). **Gerekçe (kodda):** tüm hedefler aday olduğunda maliyet aday sayısıyla doğrusal ve küçük kalır. Ölçüm (MIMARI_V2 §3): 20 drone × 100 hedefte adım süresi 290 ms'den ~29 ms'ye indi.
- **Eylem seçimi:** Toplam Q = Σ bileşenler.
- **Öğrenme hedefi** ([train_batch, :977](../algorithms/reinforcementagent.py#L977)): Double DQN. Sonraki eylem `a* = argmax_a Σ_c Q_c^online(s', a)` ile seçilir. Her bileşenin hedefi `y_c = r_c + γ^k (1 − done) Q_c^target(s', a*)`. Kayıp = Σ_c Huber(Q_c(s, a), y_c).
- **Diğer bileşenler:** Polyak τ = 0.005, AdamW (3·10⁻⁴, wd 10⁻⁴), gradyan kırpma 10.
- **Gerekçe (karar D8):** Ajan her bileşeni ayrı öğrenir. Karar kaydında her seçimin bileşen Q'ları tutulur. Böylece "bu seçimi kopma riski yüzünden yapmadı" gibi açıklamalar veriyle gösterilebilir (literatür: reward decomposition, Juozapaitis ve ark. 2019).

### 6.8 Küme kodlayıcıları: Deep Sets (D20)

[SetEncoder, :804](../algorithms/reinforcementagent.py#L804):

- Her eleman (hedef ya da drone) ortak bir küçük MLP'den (φ: `set_layers = 2` × [Linear·LayerNorm·ReLU], genişlik 128) geçer.
- Sonra **maskeli ortalama** ve **maskeli maksimum** birleştirilir → 2 × 128 = 256 boyut. Boş küme sıfır vektör verir.
- Sonuç eleman sayısından ve sırasından bağımsızdır; 1 hedefli ve 100 hedefli koşullar aynı ağla işlenir.
- **Makalede dikkat:** Bu yöntem attention değildir; MLP ve havuzlamadır (Zaheer ve ark. 2017, Deep Sets). D9'daki "attention yok" kararıyla uyumludur.
- **Toplu işlem:** Karar anında aynı adımdaki tüm drone'ların kümeleri aynı boyuttadır (maske tamamen dolu). Öğrenmede kümeler [_pad, :907](../algorithms/reinforcementagent.py#L907) ile en uzun elemana göre doldurulur ve maskelenir.

### 6.9 Kayıt dosyası

- **Tam kayıt** ([save_checkpoint, :1030](../algorithms/reinforcementagent.py#L1030)): yapılandırma + online + hedef ağ + optimizer + sayaçlar.
- **İterasyon kayıtları** (`model_iter_XXXX.pt`): yalnızca ağırlıklar.
- **Yükleme:** Gözlem sürümü (10; [OBSERVATION_VERSION, :41](../algorithms/reinforcementagent.py#L41)) ve yapılandırma uyuşmazsa kayıt reddedilir. Bu yüzden sürüm 9 ile eğitilmiş koşular (ör. `runs/ana`) bu kodla devam ettirilemez.

---

## 7. Ortak bölüm koşucusu ve metrikler

[run_episode, episode.py:74](../experiments/episode.py#L74). Eğitim, benchmark ve yeniden oynatma bu tek fonksiyonu kullanır (D16).

- **Motor kurulumu:** [make_engine(cond), :52](../experiments/episode.py#L52) koşula uygun `SimulationConfig`'i ([sim_config, :42](../experiments/episode.py#L42)) bağlar; `run_episode` motorun bu koşul için kurulduğunu denetler, sonra dünyayı [load_condition](../experiments/episode.py#L59) ile yükler.
- **Bitiş kuralı** her algoritma için aynıdır: kopma (drone'lar + ground üzerinde `b > 1`) → başarı (gereken tüm ziyaretler) → zaman aşımı (bölüme özgü sınır: `experiments/timeout.py` → `episode_limit`, ⌈2,5 × referans⌉ + 200, tavan 30.000; MIMARI_V2 §5). Eğitimde ayrıca `budget_cut` (oranlara girmez).
- **Ödül ayrışımı** tüm algoritmalar için DQN'in ödül fonksiyonuyla aynı hesaplanır. Değişim bileşeni motorun `last_plan_changes` ölçümünden gelir.

**Bölüm satırındaki alanlar:**

| Grup | Alanlar |
|---|---|
| Kimlik | ortam, ziyaret modu (`visit`), ground, eşik, drone, hedef, gereken ziyaret (`visits_required`), dünya bölümü ve indeksi, dünya / yerleşim / hedef parmak izi (`world_hash`, `layout_hash`, `goal_hash`), (eğitimde) iterasyon, bölüm, ε, yerel güncelleme sayısı ve kayıp; (benchmark'ta) algoritma, model sha256, kod commit'i |
| Sonuç | bitiş, başarı, kopma, zaman aşımı, ziyaret (yapılan gerekli ziyaret sayısı), tamamlanan hedef (`goals_done`), kapsama (= ziyaret / gereken), adım |
| Ödül | r_visit, r_success, r_disconnect, r_step, r_switch, toplam, ceza toplamı |
| Davranış | karar değişikliği sayısı, toplam yol, duvar teması ve takılma, rüzgârdaki drone-adım, riskli adım, en büyük darboğaz oranı |
| Kopma yeri | kopma adımı, en zayıf halkanın iki ucu (drone 1..N, ground = 0) ve konumları, kenar uzunluğu (kopma yoksa −1 / NaN) |
| Süre | toplam süre, ms/adım |

---

## 8. İterasyonlu eğitim

[training.py](../experiments/training.py), giriş [train.py](../train.py).

### 8.1 Bir iterasyon

1. **Plan** ([_plan_iteration, :471](../experiments/training.py#L471)): koşul başına adım bütçesi, global güncelleme sayısı ve ε_t belirlenir. Plan **yalnızca `config.json`'dan** türetilir; süreye bağlı karar yoktur (D21).
2. **Toplama** ([collect_condition, :200](../experiments/training.py#L200)): 2880 koşulun her biri ayrı bir iştir; ağır işler önce çalıştırılır. Her iş:
   - Global modelin iterasyon başındaki ağırlıklarının bir kopyasıyla başlar.
   - Bütçe = max(1000, round(β × tipik_sınır_c)) adım (`condition_budget`, `timeout.condition_scale`); ilk bölüm hiç kesilmez, sonrakiler bütçe dolunca kesilir (en fazla 200 bölüm). Bölüm j'nin dünyası `build_world("train", t·1000 + j)`'dir ve **tüm koşullarda aynıdır**.
   - Kendi bölümlerinden **yerel olarak öğrenir**: yerel replay, 500 geçiş ısınma, her 32 geçişte 1 güncelleme (batch 64). Böylece 2. bölüm 1.'den faydalanır.
   - Keşif ve rezervuar örneklemesi kendi tohumuyla çalışır: `SHA-256(ana tohum, eğitim tohumu, "explore"/"reservoir", t, koşul)`.
   - Yerel kopyayı iş sonunda atar.
   - Geçişleri (ham durum) diske yazar: koşul başına en fazla 600, deterministik rezervuar örneklemeyle.
3. **Global öğrenme** ([global_phase, :348](../experiments/training.py#L348)):
   - Torch sabit iş parçacığı sayısıyla (4) ve deterministik modda çalışır ([:351-352](../experiments/training.py#L351-L352)).
   - Son 3 iterasyonun geçişleri yüklenir ([TransitionPool, :308](../experiments/training.py#L308)).
   - **Koşul-dengeli** örnekleme: önce koşul eşit olasılıkla seçilir, sonra o koşulun bir geçişi. Böylece 100 hedefli koşullar veriyi domine etmez. Örnekleyici tohumludur.
   - Özellikler (gözlem, kümeler, adaylar) işçi süreçlerde ham durumdan yeniden hesaplanır ([featurize, :271](../experiments/training.py#L271)); ground konumu ve koşulun hedef yerleşimi dünyadan yeniden üretilir. Sonuçlar gönderim sırasıyla birleştirilir.
   - Global model `global_updates` güncellemeyle eğitilir (batch 256).
   - `latest.pt` (optimizer dahil) ve `model_iter_t.pt` (yalnızca ağırlıklar) yazılır. Ağırlıkların SHA-256 özeti ([_weights_hash, :398](../experiments/training.py#L398)) `iter_t/global.json` ve `state.json`'a (`weights_sha256`) yazılır.
   - Pencereden çıkan iterasyonun geçiş dosyaları silinir ([:664](../experiments/training.py#L664)); gerekirse karar kaydından yeniden üretilebilirler.
4. **Özet:** `iter_t/ozet.md` (ortam / ziyaret / ground / eşik / drone / hedef kırılımları), `ilerleme.parquet` (her iterasyon × koşul için ortalama metrikler; öğrenme eğrileri buradan çizilir), `state.json`.

**Gerekçe (karar D12):** "Her koşul kendi içinde öğrenir, iterasyon sonunda hepsi global modeli eğitir." Ağırlık ortalaması (federated averaging) yerine birleşik ve dengeli veriyle eğitim seçildi; daha kararlıdır.

### 8.2 Keşif ve tohum

- ε_t, 1.0'dan 0.05'e 40 iterasyonda doğrusal düşer; sonra 0.05'te kalır. Bir iterasyon içinde tüm koşullar için aynıdır.
- **Eğitim tohumu** (`--seed`, `TrainerConfig.seed`): ağ başlangıcını, keşfi, rezervuarı ve global örneklemeyi belirler. Dünyalar yalnızca ana tohuma (`--master-seed`) bağlıdır; farklı tohumlu koşular **aynı dünyalarda** eğitilir (D21).

### 8.3 Bütçe (D13, D21)

- **Adım bütçesi (D23):** Bütçe süreye göre değil **adıma göre** ve koşulun kendi görev süresiyle ölçekli belirlenir: β × tipik_sınır_c (taban 1000). Global aşama `global_updates` güncelleme yapar. β ve G `config.json`'dadır ve eğitim boyunca değişmez. Mantık ve adalet: MIMARI_V2 §5.
- **Kalibrasyon** ([calibrate, :481](../experiments/training.py#L481)): Koşu oluşturulurken **bir kez** yapılır (değerler komut satırında verilmemişse). En ağır ortamda (duvarlı-rüzgârlı, çoklu ziyaret, ground var, ortanca eşik = 200) her (drone, hedef) çifti için 1500 adım koşulur ([CALIB_STEPS, :478](../experiments/training.py#L478)); adım başına süre (yerel öğrenme dahil) ve 40 global güncellemenin süresi ölçülür. Ardından 3 saatlik hedefin %80'i toplamaya (işçi sayısıyla çarpılarak), %20'si global öğrenmeye bölünür. Adım bütçesi 100'e yuvarlanır ve en az 1000'dir; global güncelleme 300–40.000 arasına kırpılır.
- **Kalibrasyon** bilgisayar boşken yapılmalıdır; başka bir eğitim çalışırken ölçülen süreler şişer ve kalibrasyon durur.
- **İterasyon süresi kararlıdır (~3 saat):** bütçe kesin adım sayısıdır; yalnızca kesilmeyen ilk bölüm bütçeyi aşabilir.
- **Adalet:** Bir iterasyon içinde **tüm koşullar aynı adım bütçesini** alır.

### 8.4 Ölçülen performans (M4, 10 çekirdek)

| Ölçüm | Değer |
|---|---|
| Eğitim adımı (yerel öğrenme dahil), 2 drone / 1 hedef | ~2 ms |
| Eğitim adımı (yerel öğrenme dahil), 20 drone / 100 hedef | ~29 ms (ayrıştırılmış ilk katmandan önce 290 ms) |
| Global güncelleme (batch 256, özellikler işçilerde) | ~0,26 s |
| Bellek, global öğrenme | 2880 koşul × 3 iterasyon × ≤ 600 geçiş ≈ 5,2 milyon ham durum, tahmini ~4–5 GB |

Kaynak: MIMARI_V2 §3 (8 Aralık kalibrasyonu).

### 8.5 Klasör yapısı

```
runs/<isim>/
  config.json            deney tanımı (ızgara, ajan, tohum, adım bütçesi, kalibrasyon) — devam ederken bu esas alınır
  state.json             tamamlanan iterasyonlar, iterasyon geçmişi (weights_sha256 dahil), her çalıştırmanın kod sürümü ve ortamı
  train.log              zaman damgalı log
  ilerleme.parquet       iterasyon × koşul ortalamaları
  global/latest.pt, global/model_iter_XXXX.pt
  iter_XXXX/plan.json, global.json, ozet.md, collect_times.jsonl
  iter_XXXX/<ortam>/ziyaret_<tek|coklu>/ground_<yok|var>/esik_<T>/drone_<N>/hedef_<M>/
      episodes.parquet   bölüm başına 1 satır (en son yazılır = tamamlandı işareti)
      decisions.parquet  karar değişiklikleri
      transitions.npz    global öğrenme için ham durumlar (yalnızca son 3 iterasyon)
      trajectories.npz   örnek bölümlerin adım adım konum ve rolleri (~%1)
```

### 8.6 Kesinti, devam ve makineyi koruma

| Konu | Davranış |
|---|---|
| Çalıştırma başına iterasyon | Varsayılan **en fazla 10** iterasyon, sonra durur. Aynı komut kalınan yerden devam eder; toplam hedef 100 |
| Ctrl+C / SIGTERM | Bekleyen işler iptal edilir, işçiler hemen sonlandırılır ([_Pool, :529](../experiments/training.py#L529)). Ölçüldü: 0,3 sn |
| Atomik yazım | Yarım dosya hiçbir zaman "tamamlanmış" görünmez. Devam edince yalnızca eksik koşullar ve eksik aşamalar yapılır |
| Tekrarlanabilirlik | Koşul işleri bağımsızdır ve kendi tohumuyla çalışır; işçi sayısı sonucu değiştirmez. Doğrulama (8 Aralık): aynı küçük eğitim 4 ve 2 işçiyle koşuldu, iki iterasyonun `weights_sha256` değerleri birebir aynı çıktı (MIMARI_V2 §4) |
| Uyku engeli | `caffeinate -ims`, yalnızca eğitim süreci yaşarken ([_start_caffeinate, :556](../experiments/training.py#L556)). Başladığı loga yazılır. Ekran kapanabilir. **Kapak kapatılırsa macOS yine uyur**; eğitim duraklar, veri bozulmaz, uyanınca devam eder |
| Makineyi korumak | İşçiler düşük öncelikle (nice 10) ve tek iş parçacığıyla çalışır. Varsayılan işçi sayısı çekirdek − 2'dir (`train.py`). Geçişler diskte tutulur |

---

## 9. Kayıt sistemi ve yeniden oynatma

[recording.py](../experiments/recording.py) (D14). Alan kontrolü şöyle sağlanır:

| Dosya | İçerik | Boyut kontrolü |
|---|---|---|
| `episodes.parquet` | Bölüm başına 1 satır (§7) | Küçük |
| `decisions.parquet` | **Yalnızca karar değişiklikleri**: adım, drone, karar sırası, tür, referans, keşif mi, bileşen Q'ları (5), toplam Q, en iyi alternatifin Q'su, konum, darboğaz oranı | float32, zstd; keep yazılmaz |
| `transitions.npz` | Ham durum çiftleri (kalan ziyaret ve bekleme dahil) + eylem + bileşen ödülleri | Koşul başına ≤ 600; yalnızca son 3 iterasyon tutulur |
| `trajectories.npz` | Örnek bölümlerde her adımın konumu (float16) ve rolü | Bölümlerin ~%1'i |

**Kanıtlanabilirlik:** Simülasyon deterministiktir (çoklu ziyarette de, adım saati sayesinde). Bu yüzden **dünya + karar değişiklikleri kaydı** ile herhangi bir bölüm, ağ ağırlıkları olmadan, adım adım birebir yeniden oynatılabilir ([tools/replay.py](../tools/replay.py); `--condition` yeni klasör biçimini alır, §2). Bu, bölüm sırasında yerel model her birkaç adımda bir güncellense de geçerlidir. Araç, kayıttaki özetle yeniden oynatmayı alan alan karşılaştırır. Eğitimden alınan bölümlerde sonuç: **"BİREBİR AYNI"**.

---

## 10. Benchmark ve tablolar

### 10.1 Benchmark ([benchmark.py](../benchmark.py))

- **Koşullar:** Eğitimle aynı ızgara (2880 koşul).
- **Dünyalar:** `bench` bölümünden k = 0..N−1. Eğitimde hiç kullanılmamış ama tüm koşul ve algoritmalar için aynı.
- **Algoritmalar:** Varsayılan `dqn` + `greedy_distance` + `connectivity_current`. Liste bir parametredir (D17). `--run` birden çok eğitim koşusu alır; her koşu ayrı bir algoritma olur: `dqn_s<tohum>` (tohum koşunun `config.json`'ından; ε = 0). Aynı tohumlu iki koşu, farklı ajan yapılandırması ya da farklı adım sınırı reddedilir.
- **Kanıt:** Her satırda dünya, yerleşim ve hedef parmak izi, DQN için model dosyasının SHA-256'sı ve kod commit'i bulunur.
- **Protokol kilidi:** Çıktı klasörü (`benchmark.json`) ilk çalıştırmada ana tohum, adım sınırı ve modeller sözlüğüyle (`models`: her `dqn_s<tohum>` için yol, SHA-256, iterasyon, koşu, tohum) kilitlenir. Aynı adla başka bir modelle yazmak reddedilir; yeni tohumlar sonradan eklenebilir.
- **Kesinti:** Parça parça (varsayılan 25 bölüm) atomik yazılır; aynı komut devam eder.
- **Süre:** Tam ızgara (2880 koşul × (3 DQN tohumu + 2 taban) × N) uzun sürer; 20 drone / 100 hedef / çoklu ziyaret hücreleri en ağırlarıdır. v2.1 ızgarasında tam ölçüm yapılmadı.

### 10.2 Çıktılar

```
<out>/benchmark.json                                   protokol kilidi, modeller, kod, ortam, ızgara
<out>/<koşul klasörü>/<algoritma>/ep_*.parquet, decisions_*.parquet (DQN)
<out>/<koşul klasörü>/tablo.md                         KOŞULUN KENDİ TABLOSU
    koşul klasörü = <ortam>/ziyaret_<tek|coklu>/ground_<yok|var>/esik_<T>/drone_<N>/hedef_<M>
<out>/tablolar/genel.md, genel.tex                     protokol, doğrulama, tohumlar arası, kırılımlar, test özeti
<out>/tablolar/matrisler.md                            her ortam × ziyaret × ground × eşik için drone × hedef matrisleri
<out>/tablolar/ozet.csv, testler.csv
```

### 10.3 Tablolar ve istatistik ([tablolar.py](../tablolar.py), [stats.py](../experiments/stats.py))

- **Yükleme** ([load, :68](../tablolar.py#L68)): yeni klasör derinliğini (`<ortam>/ziyaret_*/ground_*/esik_*/drone_*/hedef_*/<algoritma>/`) okur.
- **Doğrulama** ([verify, :137](../tablolar.py#L137)): aynı bölümde tüm hücrelerin aynı dünyayı, aynı eşikte aynı drone yerleşimini, aynı (ground, drone, eşik) için aynı hedef yerleşimini (`goal_hash`) kullandığı ve tüm hücrelerin aynı bölüm kümesini koştuğu kontrol edilir. Sonuç `genel.md`'nin protokol bölümüne yazılır.
- **Tohum ortalaması** ([seed_mean, :115](../tablolar.py#L115)): 2+ DQN tohumu varsa her koşul için `dqn_ort` satırı üretilir: tohumların ortalaması ve başarı, kopma, zaman aşımı, kapsama, verim, ödül için tohumlar arası standart sapma (önce her tohumun hücre oranı, sonra tohumlar üzerinden).
- **Koşul tablosu:** Her algoritma için N, başarı % [Wilson %95 GA], kopma %, zaman aşımı %, kapsama %, tamamlama süresi, hedef/100 adım, yol/hedef, ödül ve **bileşenleri** (+ziyaret, +başarı, −kopma, −adım, −değişim), değişim/100 adım, duvar teması, rüzgâr maruziyeti, riskli adım. Altında eşleştirilmiş karşılaştırmalar yer alır.
- **Eşleştirilmiş testler** ([paired, :161](../tablolar.py#L161)), aynı dünyalar üzerinde, her DQN tohumu ile her taban algoritma arasında (birden çok tohum varsa tohumlar birbiriyle test edilmez):
  - başarı: McNemar kesin testi,
  - kapsama ve ödül: Wilcoxon işaretli sıra testi + rank-biserial etki büyüklüğü,
  - her metrik için tüm testler tek aile kabul edilip Holm–Bonferroni düzeltmesi.
- **Tohumlar arası tablo** (`genel.md`, "Tohumlar arası"): her tohumun tüm koşullardaki eşit ağırlıklı ortalaması ve son satırda "ortalama ± tohumlar arası standart sapma".
- **Kırılımlar:** Ortam / ziyaret modu / ground / eşik / drone / hedef gruplarında, gruptaki koşulların eşit ağırlıklı ortalaması. Test özeti: her DQN tohumunun her tabana göre "daha iyi / daha kötü / fark yok" sayıları.
- **Matrisler:** her ortam × ziyaret × ground × eşik bloğu için drone × hedef matrisleri (başarı, kapsama, kopma).

---

## 11. Karşılaştırma algoritmaları

- **Greedy** ([greedy.py](../algorithms/greedy.py)): Her Free drone en yakın Free hedefe gider. Bağlantı mantığı yoktur. "Bağlantıyı hiç düşünmeyen" alt sınırdır. Ground'lu koşullarda ground'dan kopmayı da önlemez (test).
- **Bağlantı-korumalı** ([current.py](../algorithms/current.py)): Kural tabanlıdır; her adım sıfırdan plan kurar. Bileşenleri 0.9 × eşikte hesaplar ve riskli bağlantıları Slave atamasıyla çözer.
  - **Kalkan** ([allow_movement](../algorithms/current.py#L98)): Bir drone'un nominal sonraki konumu ağı 0.99 × eşikte koparıyorsa hareket veto edilir.
  - **Makalede dikkat:** Kalkan merkezi bir kontroldür; DQN'de böyle bir kontrol yoktur. Kalkan duvar kaymasını tahmin etmez; bu yüzden duvarlı ortamlarda kopma ve takılma görülebilir. Karar gereği kalkan düzeltilmedi. Eşik 50'de birçok bölümde kilitlenir ve zaman aşımına düşer (MIMARI_V2 §3).

---

## 12. GUI

[main_window.py](../simulation_app/ui/main_window.py) (D16):

- **Koşul ve dünya paneli:** ortam, ziyaret modu (tek/çoklu), ground (yok/var), eşik (50 / 100 / 200 / 500), drone, hedef, dünya bölümü (eğitim/test) ve numarası seçilir ([selected_condition, :462](../simulation_app/ui/main_window.py#L462); kutular [:381-382](../simulation_app/ui/main_window.py#L381-L382)).
- **"Dünyayı Yükle"** ([load_world, :473](../simulation_app/ui/main_window.py#L473)): eğitim ve benchmark ile **aynı üreticiyi** kullanır (ground dahil). Ayrıca koşulun motor ayarını (`condition_config = sim_config(cond)`: adım saati, çoklu ziyaret K ve bekleme) etkinleştirir; motor böylece deneyle aynı kurallarla çalışır ([build_simulation_config, :588](../simulation_app/ui/main_window.py#L588)). "Sıfırla" bu ayarı kaldırır ve GUI'nin kendi ayarlarına döner ([reset_simulation, :760](../simulation_app/ui/main_window.py#L760)).
- **"Modeli İzle":** Seçilen koşunun son global modelini (`runs/<koşu>/global/latest.pt`) seçili dünyada ε = 0 ile canlı oynatır.
- **"Yapay Zeka Eğit"** ([toggle_training, :547](../simulation_app/ui/main_window.py#L547)): `train.py --name <koşu> --seed <tohum>`'u alt süreç olarak başlatır; yani **aynı kod** çalışır. Koşu adı varsayılanı `ana_s0`'dır; tohum adın sonundaki `_s<N>`'den alınır (yoksa 0). Durdurma düğmesi Ctrl+C ile aynı güvenli yolu kullanır. Eğitimin son log satırı panelde görünür.
- **Algoritma listesi:** Greedy, Bağlantı-korumalı ve (eğitilmemiş) Drone DQN. Eğitilmiş model "Modeli İzle" ile kullanılır.

---

## 13. Testler

`python -m unittest discover -s tests` → **37 test, hepsi geçiyor** (8 Aralık 2026, ~60 sn). Yeni: `TimeoutTests` (referans, sınırın yalnızca göreve bağlı olması, tüm algoritmalara aynı sınır, kopmanın beklemekten ucuz olmaması, bütçe kesmesinin tam ve bootstrap'li olması).

| Test dosyası | Doğrulanan |
|---|---|
| [test_worlds.py](../tests/test_worlds.py) | Dünya determinizmi; eğitim ve test tohumlarının ayrılığı; **her ön ekin her eşikte bağlı olması**; konum geçerliliği (sınır, duvar mesafesi); merkezin tüm eşiklerde ortak olması; motora ön ek yüklemesi; **2880 benzersiz klasör** ve `from_key` / `from_folder` gidiş-dönüşü; **ground hedeflerinin menzil içinde olması ve ön ek / determinizm**; **ground'un merkeze yüklenmesi** ve başlangıçta ağın bağlı olması; **çoklu ziyaret: adım saati**, hedef başına 3 ziyaret, ziyaretler arası ≥ 100 adım, kapsama 1, determinizm; **ground'dan kopmanın algılanması** (kopma kaydında ground = 0); görev değişince kayma hafızasının silinmesi (drone hapsedilmez) |
| [test_agent.py](../tests/test_agent.py) | **Sanal roller = motorun rolleri** (rastgele politika, binlerce kontrol, 0 uyuşmazlık); gözlem/küme/aday boyutları ve ham durumdan aynen yeniden üretim; **lider adayları = tüm serbest hedefler**; **ground ve çoklu ziyaret özellikleri** (düğüm sayısı = drone + 1, K = 3); **karar kaydından birebir yeniden oynatma**; ödül ayrışımının tutarlılığı; yerel eğitim ve kayıt dosyası gidiş-dönüşü |
| [test_simulation.py](../tests/test_simulation.py) | Kayıt sistemi, kaydet/yükle, hız, algoritma değişimi, revisit modunda hedefin yeniden açılması, kenar durumları |

---

## 14. Tüm sabitler

| Sabit | Değer | Yer |
|---|---|---|
| Tuval | 960 × 760 px | [worlds.py:46-47](../simulation_core/worlds.py#L46-L47) |
| Hız | 5 px/adım | [episode.py:38](../experiments/episode.py#L38) |
| Zaman sınırı (D22) | bölüme özgü: ⌈2,5 × referans⌉ + 200, tavan 30.000 — [experiments/timeout.py](../experiments/timeout.py) | [training.py:68](../experiments/training.py#L68) (`DEFAULT_MAX_STEPS`), [reinforcementagent.py:69](../algorithms/reinforcementagent.py#L69) (`MAX_EPISODE_STEPS`) |
| Çoklu ziyaret: ziyaret sayısı / bekleme | 3 / 100 adım | [conditions.py:51-52](../experiments/conditions.py#L51-L52) |
| Ground menzili | 0,8 × drone × eşik | [conditions.py:55](../experiments/conditions.py#L55), [worlds.py:58](../simulation_core/worlds.py#L58) |
| Gözlem genişliği / aday genişliği / küme genişliği | 256 / 128 / 128 | [AgentConfig](../algorithms/reinforcementagent.py#L76) |
| Kodlayıcı katmanı / baş katmanı / küme katmanı | 2 / 2 / 2 | AgentConfig |
| lr / weight decay / γ / τ / gradyan kırpma | 3·10⁻⁴ / 10⁻⁴ / 0.995 / 0.005 / 10 | AgentConfig |
| Ödül: ziyaret / başarı / adım / kopma tabanı / değişim | +1 / +5 / −0.002 / −2 / −0.02 | AgentConfig |
| keep_chunk / keşifte keep olasılığı | 10 / 0.95 | AgentConfig |
| K drone / K hedef / lider adayı | 6 / 8 / tüm serbest hedefler (`max_goal_candidates = 0`) | AgentConfig |
| Gözlem / aday / hedef kümesi / drone kümesi boyutu | 242 / 32 / 11 / 15 | [reinforcementagent.py:71-72, :108-113](../algorithms/reinforcementagent.py#L71-L72) |
| Parametre sayısı | 385.925 | – |
| Gözlem sürümü | 10 | [reinforcementagent.py:41](../algorithms/reinforcementagent.py#L41) |
| Yerel: replay / ısınma / güncelleme sıklığı / batch | 30.000 / 500 / 32 geçişte 1 / 64 | `TrainerConfig` ([training.py:72](../experiments/training.py#L72)); `DroneDQNAlgorithm` varsayılanı da 32 ([model.py:67](../algorithms/model.py#L67)) |
| Global: batch / pencere / koşul başına geçiş tavanı / iş parçacığı | 256 / 3 iterasyon / 600 / 4 | `TrainerConfig` |
| ε programı | 1.0 → 0.05, 40 iterasyon | `TrainerConfig` |
| Bütçe (kalibrasyon) | hedef 3 sa/iterasyon, %20 global; 1500 kalibrasyon adımı; adım bütçesi ≥ 1000; koşul başına ≤ 200 bölüm; global güncelleme 300–40.000 | [calibrate](../experiments/training.py#L481), `TrainerConfig` |
| Bütçe (D23) | β × tipik_sınır_c (taban 1000) adım/koşul; G global güncelleme/iterasyon (kalibrasyon) | `config.json` |
| Eğitim tohumu / ana (dünya) tohumu | 0 (`ana_s0`, `ana_s1`, `ana_s2` için 0, 1, 2) / 2026 | train.py |
| Çalıştırma başına iterasyon / toplam | 10 / 100 | `train.py` |
| Slave takip / relay güncelleme / alarm | 0.8 × eşik / 10 px / b > 0.9 | engine.py, model.py |
| Duvar / bölge | 2–4, 80–250 px, 25 px boşluk / 2–4, 60–140 px, × 0.5 | [worlds.py:61-70](../simulation_core/worlds.py#L61-L70) |
| Ground hedef çekilişi | hedef başına 64 | [worlds.py:57](../simulation_core/worlds.py#L57) |
| Benchmark N | 200 (varsayılan) | benchmark.py |

---

## 15. Sürüm tarihçesi

| Sürüm | Tarih | Özet |
|---|---|---|
| v1 (`700cdca`…`9c7924f`) | 18 Kasım – 7 Aralık 2026 | Ortam başına ayrı DQN modelleri, olay tabanlı karar (20 adım sayacı), takım ödülü, müfredatlı eğitim. Duvar fiziği üç kez değişti: dur → iz düşümü kadar kayma → tam hızla kayma. Modeller ve sonuçlar silindi; kodu git geçmişinde |
| v2 | 8 Aralık 2026 | Tek global model, 720 koşul, ortak dünya (eğitim ve test ayrı), her adımda karar + değişim maliyeti, ödül ayrıştırmalı Q, iterasyonlu eğitim, Parquet kayıt + birebir yeniden oynatma, koşul klasörleri ve tablolar, GUI aynı kodla |
| **v2.1** (bu belge) | 8 Aralık 2026 | D18–D22: çoklu ziyaret (3 ziyaret, 100 adım bekleme, adım saati) ve ground (sürü merkezinde ağ düğümü, hedefler menzil içinde) faktörleri → **2880 koşul**; tüm serbest hedefler lider adayı, Deep Sets ile tüm hedef ve drone'lar, ayrıştırılmış ilk baş katmanı, 32 boyutlu aday (f27 kopma riski); gözlem sürümü 10, 242 boyut, 385.925 parametre; adım bütçesiyle tekrarlanabilir eğitim (kalibrasyon bir kez, deterministik torch, `weights_sha256`), eğitim tohumu ve çoklu tohum benchmark'ı (`dqn_s<tohum>`, tohumlar arası tablo); bölüme özgü adil zaman sınırı (κ = 2,5) ve göreve göre ölçekli eğitim bütçesi (D22, D23). v2 ile eğitilmiş koşular devam ettirilemez |

v1'in benchmark'ında DQN, kural tabanlı Bağlantı-korumalı algoritmayı hiçbir koşulda anlamlı biçimde geçemedi. Sonuçlar üç farklı duvar fiziğiyle üretilmişti. v2'nin gerekçesi budur.

---

## 16. Bilinen sınırlılıklar ve makalede dikkat

- **Tohumlar.** Makale için 3 eğitim tohumu (`ana_s0`, `ana_s1`, `ana_s2`) öngörülür; sonuçlar "ortalama ± tohumlar arası standart sapma" olarak verilmelidir. Tohumlar aynı eğitim dünyalarını kullanır; dolayısıyla tohumlar arası fark, dünya örneklemesindeki değil, ağ başlangıcı, keşif ve örneklemedeki rastlantıyı ölçer.
- **Kalibrasyon ve donanım** (MIMARI_V2 §4). Adım bütçesi ilk çalıştırmada makinenin hızına (ve işçi sayısına) göre bir kez ölçülür. Başka bir makinede aynı deneyi tekrarlamak için `config.json` kopyalanmalı ya da `--budget-scale <β> --global-updates <G>` verilmelidir; bu durumda kalibrasyon yapılmaz. Aynı yazılım ve donanımda eğitim bitler düzeyinde tekrarlanır; farklı işlemci veya kütüphane sürümlerinde kayan nokta farkları yüzünden ağırlıklar bitler düzeyinde ayrışabilir (istatistiksel olarak aynı kalmalıdır). Bu yüzden her koşu kod commit'ini, Python / torch / numpy sürümlerini ve makineyi `state.json`'a yazar.
- **İterasyon süresi değişkendir.** Bütçe adım cinsinden sabit olduğu için duvar saati süresi politikayla birlikte uzayabilir (§8.3); raporlarken `state.json` içindeki gerçek süreler verilmelidir.
- **El yazımı kurallar** (relay orta noktası, Slave 0.8 × eşik, plan uygulama sırası) ajanın kontrolünde değildir.
- **Rüzgâr**, yalnızca hızı düşüren bölgelerdir; **duvarlar** haberleşmeyi engellemez.
- **Ground'lu koşullarda hedef konumları** (drone, eşik) çiftine bağlıdır (§5.3); ground'lu ve ground'suz hücreler aynı bölümde farklı hedefler kullanabilir. Doğrudan karşılaştırmada bu belirtilmelidir.
- **Çoklu ziyaret**, adım saatiyle ölçülen deney modudur; GUI'deki saat tabanlı devriye modu ayrıdır.
- **Kalkan:** Bağlantı-korumalı algoritmanın kalkanı merkezi bir kontroldür; karşılaştırmada belirtilmelidir. Eşik 50'de sık kilitlenir.
- **Kredi ataması:** Değişim maliyeti dışında ödül takım ödülüdür (bireysel kredi ataması ayrı bir çalışma başlığıdır).
- **Eşik 500:** 960 × 760'lık haritada ağ nadiren kopar. Bu koşul görece kolaydır; ayrıca drone yerleşim şekli eşik 500'de harita sınırı yüzünden en çok değişen koşuldur (%61).
