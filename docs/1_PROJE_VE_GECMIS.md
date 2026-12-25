# 1 — Proje: ne yapıldı, nasıl çalışır, geçmiş

> **Bu belge ne?** Projenin tamamının tek başvuru kaynağı: problem, kod, tasarım kararları (D1–D35), eğitim koşuları ve sonuçları. 21 Aralık 2026'da eski belgeler birleştirilerek oluşturuldu.
>
> **Eş belge:** [2_DUZELTMELER_VE_YAPILACAKLAR.md](2_DUZELTMELER_VE_YAPILACAKLAR.md) — neler düzeltildi, neden, ve bundan sonra ne yapılacak. **Yeni bir işe başlayan önce onu okumalı.**
>
> **Ayrı duran tek belge:** [YAYIN_YOL_HARITASI.md](YAYIN_YOL_HARITASI.md) — konferans başlıkları, ICHORA 2027 kuralları, yazım iş akışı.
>
> **Birleştirilen belgeler** (asılları `docs/arsiv_belgeler_2026-12-21.zip` içinde): `README.md`, `CHANGELOG.md`, `docs/KOD_DOKUMANTASYONU.md`, `docs/MIMARI_V2.md` (§1–5), `docs/EGITIM_SOYAGACI.md`, `runs/v4_40saat/sonuc.md` (kopya), `sonuclar/fizibilite_mufredat.md`, `sonuclar/seed0_iter24.md` (yalnızca özet; 1369 satırlık tabloların aslı arşivde).

## İçindekiler

- **Bölüm 0** — Güncel durum (21 Aralık 2026) ve okuma uyarıları
- **Bölüm A** — Kod dokümantasyonu (8 Aralık 2026 hâli; her parça ne yapar)
- **Bölüm B** — Tasarım kararları D1–D50, ölçümle belirlenen parametreler, tekrarlanabilirlik, zaman sınırı
- **Bölüm C** — Eğitim soy ağacı (koşular A, B, C)
- **Bölüm D** — Sonuçlar
- **Bölüm E** — Forklanan projenin README ve CHANGELOG'u

---

# Bölüm 0 — Güncel durum ve okuma uyarıları

## 0.1 Proje tek paragrafta (güncel)

960 × 760 piksellik 2B haritada N drone, M hedefi ziyaret eder. Drone'lar (ve varsa yer istasyonu, *ground*) arasındaki haberleşme grafı bir an bile koparsa bölüm biter. Her drone dört rolden birindedir: Free, Leader (hedefe gider), Slave (lideri 0,8 × eşikten takip eder), Relay (lider ile ağ arasında ara noktada durur). Hareket bu sabit kurallarla olur; **tek bir DQN** yalnızca her drone'un rolünü seçer. Deney ızgarası 1280 koşuldur: 4 ortam (duvar var/yok × yavaş bölge var/yok) × tek/çoklu ziyaret × ground var/yok × eşik 50/100/200/500 × drone 2/3/5/10 × hedef 1/3/5/10/20. Eğitim ve test haritaları ayrı tohum uzaylarından gelir.

## 0.2 Kodun kökeni

Proje, Ercan Erkalkan'ın "Heterogeneous Network Simulation" deposundan forklandı (Sensors 2024, doi 10.3390/s24237859). Forktan gelen ve **bizim çalışmamız olmayan** parçalar: simülasyon motorunun iskeleti, GUI, gerçek drone sürücüleri, `algorithms/current.py` (bağlantı-korumalı kural tabanlı algoritma) ve `algorithms/greedy.py`. **Kullanıcı kararı (9 ve 21 Aralık 2026): bu algoritmalar değiştirilmez, makale tablolarına girmez, bağlantıyı korumak için kullanılmaz.** Bizim çalışmamız RL tarafıdır: `algorithms/reinforcementagent.py`, `algorithms/model.py`, `experiments/`, `simulation_core/worlds.py`, duvar ve yavaş bölge katmanları, eğitim/benchmark betikleri.

## 0.3 Sonuçların özeti (hepsi görülmemiş `bench` haritalarında, ε = 0)

| Model | Nasıl eğitildi | Başarı |
|---|---|---|
| `ana_s0` | İterasyonlu eğitim, 25 iterasyon, ödül v2 | %43,1 (2 tur × 1280) |
| `v4_40saat` | Müfredat (A) + bütçeli eğitim (B), ödül v3 | %37,9 (19 tur × 1280) |
| `mufredat_v3` | Yalnızca aşama A | %29,3 |
| `v5_kademeli` | `ana_s0`'dan, koşul koşul 240 bölüm | 21 Aralık'ta 311/1280'de durduruldu (v6 pilotuna yer açmak için); test yapılmadı |

Kırılım (v4): eşik 500'de %85–91; ground var + eşik 50–200'de %12–23; ground yok + eşik 50'de %5,6. Model yalnızca bağlantı kısıtının fiilen devreye girmediği koşullarda başarılı. v5'in ilk 290 koşulunda (hepsi tek ziyaret) 222 koşul %80'e ulaştı; ground + eşik ≤ 200 + 3–5 drone koşullarının neredeyse tamamı %0'da kaldı.

3 tohumlu (`ana_s0/1/2`) final benchmark **hiç koşulmadı** (`results/` boş).

## 0.4 Bu belgeyi okurken: eskimiş ifadeler

Aşağıdaki bölümler yazıldıkları günün durumunu anlatır. Çelişki olursa bu tablo ve Bölüm B'deki en yüksek numaralı karar geçerlidir.

| Aşağıda yazan | Güncel durum |
|---|---|
| 2880 koşul, 20 drone, 100 hedef (Bölüm A, D2) | 1280 koşul: drone 2/3/5/10, hedef 1/3/5/10/20 (D26) |
| 100 iterasyon, çalıştırma başına 10 (D13) | 25 iterasyon × 3 tohum (D26) |
| Adım bütçesi, kalibrasyon, β (D21, D23, A §8.3) | D26'dan beri kullanılmıyor: koşul başına sabit 6 bölüm. Kod duruyor (`training.py`), ölü |
| Gözlem 242 boyut, sürüm 10 | Sürüm 12; `chain_features` açıkken 245 (D34) |
| Ödül: +1/V, −0,5/L … (A §6.5) | Bu ödül v2'dir. v4 ve v5 ödül v3 ile koşar (D31): `model.py: _reward_v3` |
| ε 1,0 → 0,05 (A §8.2) | `ana_s*`: 0,30 → 0,05 (D26). v3–v5: sabit 0,05 |
| Keşifte koru olasılığı 0,95 | 0,99 |
| "Dünyalar tohumdan bağımsız" (D21) | Eğitim dünyaları `master_seed + seed` (D29); bench ortak |
| "Rüzgâr" | Gerçek rüzgâr değil: hızı × 0,5 yapan sabit daireler. **Adı "yavaş bölge" olacak** (kullanıcı kararı 21 Aralık). Kodda ve koşul adlarında hâlâ `ruzgar` yazıyor |
| Karşılaştırma: DQN + Greedy + Bağlantı-korumalı (D17) | Bağlantı-korumalı tabloda yok (kullanıcı kararı) |
| "≥ 3 tohum" (D21) | v3–v5 tek tohum. Yeni plan: küçültülmüş ızgarada 3 tohum (belge 2) |
| Testler: 32 / 38 | 67 test, hepsi geçiyor (21 Aralık; `tests/test_v6.py` eklendi) |
| Satır numaralı bağlantılar (Bölüm A) | 8 Aralık'a göre; kod değişti, satırlar kaymış olabilir |
| BEKLE rolü (17 Aralık deneyi) | Ana kodda yok; yerine sürü hızı kuralı girdi (D30) |

## 0.5 Koşular ve nerede durdukları

| Klasör | İçerik |
|---|---|
| `runs/ana_s0`, `ana_s1`, `ana_s2` | 3 tohum × 25 iterasyon (D26–D29). `ilerleme_tablosu.md`, `iter_XXXX/ozet.md` üretilmiş raporlardır |
| `runs/mufredat_v3` | Aşama A (D32). `mufredat.md` üretilmiş rapor |
| `runs/v4_40saat` | Aşama B (D34). `sonuc.md`, `test.csv` |
| `runs/v5_kademeli` | Aşama C (D35), 311/1280'de durduruldu. `kademe.csv`, `egitim.log`, `durum.json` |
| `runs/pilot_v6`, `runs/pilot_eski` | D40 pilotları (v6 ve aynı koşullarda eski yapı). `val.csv`, `bolumler.csv`, `egitim.log` |

`runs/` altındaki `.md` dosyaları koşuların kendi ürettiği raporlardır; birleştirmeye dahil edilmedi, yerlerinde duruyor. `user_algorithms/README.md` forklanan eklenti sistemine aittir, dokunulmadı.

## 0.6 Çalışma kuralları (makine)

- Eğitim koşarken `.py` dosyalarını değiştirme: canlı süreç etkilenmez ama kesinti sonrası devam eden koşu yeni kodla sürer ve koşu tutarsızlaşır.
- Mac 1 dakika boşta kalınca uyur; kapak açık kalmalı (`caffeinate` yalnızca eğitim süreci yaşarken çalışır).
- Ortam: `Simulation/.venv` (Python 3.13). Testler: `.venv/bin/python -m unittest discover -s tests -t .`
- Git: son commit 15 Aralık 2026. D34–D40 dosyaları henüz commit edilmedi. v6 öncesi kodun yedeği: `/Users/alperen/simulation/yedek/kod_v5_2026-12-21.tgz`.

---

# Bölüm A — Kod dokümantasyonu

> Asıl: `docs/KOD_DOKUMANTASYONU.md`, 8 Aralık 2026 (mimari v2.1). Aynen korundu; güncel farklar için §0.4. Metindeki "MIMARI_V2" = bu belgenin Bölüm B'si; "MIMARI_V2 §6" = belge 2, Ek A.


> **Amaç.** Kodun her parçasının ne yaptığını, nerede durduğunu (dosya:satır) ve neden öyle yazıldığını anlatır. Makale yazacak kişi, kodu değiştirecek kişi ve yeni deney kuracak kişi için tek başvuru kaynağıdır.
>
> **Bağlayıcı tasarım kararları** (D1–D22): [MIMARI_V2.md](1_PROJE_VE_GECMIS.md). Bu belge o kararların koddaki karşılığını anlatır.
>
> **Gerekçe etiketleri.** **Gerekçe (karar)** = kullanıcıyla kararlaştırılan ve MIMARI_V2'de numaralı olan gerekçe. **Gerekçe (kodda)** = kaynak koddaki yorumda yazan gerekçe. **Gerekçe (çıkarım)** = kodda yazmayan, davranıştan çıkarılan gerekçe; makalede kullanmadan önce teyit edilmeli.
>
> Satır numaraları 8 Aralık 2026 akşamki çalışma ağacına göredir (v2.1: çoklu ziyaret, ground, Deep Sets, adım bütçesi); kod değişirse kayabilir.

---

### İçindekiler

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

### 0. Tek paragrafta proje

960 × 760 piksellik 2B bir alanda N drone, M sabit hedefi ziyaret etmeye çalışır: **tek ziyaret** modunda her hedef bir kez, **çoklu ziyaret** modunda her hedef 3 kez (ziyaretler arasında en az 100 adım bekleme). Bu sırada haberleşme grafı hiç kopmamalıdır. İki düğüm arasındaki mesafe ≤ eşik ise aralarında kenar vardır; düğümler drone'lar ve (varsa) sürü merkezindeki **yer istasyonudur (ground)**. Her drone dört rolden birindedir: **Free** (bekliyor), **Leader** (hedefe gidiyor), **Slave** (lideri takip ediyor), **Relay** (lider ile ağ arasında ara noktada duruyor). Hareket kuralları sabittir. Rolleri **tek bir global DQN** seçer ve bu ağ 4 ortam × 2 ziyaret modu × 2 ground durumu × 4 eşik × 5 drone sayısı × 9 hedef sayısı = **2880 koşulun** hepsinde kullanılır. Her drone **her adımda** karar verir; "kararımı koru" (keep) seçeneği her zaman vardır ve **tüm serbest hedefler** lider adayıdır. Ağ tüm hedefleri ve tüm drone'ları Deep Sets kodlayıcılarıyla ayrı ayrı görür. Ödül beş bileşene ayrılmıştır: ziyaret, başarı, kopma, adım, karar değişimi. Ağ her bileşen için ayrı bir Q tahmini üretir. Ajana gösterilmeyen iki bozucu vardır: **duvarlar** (hareketi engeller) ve **rüzgâr bölgeleri** (hızı yarıya indirir). Eğitim iterasyonludur ve adım bütçesiyle tekrarlanabilirdir: her koşul global ağın bir kopyasıyla sabit sayıda adım boyunca kendi içinde öğrenir; iterasyon sonunda tüm koşulların verisi global ağı eşit ağırlıkla eğitir. Makale için en az 3 eğitim tohumu koşulur. Değerlendirme, eğitimde hiç görülmemiş ama tüm koşul ve algoritmalar için aynı olan dünyalarda yapılır.

---

### 1. Dosya haritası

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

### 2. Nasıl çalıştırılır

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

### 3. Bir simülasyon adımı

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

### 4. Ortam ve fizik

#### 4.1 Roller ve hareket kuralları (D10: aynen korundu)

| Rol | Hareket ([_advance_uavs, engine.py:482](../simulation_core/engine.py#L482)) |
|---|---|
| Leader | Hedefine düz çizgide `hız` kadar ilerler; kalan mesafe ≤ hız ise hedefe oturur ve hedef `Visited` olur ([uav.py:50-69](../simulation_app/domain/uav.py#L50-L69)). Motor hedefin ziyaret sayacını artırır ([engine.py:517](../simulation_core/engine.py#L517)). Ardından drone ve ekibi `Free` olur |
| Slave | **Yalnızca** liderine uzaklığı > 0.8 × eşik ise liderine doğru gider ([engine.py:529](../simulation_core/engine.py#L529)) |
| Relay | Relay noktasına gider. Nokta = lider ile liderin ekibi dışındaki en yakın **ağ düğümünün** (drone ya da ground) orta noktası ([compute_relay_point](../algorithms/reinforcementagent.py#L221)). Her adım yeniden hesaplanır ve 10 px'den fazla kaydıysa güncellenir ([_dynamic_relay_updates, model.py:321](../algorithms/model.py#L321)); ground varsa düğüm listesine eklenir ([model.py:325](../algorithms/model.py#L325)) |
| Free | Hareket etmez |

**Gerekçe (karar D10):** RL yalnızca bu kurallar arasından seçim yapmayı öğrenir; kuralların kendisi el yazımıdır. Makalede "el yazımı politika yok" denirken bu kurallar ayrıca belirtilmelidir.

#### 4.2 Haberleşme ve kopma

- **Ağ düğümleri:** drone'lar + (ground koşullarında) yer istasyonu. Darboğaz, eklem noktaları ve kopma bu düğümler üzerinden hesaplanır ([Features.nodes](../algorithms/reinforcementagent.py#L338); bölüm koşucusu [episode.py:131-132](../experiments/episode.py#L131-L132)).
- **Darboğaz oranı:** `b = (en küçük yayılan ağacın en uzun kenarı) / eşik` ([bottleneck_edge](../algorithms/reinforcementagent.py#L155)). Graf ancak ve ancak `b ≤ 1` ise bağlıdır.
- **Kopma:** `b > 1`. Kopma bölümü bitirir. Bölüm koşucusu, kopmanın gerçekleştiği adımı ve en zayıf halkanın iki ucunu (drone numarası 1..N, **ground = 0**, ve konumu) kaydeder ([episode.py:153](../experiments/episode.py#L153)).
- **Riskli adım:** `b > 0.9`.

#### 4.3 Duvarlar ([walls.py](../simulation_core/walls.py))

- **Biçim:** Doğru parçasıdır; sayı 2–4, uzunluk 80–250 px. Drone, hedef ve merkeze en az 25 px, birbirine en az 25 px uzaktadır.
- **Haberleşme:** Duvarlar haberleşmeyi engellemez, yalnızca hareketi engeller.
- **Kayma:** Hareket bir duvarı keserse drone duvar boyunca **tam hızla kayar**. Kayma yönü, hareketin duvara paralel bileşeninin işaretidir. Dik çarpmada hedefe giden yolu kısa tutan uç seçilir.
- **Kayma hafızası ve görev anahtarı:** Kayma yönü hafızada tutulur, ama hafıza **görev anahtarına** bağlıdır: rol + hedef + lider ([_task_key, engine.py:205](../simulation_core/engine.py#L205); [_step, :213](../simulation_core/engine.py#L213)). Drone'un görevi değişirse hafıza silinir; yeni yol açıksa drone doğrudan gider.
  - **Gerekçe (karar D11):** Duvar drone'u "karşıya geçene kadar hapsetmez". Yol bulma veya yönlendirme yoktur.
  - **Gerekçe (kodda):** Hafıza olmazsa drone, hedefin duvar üzerindeki dik iz düşümünde salınır ([walls.py:11-13](../simulation_core/walls.py#L11-L13)).
- **Ölçüm:** Temas ve takılma drone başına sayılır ([_on_wall_contact, :239](../simulation_core/engine.py#L239)).

#### 4.4 Rüzgâr bölgeleri ([slow_zones.py](../simulation_core/slow_zones.py))

- **Biçim:** Daire; sayı 2–4, yarıçap 60–140 px. İçindeki drone'un hızı × 0.5 olur. Bölgeler üst üste binerse çarpan bir kez uygulanır.
- **Makalede dikkat:** Bu gerçek bir rüzgâr modeli değildir; yönü yoktur, drone'u sürüklemez, yalnızca hızı düşürür.

#### 4.5 Gözlemlenmezlik

- Bağlam duvar ve bölge alanı içermez. Bağlamdaki hız alanı nominal hızdır; rüzgâr çarpanı yalnızca o hareket için uygulanır, sonra geri alınır.
- Ajanın bozucuları hissettiği **tek kanal** gerçekleşen hareket vektörüdür: konum farkı / nominal hız ([model.py finish_step](../algorithms/model.py#L391); gözlem §6.2).
- Ajanın hafızası (yinelemeli ağ, inanç durumu) yoktur.

#### 4.6 Çoklu ziyaret (D18)

`ziyaret_coklu` koşullarında her hedef **3 kez** ziyaret edilmelidir ([REVISIT_VISITS, conditions.py:51](../experiments/conditions.py#L51)); ziyaretten sonra hedef **100 adım** ([REVISIT_COOLDOWN, :52](../experiments/conditions.py#L52)) `Visited` (bekliyor) kalır, sonra yeniden `Free` olur.

- **Motor kurulumu** ([sim_config, episode.py:42](../experiments/episode.py#L42)): `target_eval_mode="revisit"`, `clock="step"`, `threshold1 = 100` (bekleme), `revisit_visits = 3`. Tek ziyarette `single_visit` + `clock="step"`.
- **Sayaç:** Motor her ziyarette `goal.visit_count`'u artırır ve `last_visited_time`'ı adım numarasıyla yazar ([engine.py:517](../simulation_core/engine.py#L517)).
- **Bekleme ve tamamlanma** ([_update_goal_states, engine.py:348](../simulation_core/engine.py#L348)): Gereken sayıya ulaşmamış hedefte bekleme süresi dolunca hedef `Free` olur ([goal.py:95](../simulation_app/domain/goal.py#L95)); 3. ziyaretten sonra hedef kalıcı olarak `Visited` kalır.
- **Başarı:** tüm hedefler 3 kez, ağ kopmadan ([engine.py:341](../simulation_core/engine.py#L341); bölüm koşucusu `remaining_visits` ile, [episode.py:64](../experiments/episode.py#L64); başarı kontrolü [:143](../experiments/episode.py#L143)). **Kapsama** = yapılan ziyaret / gereken ziyaret.
- **Ödül:** her ziyaret +1; kopma cezası kalan **ziyaret** sayısıyla ölçeklenir (§6.5).
- **Ajan tarafı:** [visit_rule, model.py:120](../algorithms/model.py#L120) koşuldan (K, C) = (gereken ziyaret, bekleme) çıkarır; [goal_need, :128](../algorithms/model.py#L128) hedef başına kalan ziyareti verir. Snapshot bunları ve kalan bekleme süresini taşır (§6.2).
- **Makalede dikkat:** GUI'deki eski saat tabanlı devriye modu (sınırsız ziyaret, gerçek saat) bu deney modundan ayrıdır ve değişmedi.

---

### 5. Ortak dünya ve koşul ızgarası

#### 5.1 Dünya ([worlds.py](../simulation_core/worlds.py))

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

#### 5.2 Koşullar ([conditions.py](../experiments/conditions.py))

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

#### 5.3 Ground ve hedef yerleşimi (D19)

- **Konum:** Yer istasyonu sürü merkezindedir ve ağın bir düğümüdür. Drone'lar ground'dan koparsa bölüm biter (§4.2).
- **Hedef menzili:** Hedefler ground'dan en fazla R = 0,8 × drone sayısı × eşik uzakta olur ([GROUND_REACH, conditions.py:55](../experiments/conditions.py#L55); [worlds.py:58](../simulation_core/worlds.py#L58)). **Gerekçe (karar D19):** 0,8, Slave takip kuralının katsayısıdır; zincir hâlinde N drone'un erişebileceği uzaklığın bir tahmini.
- **Yerleşim** ([goal_layout, worlds.py:132](../simulation_core/worlds.py#L132)): Hedef i için temel hedef i diskin içindeyse **aynen** kullanılır (ground'suz koşulla ortak). Değilse hedef i'ye ait sıralı çekilişlerden (disk içinde alan-uniform, r = R·√u) uygun olan ilki alınır; önce hedefler arası mesafe şartıyla, sonra şartsız. Hiçbiri olmazsa deterministik halka taraması yapılır ([_goal_fallback, :180](../simulation_core/worlds.py#L180)). Küçük disklerde hedefler arası en küçük mesafe ve merkez mesafesi diskle orantılı küçültülür.
- **Ön ek:** Yerleşim yalnızca (drone, eşik) ve önceki hedeflere bağlıdır; hedef ön eki korunur. Disk tüm haritayı kapsıyorsa (ör. 20 drone × eşik 500) yerleşim temel hedeflerle aynıdır (test).
- **Makalede dikkat:** Ground'lu koşullarda hedef konumları (drone, eşik) çiftine bağlıdır; aynı bölüm numarasında ground'lu ve ground'suz hücreler aynı hedefleri kullanmayabilir.

---

### 6. DQN ajanı

#### 6.1 Yapılandırma ([AgentConfig, reinforcementagent.py:76](../algorithms/reinforcementagent.py#L76))

Tüm hiperparametreler bu nesnededir. Nesne kayıt dosyasına yazılır ve yüklemede karşılaştırılır. Tablo: §14.

#### 6.2 Ham durum ve gözlem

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

#### 6.3 Adaylar: 32 boyut ([candidates, :614](../algorithms/reinforcementagent.py#L614); [candidate_features, :651](../algorithms/reinforcementagent.py#L651))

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

#### 6.4 Her adımda karar ([build_plan, model.py:180](../algorithms/model.py#L180))

1. Bağlamdan Snapshot kurulur. Tüm drone'ların gözlemi, kümeleri ve adayları **tek seferde** çıkarılır, ağ tüm adayları **tek toplu ileri geçişle** puanlar: (aday sayısı × 5) Q değeri ([q_flat, :966](../algorithms/reinforcementagent.py#L966)). Gözlem kısmı drone başına bir kez kodlanır (§6.7).
2. Drone'lar **en yüksek toplam Q'ya göre** sıralanır. Her drone, kendinden önce atanan drone'ların bu adımdaki seçimlerinden sonra hâlâ geçerli olan en yüksek Q'lu adayını alır.
   - Geçerliliği [VirtualRoles](../algorithms/reinforcementagent.py#L706) denetler. Bu sınıf motorun plan uygulama sırasını ve `_free_uav` yan etkilerini sanal olarak uygular; relay noktasını ground dahil düğümlerle (`feats.nodes`) hesaplar. Aynı adımda iki drone aynı hedefe gidemez, takip döngüsü oluşmaz, motorun işleme sırasıyla çelişen atama yapılmaz.
   - **Doğrulama:** Rastgele politikayla binlerce adımda, ajanın beklediği roller ile motorun uyguladığı roller arasında **0 uyuşmazlık** ölçüldü (test).
3. **Keşif (eğitimde):** Her drone her adımda ε olasılıkla keşfeder. Keşifte 0.95 olasılıkla `keep`, aksi hâlde rastgele geçerli bir aday seçilir.
4. **Plan:** Yalnızca kararı **değişen** drone'lar plana yazılır, **karar sırasıyla**. Motor aynı türdeki atamaları tuple sırasıyla işler; sanal denetim de aynı sırayı varsayar.

**Gerekçe (karar D6):** 20 adımlık zorunlu karar sayacı kaldırıldı. Ajan her an fikir değiştirebilir; fikir değiştirmenin bedelini ödülden öğrenir (§6.5).

#### 6.5 Ödül bileşenleri ([team_reward, reinforcementagent.py:128](../algorithms/reinforcementagent.py#L128))

| Bileşen | Kim alır | Değer |
|---|---|---|
| visit | Takım | +1/V × bu adımda yapılan yeni ziyaret (V = gereken toplam ziyaret; görevin tamamı +1) |
| success | Takım | +1, gereken tüm ziyaretler kopmadan bittiğinde |
| disconnect | Takım | −(1 + kalan/V + 1 + 0,5 × kalan_adım/L), graf koptuğunda (terminal) |
| step | Takım | −0,5/L her adım (L = bölüm sınırı; sınırın tamamı −0,5) |
| switch | **Yalnızca değiştiren drone** | −10 × 0,5/L (10 adımlık süre), drone kararını değiştirdiği adımda (`switch_penalty`) |

Ödül görev büyüklüğüne göre normalize edilir (D24); tüm koşullar aynı ölçektedir.

- **Ziyaret birimi:** "kalan" ve "yeni", gereken ziyaretler üzerinden sayılır; tek ziyaret modunda bu hedef sayısıdır ([finish_step, model.py:401-405](../algorithms/model.py#L401-L405)).
- **Gerekçe (kodda), kopma cezası:** Ceza, kalan potansiyel ödülden büyük olmalı; yoksa erken kopma, gelecekteki adım maliyetinden kaçmanın yolu olur. γ = 0.995 ile adım maliyetlerinin sonsuza kadar indirimli toplamı 0.4'tür; kopma cezası en az 7'dir.
- **Gerekçe (karar D7), değişim maliyeti:** "Sürekli fikir değiştirmek zararlı" bilgisi kural olarak değil, ödülden öğrenilir. 0.02, 10 adımlık adım maliyetine eşittir. Motorun kendi yaptığı rol değişiklikleri (ör. ziyaret sonrası Free olma) drone'un kararı olmadığı için **ceza almaz**.

#### 6.6 Geçişler ve terminal ([model.py](../algorithms/model.py))

- **SMDP parçaları:** Bir drone'un geçişi şu durumlarda kapanır:
  - drone yeni bir karar (keep dışı) verdiğinde, ya da
  - adım numarası `keep_chunk = 10`'un katı olduğunda (tüm drone'lar için hizalı).

  Bileşen ödülleri geçiş boyunca γ^i ile birikir ([finish_step, :391](../algorithms/model.py#L391)); hedefte γ^k kullanılır.
- **Geçiş içeriği** ([Transition, reinforcementagent.py:872](../algorithms/reinforcementagent.py#L872)): gözlem, hedef ve drone kümeleri (`gset`, `uset`), adaylar, eylem, bileşen ödülleri, indirim, terminal bayrağı ve aynı alanların sonraki durum karşılıkları (`next_gset`, `next_uset` …). Kümeler ve adaylar değişken uzunluktadır; [collate, :921](../algorithms/reinforcementagent.py#L921) bunları maskeyle doldurur.
- **Gerekçe (çıkarım):** Her adımı ayrı geçiş yapmak veriyi 10 kat büyütür. Ardışık keep'ler aynı seçeneğin devamıdır.
- **Terminal ve kesme ayrımı:** Kopma, başarı ve bölüme özgü zaman sınırı (D22; ajan kalan süreyi gözleminde görür) gerçek terminaldir. Eğitim bütçesi kesmesi (`cut_steps`, D23) terminal **değildir**; sonraki durumdan bootstrap yapılır (`finish_step`, [algorithms/model.py](../algorithms/model.py)). Kopma cezası kalan sürenin adım cezasını da içerir (`team_reward(..., steps_left)`).

#### 6.7 Ağ: ödül ayrıştırmalı Q ([DecomposedQNet, reinforcementagent.py:826](../algorithms/reinforcementagent.py#L826))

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

#### 6.8 Küme kodlayıcıları: Deep Sets (D20)

[SetEncoder, :804](../algorithms/reinforcementagent.py#L804):

- Her eleman (hedef ya da drone) ortak bir küçük MLP'den (φ: `set_layers = 2` × [Linear·LayerNorm·ReLU], genişlik 128) geçer.
- Sonra **maskeli ortalama** ve **maskeli maksimum** birleştirilir → 2 × 128 = 256 boyut. Boş küme sıfır vektör verir.
- Sonuç eleman sayısından ve sırasından bağımsızdır; 1 hedefli ve 100 hedefli koşullar aynı ağla işlenir.
- **Makalede dikkat:** Bu yöntem attention değildir; MLP ve havuzlamadır (Zaheer ve ark. 2017, Deep Sets). D9'daki "attention yok" kararıyla uyumludur.
- **Toplu işlem:** Karar anında aynı adımdaki tüm drone'ların kümeleri aynı boyuttadır (maske tamamen dolu). Öğrenmede kümeler [_pad, :907](../algorithms/reinforcementagent.py#L907) ile en uzun elemana göre doldurulur ve maskelenir.

#### 6.9 Kayıt dosyası

- **Tam kayıt** ([save_checkpoint, :1030](../algorithms/reinforcementagent.py#L1030)): yapılandırma + online + hedef ağ + optimizer + sayaçlar.
- **İterasyon kayıtları** (`model_iter_XXXX.pt`): yalnızca ağırlıklar.
- **Yükleme:** Gözlem sürümü (10; [OBSERVATION_VERSION, :41](../algorithms/reinforcementagent.py#L41)) ve yapılandırma uyuşmazsa kayıt reddedilir. Bu yüzden sürüm 9 ile eğitilmiş koşular (ör. `runs/ana`) bu kodla devam ettirilemez.

---

### 7. Ortak bölüm koşucusu ve metrikler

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

### 8. İterasyonlu eğitim

[training.py](../experiments/training.py), giriş [train.py](../train.py).

#### 8.1 Bir iterasyon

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

#### 8.2 Keşif ve tohum

- ε_t, 1.0'dan 0.05'e 40 iterasyonda doğrusal düşer; sonra 0.05'te kalır. Bir iterasyon içinde tüm koşullar için aynıdır.
- **Eğitim tohumu** (`--seed`, `TrainerConfig.seed`): ağ başlangıcını, keşfi, rezervuarı ve global örneklemeyi belirler. Dünyalar yalnızca ana tohuma (`--master-seed`) bağlıdır; farklı tohumlu koşular **aynı dünyalarda** eğitilir (D21).

#### 8.3 Bütçe (D13, D21)

- **Adım bütçesi (D23):** Bütçe süreye göre değil **adıma göre** ve koşulun kendi görev süresiyle ölçekli belirlenir: β × tipik_sınır_c (taban 1000). Global aşama `global_updates` güncelleme yapar. β ve G `config.json`'dadır ve eğitim boyunca değişmez. Mantık ve adalet: MIMARI_V2 §5.
- **Kalibrasyon** ([calibrate, :481](../experiments/training.py#L481)): Koşu oluşturulurken **bir kez** yapılır (değerler komut satırında verilmemişse). En ağır ortamda (duvarlı-rüzgârlı, çoklu ziyaret, ground var, ortanca eşik = 200) her (drone, hedef) çifti için 1500 adım koşulur ([CALIB_STEPS, :478](../experiments/training.py#L478)); adım başına süre (yerel öğrenme dahil) ve 40 global güncellemenin süresi ölçülür. Ardından 3 saatlik hedefin %80'i toplamaya (işçi sayısıyla çarpılarak), %20'si global öğrenmeye bölünür. Adım bütçesi 100'e yuvarlanır ve en az 1000'dir; global güncelleme 300–40.000 arasına kırpılır.
- **Kalibrasyon** bilgisayar boşken yapılmalıdır; başka bir eğitim çalışırken ölçülen süreler şişer ve kalibrasyon durur.
- **İterasyon süresi kararlıdır (~3 saat):** bütçe kesin adım sayısıdır; yalnızca kesilmeyen ilk bölüm bütçeyi aşabilir.
- **Adalet:** Bir iterasyon içinde **tüm koşullar aynı adım bütçesini** alır.

#### 8.4 Ölçülen performans (M4, 10 çekirdek)

| Ölçüm | Değer |
|---|---|
| Eğitim adımı (yerel öğrenme dahil), 2 drone / 1 hedef | ~2 ms |
| Eğitim adımı (yerel öğrenme dahil), 20 drone / 100 hedef | ~29 ms (ayrıştırılmış ilk katmandan önce 290 ms) |
| Global güncelleme (batch 256, özellikler işçilerde) | ~0,26 s |
| Bellek, global öğrenme | 2880 koşul × 3 iterasyon × ≤ 600 geçiş ≈ 5,2 milyon ham durum, tahmini ~4–5 GB |

Kaynak: MIMARI_V2 §3 (8 Aralık kalibrasyonu).

#### 8.5 Klasör yapısı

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

#### 8.6 Kesinti, devam ve makineyi koruma

| Konu | Davranış |
|---|---|
| Çalıştırma başına iterasyon | Varsayılan **en fazla 10** iterasyon, sonra durur. Aynı komut kalınan yerden devam eder; toplam hedef 100 |
| Ctrl+C / SIGTERM | Bekleyen işler iptal edilir, işçiler hemen sonlandırılır ([_Pool, :529](../experiments/training.py#L529)). Ölçüldü: 0,3 sn |
| Atomik yazım | Yarım dosya hiçbir zaman "tamamlanmış" görünmez. Devam edince yalnızca eksik koşullar ve eksik aşamalar yapılır |
| Tekrarlanabilirlik | Koşul işleri bağımsızdır ve kendi tohumuyla çalışır; işçi sayısı sonucu değiştirmez. Doğrulama (8 Aralık): aynı küçük eğitim 4 ve 2 işçiyle koşuldu, iki iterasyonun `weights_sha256` değerleri birebir aynı çıktı (MIMARI_V2 §4) |
| Uyku engeli | `caffeinate -ims`, yalnızca eğitim süreci yaşarken ([_start_caffeinate, :556](../experiments/training.py#L556)). Başladığı loga yazılır. Ekran kapanabilir. **Kapak kapatılırsa macOS yine uyur**; eğitim duraklar, veri bozulmaz, uyanınca devam eder |
| Makineyi korumak | İşçiler düşük öncelikle (nice 10) ve tek iş parçacığıyla çalışır. Varsayılan işçi sayısı çekirdek − 2'dir (`train.py`). Geçişler diskte tutulur |

---

### 9. Kayıt sistemi ve yeniden oynatma

[recording.py](../experiments/recording.py) (D14). Alan kontrolü şöyle sağlanır:

| Dosya | İçerik | Boyut kontrolü |
|---|---|---|
| `episodes.parquet` | Bölüm başına 1 satır (§7) | Küçük |
| `decisions.parquet` | **Yalnızca karar değişiklikleri**: adım, drone, karar sırası, tür, referans, keşif mi, bileşen Q'ları (5), toplam Q, en iyi alternatifin Q'su, konum, darboğaz oranı | float32, zstd; keep yazılmaz |
| `transitions.npz` | Ham durum çiftleri (kalan ziyaret ve bekleme dahil) + eylem + bileşen ödülleri | Koşul başına ≤ 600; yalnızca son 3 iterasyon tutulur |
| `trajectories.npz` | Örnek bölümlerde her adımın konumu (float16) ve rolü | Bölümlerin ~%1'i |

**Kanıtlanabilirlik:** Simülasyon deterministiktir (çoklu ziyarette de, adım saati sayesinde). Bu yüzden **dünya + karar değişiklikleri kaydı** ile herhangi bir bölüm, ağ ağırlıkları olmadan, adım adım birebir yeniden oynatılabilir ([tools/replay.py](../tools/replay.py); `--condition` yeni klasör biçimini alır, §2). Bu, bölüm sırasında yerel model her birkaç adımda bir güncellense de geçerlidir. Araç, kayıttaki özetle yeniden oynatmayı alan alan karşılaştırır. Eğitimden alınan bölümlerde sonuç: **"BİREBİR AYNI"**.

---

### 10. Benchmark ve tablolar

#### 10.1 Benchmark ([benchmark.py](../benchmark.py))

- **Koşullar:** Eğitimle aynı ızgara (2880 koşul).
- **Dünyalar:** `bench` bölümünden k = 0..N−1. Eğitimde hiç kullanılmamış ama tüm koşul ve algoritmalar için aynı.
- **Algoritmalar:** Varsayılan `dqn` + `greedy_distance` + `connectivity_current`. Liste bir parametredir (D17). `--run` birden çok eğitim koşusu alır; her koşu ayrı bir algoritma olur: `dqn_s<tohum>` (tohum koşunun `config.json`'ından; ε = 0). Aynı tohumlu iki koşu, farklı ajan yapılandırması ya da farklı adım sınırı reddedilir.
- **Kanıt:** Her satırda dünya, yerleşim ve hedef parmak izi, DQN için model dosyasının SHA-256'sı ve kod commit'i bulunur.
- **Protokol kilidi:** Çıktı klasörü (`benchmark.json`) ilk çalıştırmada ana tohum, adım sınırı ve modeller sözlüğüyle (`models`: her `dqn_s<tohum>` için yol, SHA-256, iterasyon, koşu, tohum) kilitlenir. Aynı adla başka bir modelle yazmak reddedilir; yeni tohumlar sonradan eklenebilir.
- **Kesinti:** Parça parça (varsayılan 25 bölüm) atomik yazılır; aynı komut devam eder.
- **Süre:** Tam ızgara (2880 koşul × (3 DQN tohumu + 2 taban) × N) uzun sürer; 20 drone / 100 hedef / çoklu ziyaret hücreleri en ağırlarıdır. v2.1 ızgarasında tam ölçüm yapılmadı.

#### 10.2 Çıktılar

```
<out>/benchmark.json                                   protokol kilidi, modeller, kod, ortam, ızgara
<out>/<koşul klasörü>/<algoritma>/ep_*.parquet, decisions_*.parquet (DQN)
<out>/<koşul klasörü>/tablo.md                         KOŞULUN KENDİ TABLOSU
    koşul klasörü = <ortam>/ziyaret_<tek|coklu>/ground_<yok|var>/esik_<T>/drone_<N>/hedef_<M>
<out>/tablolar/genel.md, genel.tex                     protokol, doğrulama, tohumlar arası, kırılımlar, test özeti
<out>/tablolar/matrisler.md                            her ortam × ziyaret × ground × eşik için drone × hedef matrisleri
<out>/tablolar/ozet.csv, testler.csv
```

#### 10.3 Tablolar ve istatistik ([tablolar.py](../tablolar.py), [stats.py](../experiments/stats.py))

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

### 11. Karşılaştırma algoritmaları

- **Greedy** ([greedy.py](../algorithms/greedy.py)): Her Free drone en yakın Free hedefe gider. Bağlantı mantığı yoktur. "Bağlantıyı hiç düşünmeyen" alt sınırdır. Ground'lu koşullarda ground'dan kopmayı da önlemez (test).
- **Bağlantı-korumalı** ([current.py](../algorithms/current.py)): Kural tabanlıdır; her adım sıfırdan plan kurar. Bileşenleri 0.9 × eşikte hesaplar ve riskli bağlantıları Slave atamasıyla çözer.
  - **Kalkan** ([allow_movement](../algorithms/current.py#L98)): Bir drone'un nominal sonraki konumu ağı 0.99 × eşikte koparıyorsa hareket veto edilir.
  - **Makalede dikkat:** Kalkan merkezi bir kontroldür; DQN'de böyle bir kontrol yoktur. Kalkan duvar kaymasını tahmin etmez; bu yüzden duvarlı ortamlarda kopma ve takılma görülebilir. Karar gereği kalkan düzeltilmedi. Eşik 50'de birçok bölümde kilitlenir ve zaman aşımına düşer (MIMARI_V2 §3).

---

### 12. GUI

[main_window.py](../simulation_app/ui/main_window.py) (D16):

- **Koşul ve dünya paneli:** ortam, ziyaret modu (tek/çoklu), ground (yok/var), eşik (50 / 100 / 200 / 500), drone, hedef, dünya bölümü (eğitim/test) ve numarası seçilir ([selected_condition, :462](../simulation_app/ui/main_window.py#L462); kutular [:381-382](../simulation_app/ui/main_window.py#L381-L382)).
- **"Dünyayı Yükle"** ([load_world, :473](../simulation_app/ui/main_window.py#L473)): eğitim ve benchmark ile **aynı üreticiyi** kullanır (ground dahil). Ayrıca koşulun motor ayarını (`condition_config = sim_config(cond)`: adım saati, çoklu ziyaret K ve bekleme) etkinleştirir; motor böylece deneyle aynı kurallarla çalışır ([build_simulation_config, :588](../simulation_app/ui/main_window.py#L588)). "Sıfırla" bu ayarı kaldırır ve GUI'nin kendi ayarlarına döner ([reset_simulation, :760](../simulation_app/ui/main_window.py#L760)).
- **"Modeli İzle":** Seçilen koşunun son global modelini (`runs/<koşu>/global/latest.pt`) seçili dünyada ε = 0 ile canlı oynatır.
- **"Yapay Zeka Eğit"** ([toggle_training, :547](../simulation_app/ui/main_window.py#L547)): `train.py --name <koşu> --seed <tohum>`'u alt süreç olarak başlatır; yani **aynı kod** çalışır. Koşu adı varsayılanı `ana_s0`'dır; tohum adın sonundaki `_s<N>`'den alınır (yoksa 0). Durdurma düğmesi Ctrl+C ile aynı güvenli yolu kullanır. Eğitimin son log satırı panelde görünür.
- **Algoritma listesi:** Greedy, Bağlantı-korumalı ve (eğitilmemiş) Drone DQN. Eğitilmiş model "Modeli İzle" ile kullanılır.

---

### 13. Testler

`python -m unittest discover -s tests` → **38 test, hepsi geçiyor** (8 Aralık 2026, ~60 sn). Yeni: `TimeoutTests` (referans, sınırın yalnızca göreve bağlı olması, tüm algoritmalara aynı sınır, kopmanın beklemekten ucuz olmaması, bütçe kesmesinin tam ve bootstrap'li olması).

| Test dosyası | Doğrulanan |
|---|---|
| [test_worlds.py](../tests/test_worlds.py) | Dünya determinizmi; eğitim ve test tohumlarının ayrılığı; **her ön ekin her eşikte bağlı olması**; konum geçerliliği (sınır, duvar mesafesi); merkezin tüm eşiklerde ortak olması; motora ön ek yüklemesi; **2880 benzersiz klasör** ve `from_key` / `from_folder` gidiş-dönüşü; **ground hedeflerinin menzil içinde olması ve ön ek / determinizm**; **ground'un merkeze yüklenmesi** ve başlangıçta ağın bağlı olması; **çoklu ziyaret: adım saati**, hedef başına 3 ziyaret, ziyaretler arası ≥ 100 adım, kapsama 1, determinizm; **ground'dan kopmanın algılanması** (kopma kaydında ground = 0); görev değişince kayma hafızasının silinmesi (drone hapsedilmez) |
| [test_agent.py](../tests/test_agent.py) | **Sanal roller = motorun rolleri** (rastgele politika, binlerce kontrol, 0 uyuşmazlık); gözlem/küme/aday boyutları ve ham durumdan aynen yeniden üretim; **lider adayları = tüm serbest hedefler**; **ground ve çoklu ziyaret özellikleri** (düğüm sayısı = drone + 1, K = 3); **karar kaydından birebir yeniden oynatma**; ödül ayrışımının tutarlılığı; yerel eğitim ve kayıt dosyası gidiş-dönüşü |
| [test_simulation.py](../tests/test_simulation.py) | Kayıt sistemi, kaydet/yükle, hız, algoritma değişimi, revisit modunda hedefin yeniden açılması, kenar durumları |

---

### 14. Tüm sabitler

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
| Ödül (D24, normalize): ziyaret toplamı / başarı / adım toplamı / kopma tabanı / değişim | +1 / +1 / −0,5 / −1 / 10 adım | AgentConfig |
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

### 15. Sürüm tarihçesi

| Sürüm | Tarih | Özet |
|---|---|---|
| v1 (`700cdca`…`9c7924f`) | 18 Kasım – 7 Aralık 2026 | Ortam başına ayrı DQN modelleri, olay tabanlı karar (20 adım sayacı), takım ödülü, müfredatlı eğitim. Duvar fiziği üç kez değişti: dur → iz düşümü kadar kayma → tam hızla kayma. Modeller ve sonuçlar silindi; kodu git geçmişinde |
| v2 | 8 Aralık 2026 | Tek global model, 720 koşul, ortak dünya (eğitim ve test ayrı), her adımda karar + değişim maliyeti, ödül ayrıştırmalı Q, iterasyonlu eğitim, Parquet kayıt + birebir yeniden oynatma, koşul klasörleri ve tablolar, GUI aynı kodla |
| **v2.1** (bu belge) | 8 Aralık 2026 | D18–D22: çoklu ziyaret (3 ziyaret, 100 adım bekleme, adım saati) ve ground (sürü merkezinde ağ düğümü, hedefler menzil içinde) faktörleri → **2880 koşul**; tüm serbest hedefler lider adayı, Deep Sets ile tüm hedef ve drone'lar, ayrıştırılmış ilk baş katmanı, 32 boyutlu aday (f27 kopma riski); gözlem sürümü 10, 242 boyut, 385.925 parametre; adım bütçesiyle tekrarlanabilir eğitim (kalibrasyon bir kez, deterministik torch, `weights_sha256`), eğitim tohumu ve çoklu tohum benchmark'ı (`dqn_s<tohum>`, tohumlar arası tablo); bölüme özgü adil zaman sınırı (κ = 2,5) ve göreve göre ölçekli eğitim bütçesi (D22, D23). v2 ile eğitilmiş koşular devam ettirilemez |

v1'in benchmark'ında DQN, kural tabanlı Bağlantı-korumalı algoritmayı hiçbir koşulda anlamlı biçimde geçemedi. Sonuçlar üç farklı duvar fiziğiyle üretilmişti. v2'nin gerekçesi budur.

---

### 16. Bilinen sınırlılıklar ve makalede dikkat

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


---

# Bölüm B — Tasarım kararları (D1–D50)

> Asıl: `docs/MIMARI_V2.md` §1–5. Aynen korundu. §6 (bağımsız kod incelemesi) belge 2, Ek A'ya taşındı. **Yeni kararlar bu tabloya D36'dan başlayarak eklenir.** Not: D33 yazılıp silindi (sabit haritalı iterasyon; kullanıcı vazgeçti).


> Bu belge, 8 Aralık 2026'da kullanıcıyla kararlaştırılan yapının **bağlayıcı tanımıdır**. Bir karar değişirse önce bu belge güncellenir. Kararların koddaki karşılığı ve dosya:satır ayrıntıları: [KOD_DOKUMANTASYONU.md](1_PROJE_VE_GECMIS.md).
>
> **Güncel (10 Aralık 2026):** D26–D27 ile yapı yenilendi: 1280 koşul, koşul başına 6 bölüm, her iterasyonda yeni dünyalar (D28), tohuma özgü (D29), 25 iterasyon × 3 tohum, P1 ödül düzeltmesi. Eski `runs/ana_s0` silindi; aşağıdaki D2, D13, D23, D25'in eski değerleri (2880 koşul, 100 iterasyon, adım bütçesi, ε 0,20) D26 ile geçersizdir.
>
> **Durum (8 Aralık 2026, akşam):** D1–D24 uygulandı ve testlerle doğrulandı (38 test). 9 Aralık'ta bağımsız kod incelemesinin bulguları düzeltildi (§6). D18–D23 aynı gün eklendi: çoklu ziyaret, ground, tüm hedeflerin görülmesi, tekrarlanabilir bütçe ve çoklu tohum, bölüme özgü adil zaman sınırı, göreve göre ölçeklenen eğitim bütçesi. Bu değişiklikler ızgarayı 720'den 2880 koşula çıkardı, gözlem sürümü 10 oldu. Önceki yapıyla eğitilmiş koşular (ör. `runs/ana`) bu kodla devam ettirilemez.

### 1. Kararlar (özet)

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
| D24 | **Ödül göreve göre normalize.** V = gereken toplam ziyaret, L = bölüm sınırı. Ziyaret +1/V (görevin tamamı +1), başarı +1, adım −0,5/L (sınırın tamamı −0,5), karar değişimi = 10 adımlık süre (−5/L), kopma −(1 + kalan/V + 1 + 0,5 × kalan_adım/L). Tüm koşullar aynı ölçektedir; en kötü kopma ≈ −3,5. Önceki ölçekte kopma −365'e kadar çıkıyor ve diğer Q başlarını bastırıyordu (§6) |
| D25 | **Keşif (ε) 0,20 → 0,05, ilk iterasyondan son iterasyona doğrusal** (kullanıcı kararı, 9 Aralık 2026). Eski eğri 1,0 → 0,05 / 40 iterasyondu: ε ≈ 0,9 iken verinin çoğu rastgele kopmalardı, model ise iterasyon 2'de bile başarıyı %7,9 → %19,4'e çıkarıyordu. ε(t) = 0,20 − 0,15 × (t − t₀)/(T − 1 − t₀), T = `iterations_total`. Değerler `config.json`'dan türetilir ve her iterasyonun `plan.json`'una yazılır (tekrarlanabilir). `ana_s0`: iterasyon 0–3 eski eğriyle koştu (1,000 / 0,976 / 0,953 / 0,929; `eps_legacy`), t₀ = 4'ten itibaren yeni eğri. Yeni tohumlar (s1, s2) baştan yeni eğriyle koşar; makalede tohum 0 için bu fark belirtilmeli |
| D23 | **Göreve göre ölçeklenen eğitim bütçesi.** Koşul c'nin iterasyon başına bütçesi = max(1000, round(β × tipik_sınır_c)). İlk bölüm hiç kesilmez; sonraki bölümler bütçe dolunca kesilir. Kesme terminal değildir: bootstrap yapılır, kesilen bölüm oranlara girmez. β, iterasyon ≈ 3 saat olacak şekilde kalibrasyonla bir kez belirlenir. Ayrıntı: §5 |
| D26 | **Kompakt yeniden yapı (10 Aralık 2026, kullanıcı kararı).** Eski koşu (`ana_s0`, 2880 koşul, 7 iterasyon) silindi. (a) **Izgara:** drone {2, 3, 5, 10} × hedef {1, 3, 5, 10, 20}; ortam, ziyaret, ground, eşik aynı → **1280 koşul**. 20 drone ve 40+ hedef, tek bölümü bile saatler süren koşullardı. (b) **Sabit bölüm sayısı:** her koşul her iterasyonda `episodes_per_condition` = 6 bölüm oynar; adım bütçesi, kalibrasyon ve yeniden dengeleme bu modda yoktur. (c) **Aynı dünyalar:** bölüm j, her iterasyonda ve her koşulda `train/j` dünyasıdır; iterasyonlar arası tek fark model ve ε'dur. Yapı aynı kalır: her koşul global modelin kopyasıyla başlar ve kendi içinde yerel öğrenir (önce koşan koşul sonrakine avantaj sağlamaz); iterasyon sonunda global model tüm koşullardan eşit katılımla öğrenir. (d) **25 iterasyon, 3 tohum**; ε 0,30 → 0,05 doğrusal (iterasyon içinde sabit). (e) **Global güncelleme** 18.000/iterasyon (~%30 süre). (f) **Sürü ağırlık merkezi:** drone sayısı değişse de zincirin ağırlık merkezi dünya merkezine kaydırılır (`uav_positions`); duvar veya harita kenarı engellerse en yakın geçerli kaydırma aranır. 6.400 yerleşimde %81,7 tam merkezde, %95,5'i 50 px içinde, ortalama sapma 7 px. **Bütçe gerekçesi:** eski modelle (iterasyon 6) 1280 koşulda koşul başına 1 bölüm ≈ 18 dk (8 işçi); 6 bölüm ≈ 1,8 sa + global ~0,8 sa ≈ 2,6–2,9 sa/iterasyon → tohum başına ~3 gün, 3 tohum ~9 gün. Gerçek süre politikaya bağlıdır; iterasyon 0'da ölçülür |
| D27 | **P1 düzeltmesi: hedefe gitmek her zaman cazip (10 Aralık 2026).** Sorun: iterasyon 4–6'da zaman aşımı %52–58; model kopmamayı öğrenmiş, hedefe gitmek yerine oyalanıyordu. (a) **γ = 0,9995** (adım başı; eskisi 0,995): 1000 adım sonraki ödül ×0,007 yerine ×0,61. (b) **Zaman aşımı cezası:** sınıra ulaşınca −1 × kalan/V (bitirilmeyen iş kadar; adım bileşeninde). (c) **Ziyaret ödülü** toplamı +2 (2/V; eskisi +1). (d) **Kopma** formülü aynı: −(1 + 2·kalan/V + 1 + 0,5·kalan_adım/L). Kopma, şimdiden zaman aşımına kadar beklemekten her durumda en az **2** puan kötü; en kötü kopma ≈ −4,5 (test: `test_disconnect_never_cheaper_than_waiting`, `test_timeout_costs_unfinished_work`). Gözlem sürümü 12 |
| D28 | **Dünya dizisi (10 Aralık 2026, kullanıcı kararı).** D26(c) değişti: iterasyon t'nin bölüm j'si `train/(t·1000+j)` dünyasıdır. Her iterasyon yeni dünyalar görür (ezber yok, genelleme — prosedürel üretimli RL'de standart); dünyalar yalnızca master_seed'e bağlı olduğundan 3 tohumun t. iterasyonu birebir aynı dünyalarda oynar, tohumlar yalnızca ağ başlangıcı, keşif ve örneklemede ayrışır. Test her zaman eğitimde görülmeyen sabit `bench` dünyalarındadır. D26 ile başlatılan kısmi `ana_s0`/`ana_s1` silindi. |
| D29 | **Tohuma özgü dünyalar (11 Aralık 2026, kullanıcı kararı).** Eğitim dünyalarının kaynağı `master_seed + seed`: iterasyon t, bölüm j → `build_world("train", t·1000+j, 2026+seed)`. Aynı tohum her zaman aynı dünyaları üretir; farklı tohumlar farklı dünya dizileri görür, böylece tohum varyansı hem algoritmayı hem dünya örneklemesini kapsar. Tohum 0 için kaynak 2026'dır, D28 ile birebir aynıdır; çalışan `ana_s0` etkilenmedi (iterasyon 10'un dünya parmak izleri yeniden üretilerek doğrulandı). Test (`bench`) dünyaları tüm tohumlarda ortaktır. |
| D30 | **Sürü hızı kuralı (17 Aralık 2026, kullanıcı kararı).** Bir drone, (dolaylı) takipçilerinden (Slave/Relay) en yavaşının hız çarpanından hızlı gidemez (`engine._formation_factors`, bayrak `FORMATION_SPEED`). Neden: yavaş bölgede takipçi yarı hızdayken lider tam hızla bölgeden çıkınca 0,8 × eşik tamponu ~8 adımda eriyor ve ağ kopuyordu; basit kural konvoyu bile eşik 100'de kopuyordu, kuralla başarılı. `FORMATION_SPEED = False` eski (v2) fiziktir; ana_s0/s1/s2 o fizikle eğitildi. |
| D31 | **Ödül v3 (17 Aralık 2026).** `AgentConfig.reward_version = 3` (varsayılan 2 = eski). Görevin tamamı +5 (ziyaret başına 5/V); en yakın serbest hedefe ek +0,5 × ziyaret ödülü (uzaklıkla azalır); karar değişimi −0,1 × ziyaret ödülü; adım −1,5/L; zaman aşımı −1; başarı +3; kopma −3; potansiyel temelli yaklaşma şekillendirmesi (Φ = −en yakın drone-hedef / köşegen). Geçici deneyde 5 drone/5 hedefte ~5 dk'da %95. |
| D32 | **Müfredatlı çevrimiçi eğitim (17 Aralık 2026, kullanıcı kararı).** `train_mufredat.py` / `experiments/mufredat.py`. Tek model, her bölümün geçişleri doğrudan merkezi hafızaya; koşullar kolaydan zora; aktif koşul son 50 bölümde ≥%80 olunca sıradakine geçilir (tavan 3000 bölüm); bölümlerin %25'i geçilmiş koşullardan tekrar; ε sabit 0,05; tek koşu. Ödül v3, sürü hızı açık. |
| D34 | **Bütçeli sürekli eğitim v4 (19 Aralık 2026, kullanıcı kararı).** `train_butceli.py` / `experiments/butceli.py`. Başlangıç: `mufredat_v3/model/latest.pt`, işlevi koruyan genişletmeyle (yeni gözlem sütunları sıfır ağırlık, `widen_learner`). Dört değişiklik (`AgentConfig`, varsayılanları kapalı): koşul grubu başına kotalı rezervuar hafıza (`StratifiedReplay`), n-step = 5, gerginlik potansiyeli (λ 1, eşik 0,8), zincir öznitelikleri (MST: çapaya derinlik, yoldaki en gergin halka, üst halka). Program: 38 saat (tarama: her koşul 4 bölüm; odak: w = 0,15 + 4s(1−s)), yeni eğitim dünyaları `train/4040`, ardından 2 saat bench testi (ε 0). Soy ağacı ve gerekçeler: `docs/1_PROJE_VE_GECMIS.md` Bölüm C |
| D35 | **Koşul koşul sabit bütçeli eğitim v5 (21 Aralık 2026, kullanıcı kararı).** `train_kademeli.py` / `experiments/kademeli.py`. D34 sonucu: 38 saatte koşul başına ~70 bölüm, başarı sabit ~%49, bench %37,9; gerginlik cezası düşük eşikte zincir kurmayı cezalandırdı (ground'suz eşik 50: %83 → %3) → **gerginlik kapatıldı (λ 0)**; n-step 5, zincir öznitelikleri, kotalı hafıza korundu. Başlangıç modeli: mevcut motorda bench'te (2 tur × 1280, ε 0) en iyi olan `ana_s0/global/latest.pt` (%43,1; v4 %40,1; A %29,3). Protokol: kolaydan zora, önce 10 drone hariç 960 koşul, sonra 10 droneli 320; koşul başına 240 bölüm (A'da %80'e ulaşanların %90'ı ≤240), son 50 bölümde %35–%80 arası kalana +480 bölüm ek eğitim (kademe.csv'de açıkça), %25 tekrar; dünyalar `train/5050`. Test: bench × 10 tur, iki model (`ana_final.pt`: 10 drone eğitimi öncesi, `final.pt`). |
| D36 | **Olay bazlı karar (21 Aralık 2026, kullanıcı kararı).** `AgentConfig.event_decisions`. Drone yalnızca bir olayda seçim yapar: (a) görevini motor bitirdi/değiştirdi, (b) bir hedef ziyaret edildi ya da bekleme süresi dolup yeniden serbest kaldı, (c) MST'deki bir bağı `event_risk_ratio` (0,9) × eşiği geçti (yükselen kenar; üstünde kaldıkça `event_risk_repeat` = 10 adımda bir), (d) başka bir drone karar değiştirdi (kendi son değişiminden `event_min_hold` = 5 adım sonra), (e) `event_max_wait` = 50 adımdır karar vermedi. Olay yoksa ağ çalışmaz. Geçiş parçası olayda kapanır ve açılır (`keep_chunk` kullanılmaz). Keşif karar başınadır: ε olasılıkla geçerli adaylardan rastgele (koru dahil). D6'nın yerini alır; bayrak kapalıyken D6 davranışı aynen sürer. Kod: `model.py: _events, build_plan` |
| D37 | **Durma cezası (21 Aralık 2026, kullanıcı kararı).** `AgentConfig.v3_stall_total` (pilotta 6 = 2 × kopma cezası). Ziyaret bekleyen hedef varken hiçbir drone'un hareket etmediği adım başına −toplam/L, adım bileşenine. Ceza süreye değil hareketsizliğe bağlıdır. Gerekçe: bağlantı kural/veto ile korunmayacak (K2); durmak bedavayken ağ "koru" demeyi öğreniyordu (durma −2,5, kopma −3). Kod: `model.py: _reward_v3`; test `tests/test_v6.py: V6Stall` |
| D38 | **Relay kuralı düzeltmesi (21 Aralık 2026, kullanıcı kararı).** `AgentConfig.relay_anchor`. (a) Relay noktası için aday düğümler çapaya (ground; yoksa en büyük bileşen) bağlı bileşenle sınırlanır (`compute_relay_point(..., thr, anchor)`, `anchored_nodes`). (b) Takipçisi olan relay'in noktası da güncellenir; motor aynı liderin relay'i için yalnızca noktayı değiştirir, ekibi dağıtmaz (`engine._apply_relay_assignment`, algoritmanın `relay_in_place` özelliğiyle açılır; forklanan algoritmaların davranışı değişmez). Relay'in kendi alt ağacı aday olamaz |
| D39 | **Aynı hedefe birden çok lider (21 Aralık 2026, kullanıcı kararı).** `AgentConfig.shared_goals`. Atanmış (Visited olmayan) hedefler de lider adayıdır. İlk varan ziyareti yapar; aynı hedefe giden diğer liderler ve ekipleri o adımda boşa düşer, çift ziyaret sayılmaz. Hedef, ona giden başka lider varken serbest bırakılmaz. Ek ödül yok (takım ödülü). Kod: `engine._apply_goal_assignment, _free_uav, _advance_uavs`; `VirtualRoles.valid`; test `V6Consistency` (ajan–motor 0 uyuşmazlık, ziyaret sayacı aşılmıyor) |
| D40 | **Pilot eğitici ve doğrulama bölümü (21 Aralık 2026).** `train_pilot.py` / `experiments/pilot.py`: az sayıda koşul, sıfırdan, koşullar sırayla döner; ε 0,30 → 0,05 (bölümlerin ilk %40'ında); kotalı hafıza, n-step 5. Her 600 bölümde `val` dünyalarında (yeni üçüncü bölüm, `worlds.SPLITS`) ε = 0 ölçümü → `val.csv`. Varyantlar (`VARIANTS`): `v6` (D36–D39 + risk potansiyeli λ 1, eşik 0,9), `eski` (v5 ajan ayarları), ve her biri tek değişikliği kapatan beş ablasyon. Yeni ölçümler: `decision_points` (karar anı sayısı), `stall_steps` (kimsenin hareket etmediği adım). İlk koşular: `runs/pilot_v6`, `runs/pilot_eski` (21 Aralık 19:52; 6 zor ground'lu koşul, eğitim dünyaları `train/6060`). v5_kademeli 311/1280'de durduruldu (devam edebilir) |
| D41 | **Kalan süreyle ölçeklenen kopma cezası (21 Aralık 2026, kullanıcı onayı).** `AgentConfig.v3_disc_scaled`. Kopma = −(v3_disc + (v3_stall_total + v3_step_total) × kalan_adım/L + v3_timeout): kopmak her an, o andan sona kadar durmaktan v3_disc (3) kadar pahalıdır. Neden: D37 ile tüm bölüm durmak −8,5, kopmak sabit −3 oldu; `pilot_v6`'da ağ erken kopmaya kaçtı (ortanca kopma anı sınırın %18'i). Sonuç (`pilot_v6b`): kopma azaldı ama durma geri geldi; başarı değişmedi. Test: `V6Disconnect` |
| D42 | **Sıralı karar (21 Aralık 2026).** `AgentConfig.event_stagger`. Aynı adımda birden çok drone'un olayı varsa yalnızca en yüksek Q'lu olan karar verir; diğerleri sonraki adımda, onun yeni rolünü gerçek durumda görerek karar verir (`model.py: pending`). Neden: `pilot_v6b` modeli izlendiğinde lider atamalarının ~üçte birinde 2–5 drone aynı adımda lider oluyordu. Sonuç (`pilot_v6c`): eşzamanlı lider sorunu kalktı, başarı değişmedi. Test: `V6Stagger` |
| D43 | **Adaylarda rolden bağımsız bağ bilgisi (21 Aralık 2026).** `AgentConfig.cand_links`; aday boyutu 32 → 38. Her aday için "bu seçimle varacağım nokta" (lider: hedef; slave: takip edilen drone'un 0,8 × eşik gerisi; relay: relay noktası; keep/free: bugünkü hedef noktası ya da bulunduğu yer) üzerinden: o noktada ekip dışındaki en yakın ağ düğümü / eşik; noktanın çapaya (ground; yoksa ağ merkezi) uzaklığı / eşik; çapadan uzaklaşma / eşik; slave/relay adayında karşı drone'un 3 zincir özniteliği. Tek liderli zincir varsayılmaz (kullanıcı uyarısı: birden çok lider olabilir). Neden: `pilot_v6c` izlemesinde ağ, uzak hedef kaldığında kimseyi lider yapmıyor, takipçiler "kimin takipçisi olmalıyım"ı kör seçiyordu. Koşu: `pilot_v6d` (21 Aralık 22:29). Test: `V6CandLinks` |
| D44 | **Mesafe müfredatı (21 Aralık 2026).** Yalnızca eğitimde, ground'lu hedef menzili bir çarpanla küçültülür (`WorldSpec.reach_scale`, `with_reach_scale`; `PilotConfig.reach_start`). Doğrulama ve bench her zaman tam menzildedir (D19). Sabit takvimli sürüm (0,35 → 1,0, bölümlerin ilk yarısında): `runs/pilot_v6d_muf`. Gözlem: menzil 0,39'da eğitim başarısı %81–87 (neredeyse eğitimsiz ağla; yakın hedef kolay), menzil büyüdükçe 600 bölümde 5–6 puan düşüyor |
| D45 | **Ekip dağılmaz (21 Aralık 2026, kullanıcı onayı).** `AgentConfig.keep_team`. Bir drone rol/hedef değiştirdiğinde ya da hedefini ziyaret ettiğinde takipçileri (Slave/Relay) ona bağlı kalır; takipçi yalnızca kendi kararıyla ayrılır. Motor: `_free_uav` yalnızca drone'u kendi liderinden ayırır; ziyarette ekip geri bağlanır (`_advance_uavs`). Forklanan `uav.py` değişmedi; forklanan algoritmaların davranışı aynı (bayrak algoritmadan okunur). Aynı onayla kopmanın beklemeye göre ek bedeli 3 → 1 (`v3_disc = 1`). Varyant `v6e`. Test: `test_team_survives_visit_and_goal_change`, `test_roles_match_engine_keep_team` |
| D46 | **Uyarlamalı müfredat (21 Aralık 2026, kullanıcı isteği: "öğrenene kadar tekrar").** `PilotConfig.reach_adaptive`. Her koşulun kendi menzil seviyesi vardır; o seviyedeki son 40 eğitim bölümünün %75'i başarılıysa menzil 0,05 artar, değilse aynı menzilde tekrar eder. Seviyeler `durum.json`'da, kullanılan menzil `bolumler.csv`'de. Gece koşuları (21 Aralık 23:54): `runs/gece_v6e` (zor 6 koşul, 9 saat) ve `runs/gece_kucuk` (432 koşulluk küçük ızgara, koşul başına 240 bölüm) |
| D47 | **Relay'ler hattı eşit böler (22 Aralık 2026, kullanıcı onayladı; varsayılan kapalı).** `AgentConfig.relay_spread`, `compute_relay_point(..., sibs, me)`. Aynı liderin m relay'i, taban düğüm (liderin ekibi dışındaki en yakın, çapaya bağlı düğüm) ile lider arasındaki hattı m+1 eşit parçaya böler; sıra taban düğüme yakınlığa göre. m = 1 eski orta nokta kuralıdır. Gerekçe: `gece_v6e` 114.000 bölümde 5 drone / eşik 100 / ground'lu koşulda %0'da kaldı; aynı haritalarda elle yazılmış eşit aralıklı zincir 19/20 başarı verdi, yani koşul yapılabilir ama orta nokta kuralıyla 4–5 halkalı zincir ifade edilemiyor. Rol seçimi yine ağda. Varyant `v6f`; testler `tests/test_v6.py: V6RelaySpread`. |
| D48 | **Odaklı koşul seçimi (22 Aralık 2026; kullanıcının "öğrenene kadar tekrar" isteğinin koşul seçimine uygulanması).** `PilotConfig.focus` (`--focus`). Bölümlerin `focus` payı, ağırlığı `0,05 + (1 − son başarı) + (1 − menzil)` olan koşullardan çekilir; kalanı sırayla herkese eşit dağılır (unutmayı önlemek için). Gerekçe: `pilot_v6f`'de zor koşul %70'i koşul başına ~3.000 bölümde geçti; küçük ızgarada koşul başına 300 bölüm düşüyor ve `kucuk_v6f` ground'lu dar eşik hücrelerinde %6–36'da kaldı. Ayrıca eğitici her doğrulamanın modelini `model/val_XXXXXXX.pt` olarak saklar (en iyi model `val` ile seçilir). Varsayılan 0 (kapalı). |
| D49 | **Adaya ekip bilgisi (23 Aralık 2026, kullanıcı: "BUNU YAP").** `AgentConfig.cand_team`; aday boyutu +6 (38 → 44). Sütunlar: şu anki lider payı; bu aday seçilirse lider payı; bu aday seçilirse destekçi (Slave + Relay) payı; sahibi dışında ground'a doğrudan bağlı drone payı; "ground'un tek bağlantısı benim" bayrağı; sahibi çıkarsa çapadan kopacak düğüm payı. Karar yine ağda; kural ya da maske yok. Gerekçe: zayıf bölgede aynı anda 3–4 lider ve Ground–Lider kopmaları (belge 2 §3). |
| D50 | **Tavanlı toparlama ödülü (23 Aralık 2026, kullanıcı tasarımı).** `AgentConfig.v3_recover_total` (1,0), `v3_recover_from` (0,9). Darboğaz / eşik 0,9'u geçince tehlike "kurulur"; kopmadan 0,85'in altına inilince `v3_recover_total / (2V)` ödenir (V = gereken toplam ziyaret), bölümde en çok 2V kez; toplam ≤ 1,0. Tavan gerekçesi (kullanıcı şartı): ödülü zaman bitene kadar sağmak, görevi son anda bitirmekten kazançlı olamaz; bitirmenin ek getirisi en az 5/V + 3 (başarı) + 1 (zaman aşımı yok) > 1. Ödül kopma bileşenine (`C_DISCONNECT`) yazılır ve ayrıca `r_recover`, `recoveries` sütunlarıyla raporlanır (ödül payı tablosu için). Kural değil, yalnızca ödül. |
| D51 | **Öğrenme hızı azalması + zor koşul kümeleri (23 Aralık 2026).** `PilotConfig.lr_end` / `--lr-end`: öğrenme hızı bölümler boyunca `agent.lr`den `lr_end`e doğrusal iner (0 = sabit). Gerekçe: üç koşuda tepe sonrası gerileme. Yeni kümeler: `zor35` (3–5 drone, eşik 50/100/200; 288 koşul), `ground5` (ground var + 5 drone; 72 koşul). |
| D52 | **Relay "uzayıp dur" (24 Aralık 2026, kullanıcı önerisi ve onayı).** `AgentConfig.relay_hold` (v6h: 0,85; 0 = kapalı). Relay, taban düğüme bağını relay_hold × eşikten fazla germez; aynı liderin relay'leri tabandan itibaren en çok bu aralıkla dizilir. Zincir gevşekse D47 eşit bölmesi aynen geçerli. Lider menzil dışına çıkarsa zincir yerinde kalır, yalnızca liderin bağı gerilir. Seçim yine ağın; veto yok. |
| D53 | **"Çapaya dön" eylemi (24 Aralık 2026, kullanıcı önerisi ve onayı).** `AgentConfig.home_action`; yeni aday türü `KHOME`: drone ground'a (yoksa o anki ağ merkezine) gider ve kalır. Ödülü ve cezası yok ("kaçış yolu"; kullanıp kullanmamayı ağ keşfeder). Motorda lidersiz Relay (`leader_id = -1`, yalnızca algoritma `home_action` açıksa). Aday boyutu +1 (44 → 45, tür sütunu en sonda). Varyant `v6h` = v6g_bilgi + D52 + D53. |
| D54 | **"Tam gergin" relay seçeneği (24 Aralık 2026, kullanıcı).** `AgentConfig.relay_tight` (0,95; 0 = kapalı). Yeni aday türü `KRELAYT`: aynı relay kuralı, aralık 0,95 × eşik; `relay_hold` (0,85) "güvenli" relay yanında ayrı aday. Hangisini ne zaman seçeceğini ağ öğrenir. Kip `Snapshot.tight` ile taşınır; aday +1 sütun. Varyant `v6h_gergin`. |
| D55 | **Lider taşıyan relay zinciri bırakırsa ceza (24 Aralık 2026, kullanıcı).** `v3_carry_frac` (0,3 × ziyaret ödülü; 0 = kapalı), yalnız bırakan drone'a, değişim bileşeninde. "Taşıyor" = Relay ve takip zincirinin ucu hedefi olan Lider. Aynı zincirde relay kalmak (güvenli ↔ gergin, zincirin başka halkası) cezasız. Hedef alınınca lider serbest kalır → ceza yok. Ağ gerginliği `carry_free_ratio` (0,97) üstündeyse ceza yok (geri çekilmek fren olabilir; kilit teşhisi). Ağ bunu görür: aday +2 sütun ("taşıyorum", "bu aday cezalı bırakma"). Kural/veto değil: seçim serbest. Varyant `v6h_tasima`. |
| D56 | **Hedefinden dönen liderin cezası kat ettiği yolla orantılı (24 Aralık 2026, kullanıcı: "dene bakalım").** `v3_invest_frac` (0,3 × ziyaret ödülü × yatırım; 0 = kapalı); yatırım = 1 − (lider–hedef) / (çapa–hedef), çapa = ground, yoksa diğer drone'ların merkezi. Aynı gerginlik muafiyeti; aday +1 sütun. Risk (kullanıcı sorusu): lider olmaktan çekinme → ölçülecek (lider sayısı, karar sayısı, başarı). Varyant `v6h_yatirim`. |
| D57 | **Eğitimde tam menzil payı (24 Aralık 2026, tez testi; kullanıcı: "önce 2 saatlik iki kıyaslanabilir koşuyla test et").** `PilotConfig.reach_full_share`: eğitim bölümlerinin bu payı müfredat seviyesinden bağımsız tam menzilde koşar, müfredat ilerlemesine sayılmaz. Tez: yakın menzilde öğrenilen iyimser değer tam menzile taşınıyor. Koşular `tez_kontrol` (0) / `tez_tam15` (0,15). |
| D58 | **Adayda "en gergin bağım" bilgisi (24 Aralık 2026, kullanıcı onayı).** `AgentConfig.cand_tension`: tek sütun = gerginlik × (−kosinüs); gerginlik = clip((bağ/eşik − 0,7)/0,3, 0, 1), bağ gevşekken sütun 0 (boş veri taşımaz). +1 = aday bağı uzatıyor, −1 = kısaltıyor. Yalnızca bilgi. Gerekçe: kopmaların ~%40'ından hemen önce gergin drone bağın ters/yan yönüne lider oluyor (Vaka E). |
| D59 | **Risk olayı kalan adıma da bağlı (24 Aralık 2026, kullanıcı onayı).** `event_risk_steps` (4): (eşik − bağ)/hız ≤ 4 adım ise karar anı (oran koşuluna ek); `event_risk_repeat` 10 → 2. Gerekçe: 0,9 oranı eşik 50'de 1, eşik 100'de 2 adım bırakıyordu; kopan bağdaki Free drone'ların 5/8'ine karar anı gelmemişti (Vaka F). "Ne zaman sorulur"u değiştirir, "ne yapılır"ı değil. Varyantlar `v6g_bag` (v6g_bilgi + D58 + D59), `v6h_bag`. |
| D60 | **Sıfırdan, temsili kümeyle eğitim ve ayrık test hattı (24 Aralık 2026, kullanıcı: "sıfırdan eğitim başlat, sonra test koşusu; hepsi görülmemiş ortamlardan").** Küme `temsil` (26 koşul; ground × eşik 50/100/200 × drone 2/3/5 hücrelerinin tümü, 5 drone iki kez, 500'den iki kontrol). Kollar: `s_sade` (v6f + D53 çapaya dön), `s_tam` (+ D49, D52, D54, D58, D59). Kişiye yazılan cezalar (D55, D56) yok: ödül ortak. Eğitim / doğrulama / seçim / test haritaları ana tohum 71001 / 71002 / 71003 / 71004: eskilerle ve birbirleriyle ortak harita yok (1.000 yeni harita denetlendi). Testte her ortam ayrı haritalar kullanır; tabloda harita kümeli %95 aralık. Model seçimi yalnızca seçim haritalarında; test bir kez (`tools/egitim_sonrasi.py`). |
| D61 | **Eğitim payının zayıf koşullara kaydırılması + öğrenme adımı kolu (24 Aralık 2026, kullanıcı onayı).** `sifir_s_sade` 20.000. bölümde durduruldu (sürdürülebilir). `sifir_s_tam` 20.000 yedeğinden iki kol: `sifir_s_tam` (focus 0,5, lr 3e-4) ve `sifir_s_tam_lr3` (focus 0,5, lr 1e-4); ikisi de lr_end 3e-5, 4'er işçi. Focus ağırlığında ground yok koşullarının menzili 1,0 sayılır (menzil müfredatı yalnız ground'lu hedefleri etkiler; önceki ağırlık bu koşullara yanlış pay veriyordu). Ödül, gözlem, eylem aynı; yalnız eğitim dağılımı ve adım boyu değişir. Gerekçe: 8.000–20.000 arasında toplam başarı %65 civarında sabit, alt gruplar kayıttan kayıta ±25 puan sallanıyor (ör. ground yok 5 drone 10 hedef, 24 harita: 16.000'de 44/48, 20.000'de 31/48). Eşit koşullu `s_sade`–`s_tam` karşılaştırması 20.000'e kadardır. 28.000'de iki kol karşılaştırılır. |
| D62 | **"Kopma geç gelmesin": tehlike bölgesinde germe cezası (24 Aralık 2026, kullanıcı).** Ağın en gergin gerekli bağı eşiğin %90'ını aştıktan sonra uzadığı her adımda ORTAK, iadesiz ceza (kopma bileşeni): 0,5 × ziyaret ödülü × uzama / 0,10; %90'dan kopmaya kadar toplam yarım ziyaret ödülü, kaç adımda gerilirse gerilsin. D34 gerginlik potansiyeli kalır (o iade ediyordu). Bağı geren drone bir sonraki adımda yeniden karar anı alır, gerdiği sürece her adım. Kural/veto yok, kişiye ceza yok (kullanıcı: tek model, ortak ödül). Varyant `s_tam_gerg`; kol `runs/sifir_s_tam_gerg` (20.000 yedeğinden, focus 0,5, 3 işçi). Testler `V6Stretch` (3). |
| D63 | 25 Ara 2026 | Karar değiştirme bedeli kişiye değil bütün ekibe yazılır (`switch_shared`). Kullanıcı kararı: "drone'a yazılmasın, tüm ekip yesin". Değişim bileşeni ayrı kalır. İlk kez `v7_pkt` kolunda. |
| D64 | 25 Ara 2026 | Kopma bileşeninde Huber eşiği 1 → 10 (`disc_huber_delta`). Ödül değişmez. Gerekçe: ağın kopma tahmini kopmaya 10 adım kala −0,85, gerçekleşen −7,2 (ölçek raporu); sıkışma tahmini, kanıt değil. |
| D65 | 25 Ara 2026 | Hafıza kuralı "oranlı": grup kotası yarı eşit taban + yarı üretim payı; grubun yarısı en son gelenler, yarısı rezervuar. Gerekçe: eski kuralda zor koşulların öğrenme payı odaktan bağımsız sabit %3,85/koşul. |
| — | 25 Ara 2026 | Düzen: ayar koruması, kod koruması, koşu defteri, ön kayıt (`docs/ON_KAYIT_v7_pilot.md`), mühürlü haritalar 72003/72004. D62 hiç koşmadı (düzeltme, bkz. belge 2). |

### 2. Modüller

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

### 3. Ölçümle belirlenen parametreler

- **Bütçe katsayısı β ve global güncelleme (D21, D23):** İlk çalıştırmada kalibrasyon yapılır.
  - En ağır ortamda (duvarlı-rüzgârlı, çoklu ziyaret, ground var, eşik 200), her (drone, hedef) çifti için 1500 adım koşulur. Adım başına süre (yerel öğrenme dahil) ve global güncelleme süresi ölçülür.
  - β, Σ_c max(1000, β·tipik_sınır_c) × adım_süresi_c = 3 sa × %80 × işçi sayısı denklemini sağlayacak şekilde ikiye bölmeyle bulunur. Global güncelleme sayısı sürenin %20'sine sığacak şekilde seçilir.
  - **Kalibrasyon bilgisayar boşken yapılmalıdır.** Başka bir eğitim çalışırken ölçülen süreler şişer; kalibrasyon bunu algılayıp durur.
  - Adım süresi (boş makine, 8 işçi): 2 drone × 1 hedefte ~2 ms, 20 drone × 100 hedefte ~29 ms.
  - Tipik sınırlar: 2880 koşulun ortalaması ~3.800 adım, en büyüğü ~13.200 adım (20 drone, 100 hedef, çoklu ziyaret).
- **Gerçek iterasyon süresi:** Bütçe adım cinsinden kesin olduğu için iterasyon süresi kararlıdır (~3 saat). Tek sapma kaynağı ilk bölümdür: kesilmediği için bütçeyi aşabilir.
- **Karar değiştirme maliyeti:** 10 adımlık süreye eşit (D24: −10 × 0,5 / L).
- **Ağ:** gözlem yolu H = 256, aday/puanlama yolu 128, küme kodlayıcıları 128, 2 kodlayıcı + 2 baş katmanı. Toplam **385.925 parametre**. Ayrıştırılmış ilk katman, 20 drone × 100 hedefte adım süresini 290 ms'den ~29 ms'ye indirdi (yerel güncelleme 32 geçişte bir).
- **Bellek:** Global öğrenme son 3 iterasyonun geçişlerini RAM'de tutar: 2880 koşul × 3 × en fazla 600 ≈ 5,2 milyon ham durum. Tahmini ~4–5 GB.

### 4. Tekrarlanabilirlik (makalede yazılacak)

**Birebir tekrarlanan:**

1. **Her bölüm.** Simülasyon deterministiktir. Dünya (bölüm + indeks + ana tohum) ve karar değişikliği kaydı ile her bölüm birebir yeniden oynatılır (`tools/replay.py`; test: `RecordAndReplay`). Benchmark'taki her bölüm de aynıdır: aynı model, aynı dünya, ε = 0.
2. **Eğitimin tamamı, aynı yazılım ve donanımda.** Bütçe `config.json`'dadır; iterasyon planı yalnızca config'ten türetilir. Her koşul işi kendi tohumuyla çalışır. Global öğrenme örneklemi tohumludur ve sonuçlar gönderim sırasıyla birleştirilir. Torch deterministik modda, sabit iş parçacığı sayısıyla (işçilerde 1, global aşamada 4) çalışır. İşçi sayısı sonucu değiştirmez. Doğrulama (8 Aralık): aynı küçük eğitim 4 ve 2 işçiyle iki kez koşuldu; iki iterasyonun ağırlık özetleri (SHA-256) birebir aynı çıktı. Her iterasyonun ağırlık özeti `state.json`'da (`weights_sha256`) ve `iter_XXXX/global.json`'da durur.
3. **Kesinti.** Ctrl+C sonrası devam, kesintisiz koşuyla aynı sonucu verir. Koşul işleri bağımsızdır; global aşama `latest.pt`'den yeniden başlar.

**Birebir tekrarlanmayabilen (makalede belirtilmeli):**

- **Farklı işlemci veya kütüphane sürümü.** Kayan nokta işlemlerinin sırası ve SIMD yolları farklı olabilir; ağırlıklar bitler düzeyinde ayrışabilir. Sonuçlar istatistiksel olarak aynı kalmalıdır, ama bitler aynı olmayabilir. Bu yüzden her koşu kod commit'ini, Python, torch ve numpy sürümlerini ve makineyi `state.json`'a yazar.
- **Kalibrasyon.** Bütçe katsayısı β ilk çalıştırmada makinenin hızına göre ölçülür. Başka bir makinede aynı deneyi tekrarlamak için `config.json` kopyalanmalı veya `--budget-scale <β> --global-updates <G>` verilmelidir (değerler `config.json`'da). Bu durumda kalibrasyon yapılmaz. Zaman sınırları ve koşul bütçeleri makineden bağımsızdır; yalnızca dünya ve koşuldan hesaplanır.
- **Tohumlar arası fark.** Farklı tohumlar farklı ağırlıklar üretir; bu beklenen bir durumdur. Raporlanan sonuç, 3 tohumun ortalaması ± standart sapmasıdır (`tablolar.py` "Tohumlar arası" tablosu).

**Önerilen makale cümlesi:** "Eğitim bütçesi adım cinsinden sabitlenmiştir. Aynı yapılandırma dosyası ve yazılım ortamıyla eğitim bitler düzeyinde tekrarlanabilir; her bölüm ayrıca kayıtlı karar dizisinden birebir yeniden oynatılabilir. Sonuçlar üç bağımsız eğitim tohumunun ortalaması ve standart sapması olarak verilmiştir."

### 5. Zaman sınırı ve eğitim bütçesi: mantık ve adalet (D22, D23)

#### 5.1 Sorun: ortak sınır adil değil

Tek bir sınır (önceki taslakta 12.000 adım) görevlerin büyüklüğünü hesaba katmaz:

- **1 hedefli görev** ~100 adımda biter. 12.000 adımlık sınırla başarısız bir bölüm, görevin 100 katı süre boyunca adım cezası biriktirir (−0,002 × 12.000 = −24). Bu ceza ziyaret (+1) ve başarı (+5) ödüllerini yutar.
- **Erken kopma kaçış yoluna dönüşür.** Kopma cezası yalnızca −(2 + kalan + 5) olduğundan, ajan "erken kopmak beklemekten ucuz" sonucunu öğrenebilir.
- **"Zaman aşımı" koşula göre farklı şey ölçer.** Küçük görevde "100 kat sürede bitiremedi", büyük görevde "1,5 kat sürede bitiremedi" demektir.

#### 5.2 Kural: bölüme özgü sınır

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
5. **Ödül ölçeği tutarlıdır (D24).** Adım cezası sınıra bölünür (sınırın tamamı −0,5), ziyaret ödülü gereken ziyaret sayısına bölünür. **Kopma cezasına kalan sürenin adım cezası eklendi** (önceki taslak: −(2 + kalan ziyaret + 5 + 0,002 × kalan adım). Kopmak, zaman aşımına kadar beklemekten hiçbir durumda ucuz değildir (test: `test_disconnect_never_cheaper_than_waiting`).
6. **Sınıra ulaşmak terminaldir.** Ajan "geçen süre / sınır" oranını gözleminde görür; sınır görevin gerçek sonudur (ölçüm ile eğitim tutarlı). Eğitim bütçesi kesmesi ise yapaydır ve terminal değildir (§5.4).

#### 5.3 κ = 2,5 nasıl seçildi (ölçüm, 8 Aralık 2026)

Bağlantı-korumalı taban algoritma geniş bir sınırla (10 × referans) koşuldu ve başarılı bölümlerin `adım / referans` oranına bakıldı:

| Ölçüm | Bölüm | Başarılı | Oran (ortanca / %95 / %99 / en büyük) |
|---|---|---|---|
| Eşik 100 ve 500 · 2 ve 5 drone · 5/20/100 hedef · iki ortam · tek/çoklu · ground yok/var · 4 dünya | 164 | 152 | 0,70 / 1,01 / 1,23 / 1,32 |
| Eşik 50 · 2 ve 5 drone · 5/20 hedef · aynı diğer boyutlar | 128 | 47 | 0,96 / 1,46 / 1,55 / **1,60** |

- **Oran çoğu zaman 1'in altında.** Birden çok drone işi bölüşüyor. Eşik küçüldükçe sürü birlikte hareket etmek zorunda kalıyor ve oran 1'e yaklaşıyor.
- **Seçim: κ = 1,60 × 1,5 ≈ 2,5.** Başarılı bölümlerin en kötüsüne %50 pay eklendi. Öğrenen ajanın referans algoritmadan daha yavaş başlayabileceği hesaba katıldı. +200 adım sabit pay sürü kurulumu ve ilk relay yerleşimi içindir.
- **Kilitlenmeler sınırdan bağımsız.** Zaman aşımına düşen taban bölümler (eşik 50'de 78/128) 10 × referansta bile bitmedi. Bunlar yavaşlık değil kilitlenmedir; sınırın değeri bu sonucu değiştirmez.
- **Düzeltme (9 Aralık incelemesi):** Bu kilitlenmeler problemin doğası **değildir**; taban algoritmadaki bir hatadır (§6, madde 8). κ ölçümü yalnızca başarılı bölümlerden yapıldığı için bu hatadan etkilenmez.

#### 5.4 Eğitim bütçesi: görev süresiyle ölçekli (D23)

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
- **β.** Önce kalibrasyonla tahmin edilir. **İterasyon 0 bitince gerçek süresine göre bir kez düzeltilir** (β₁ = β₀ × hedef süre / gerçek süre; global güncelleme sayısı da ölçülen güncelleme süresine göre). İki değer de `config.json`'a yazılır (`budget_scale_first`, `budget_scale`, `rebalance`). Sonra değişmez; tekrarlanabilirlik korunur (D21). Gerekçe: ön kalibrasyon gerçek süreyi ~2,2 kat düşük tahmin ediyordu (ε, yerel öğrenmenin ısınması, eşik 50'deki çok sayıda kısa bölüm, kesilmeyen ilk bölüm).
- **Veri dengesi.** Global öğrenme zaten koşul-dengelidir: önce koşul eşit olasılıkla, sonra o koşulun bir geçişi seçilir. Büyük görevlerin daha çok adım alması global modelde ağırlık farkı yaratmaz; yalnızca o koşulların verisini zenginleştirir.

#### 5.5 Benchmark'ta

- Benchmark'ta bütçe kesmesi yoktur; her bölüm başarı, kopma ya da bölüme özgü zaman sınırıyla biter.
- Tablolar her koşul için ortalama sınırı ("Sınır (adım, ort.)") ve sürenin ne kadarının kullanıldığını ("Sürenin kullanılan %") gösterir.
- Protokol bölümü kuralı (κ, pay, tavan) yazar. `benchmark.json` kuralı kilitler; farklı kuralla üretilmiş sonuçlar aynı klasöre karışmaz.



---

# Bölüm C — Eğitim soy ağacı

> Asıl: `docs/EGITIM_SOYAGACI.md`. Aynen korundu.


_19 Aralık 2026. Amaç: makalede "önceden eğitilmiş model" deyip geçmemek. Son modelin her ağırlığı, hangi verilerle, hangi kodla ve ne kadar hesapla öğrenildi; burada kayıtlı ve dosya özetleriyle (SHA-256) doğrulanabilir._

### Özet

| Aşama | Koşu | Kod | Ne öğrendi | Hesap |
|---|---|---|---|---|
| A: müfredatlı ön eğitim | `runs/mufredat_v3` | D30 + D31 + D32 | 1280 koşulun ilk 477'si (yalnızca **tek ziyaret**, hedef 1–10), kolaydan zora | 348.000 bölüm, 11.294.513 güncelleme, 42,8 saat |
| Geçiş | — | D34 (`widen_learner`) | İşlevi koruyan genişletme: gözleme 3 zincir özniteliği, ilk katmanda **sıfır** ağırlıkla | 0 |
| B: bütçeli sürekli eğitim | `runs/v4_40saat` | D34 | 1280 koşulun **tamamı** (çoklu ziyaret ilk kez burada), yeni dünyalar | 38 saat eğitim |
| Test | `runs/v4_40saat/test.csv` | D34 | Öğrenme yok, ε = 0, **bench** dünyaları | 2 saat |

Makalede önerilen ifade: *"Two-stage training: a curriculum pre-training stage (A, 42.8 h, 348k episodes on 477 single-visit conditions) followed by a budgeted continual-training stage (B, 38 h, all 1280 conditions, previously unseen training maps). The network was expanded between stages with a function-preserving (Net2Net-style) zero initialisation of three new input features. All results are reported on held-out benchmark maps with ε = 0."* Toplam eğitim hesabı A + B olarak raporlanır.

---

### Aşama A: `runs/mufredat_v3`

| | |
|---|---|
| Başlangıç | 17 Ara 2026 23:24, **rastgele başlatılmış** ağ (tohum `sha256("0|init")`) |
| Bitiş | 19 Ara 2026 18:33, kullanıcı durdurdu (Ctrl+C) |
| Taşınan dosya | `runs/mufredat_v3/model/latest.pt`, SHA-256 `6c86b00d9271a99dd32b97d7e99787dce8722b3a8307373be9059ac7969c5219` |
| Dosyanın kapsamı | 477. koşulun sonu (18:12). Durdurulan 478. koşulun yarım bölümleri (2.312 bölüm) bu dosyada **yok**; `bolumler.csv`'de görünürler |
| Kod | Formasyon hızı D30, ödül v3 D31, müfredat D32 (`experiments/mufredat.py`) |
| Yapılandırma | `runs/mufredat_v3/config.json`: ε 0,05 sabit; hedef son 50 bölümde ≥ %80; koşul başına en fazla 3000 bölüm ya da 30 dk; %25 tekrar; FIFO hafıza 300 bin; her 8 geçişe 1 güncelleme (batch 64); Double DQN, γ 0,9995, ayrıştırılmış 5 Q başı |
| Eğitim dünyaları | `build_world("train", bölüm_no, 3030)`: her bölüm yeni harita |
| Koşullar | Zorluk sırasında ilk 477: ziyaret = tek; hedef 1, 3, 5 (tüm drone sayıları) ve 10 (2 ve 3 drone tam, 5 drone 29/32 koşul); 4 ortam × ground var/yok × eşik 500/200/100/50 |
| Sonuç (eğitim içi) | 390/477 koşulda son 50 bölüm ≥ %80. Ulaşılamayan 87 koşulun 83'ü ground'lu ve eşik ≤ 200 |
| Unutma ölçümü | Geçilmiş koşulların tekrar bölümlerindeki başarı: aşama 0–49'da %97 → aşama 350–399'da %47; tüm tekrarlarda ortalama %64,9 (87.702 bölüm) |

**A'dan çıkan dersler** (B'nin gerekçesi):
1. FIFO hafızada, takılınan koşulun binlerce başarısız bölümü eski deneyimi siliyor (unutma).
2. "%80'e gelince geç" kuralı süreyi garanti etmiyor ve iyimser ölçüyor (koşul, eşiği ilk aştığı anda bırakılıyor).
3. Ground'lu dar menzilde DQN başarısız, ama görev çözülebilir: kural tabanlı çözücü aynı koşullarda %70–100 başarı alıyor (`sonuclar/fizibilite_mufredat.md`). Sorun öğrenmede, görevde değil.

### Geçiş: işlevi koruyan genişletme

- `algorithms/reinforcementagent.py: widen_learner`. Yeni 3 gözlem sütunu gözlem vektörünün **sonuna** eklenir; ilk katmanda bu sütunların ağırlıkları **0** olur. Online ağ, hedef ağ ve AdamW momentleri (yeni sütunlar için 0) taşınır; güncelleme sayacı korunur.
- Dayanak: Net2Net (Chen, Goodfellow, Shlens, ICLR 2016), işlevi koruyan ağ genişletme.
- **Doğrulama:** A modeli ve genişletilmiş model, 3 koşul × 3 an = 9 gerçek durumda karşılaştırıldı. Tüm aday Q değerlerinde en büyük fark **0** (birebir aynı); ayrıca `tests/test_d34.py: WidenTests`.
- Taşınmayan: A'nın replay hafızası (diske yazılmıyordu). B boş hafızayla başlar.

### Aşama B: `runs/v4_40saat` (D34)

Her değişiklik, A'da ölçülmüş bir soruna karşılık gelir. Hepsi `AgentConfig` alanıdır ve varsayılanları eski davranışı verir; bu yüzden ablasyonlarda tek tek kapatılabilir.

| Değişiklik | Sorun (A'daki kanıt) | Yöntem | Dayanak |
|---|---|---|---|
| Koşul grubu başına kotalı hafıza (`StratifiedReplay`) | Unutma: tekrar başarısı %97 → %47 | Grup = ziyaret × ground × eşik × drone × hedef (320 grup; ortam hariç, çünkü A'da dört ortam aynı başarıdaydı). Kota = kapasite / grup sayısı; grup içinde rezervuar örnekleme | Vitter 1985; Isele ve Cosgun, AAAI 2018; Rolnick ve ark., NeurIPS 2019 (CLEAR) |
| n-adımlı getiri (n = 5 SMDP parçası) | Röle olmanın getirisi çok sonra geliyor; tek adımlı hedef bu krediyi yavaş taşıyor | Aynı drone'un ardışık 5 geçişi: R = Σ Πγ^k·R, indirim = Πγ^k. Terminalde kuyruk kısalan getirilerle boşalır | Sutton 1988; Hessel ve ark., AAAI 2018 (Rainbow) |
| Gerginlik potansiyeli (λ = 1, eşik 0,8) | Model hedefe ilerlerken en gergin halkayı koparıyor (kopma) | Φ'ye −λ·max(0, darboğaz/eşik − 0,8) eklenir. 0,8: Slave'in takip mesafesi ve ground'lu hedeflerin inşa ölçüsü (her halka ≤ 0,8·eşik iken tüm hedefler ulaşılabilir, D19) | Ng, Harada, Russell, ICML 1999: potansiyel tabanlı şekillendirme optimal politikayı değiştirmez |
| Zincir öznitelikleri (drone başına 3) | Ground'lu dar menzilde ajan zincirin ne kadar gergin olduğunu doğrudan görmüyor | Minimum yayılan ağaç (MST) çapadan köklenir: çapaya derinlik, çapaya giden yoldaki en uzun halka / eşik, kendi üst halkam / eşik. Çapa: ground; ground yoksa MST merkezi. MST yolu minimax yoldur, yani "en sağlam bağlantı yolu" | — |
| Süre bütçeli program | A'da tek koşul 30 dk yakabiliyordu; kapı iyimser | (1) Tarama: her koşul 4 bölüm, kolaydan zora. (2) Odak: koşul ağırlığı w = 0,15 + 4·s(1−s), s = (son 20 bölümde başarı + 1)/(n + 2). Ne çözülmüş ne umutsuz koşullar en çok pay alır; 0,15 her koşulun tekrarını garanti eder | Florensa ve ark., ICML 2018 (GoalGAN: orta zorluk); Jiang ve ark., ICML 2021 (Prioritized Level Replay) |

Değişmeyenler: tek model, tek Q, ε 0,05 sabit, ödül v3 (D31), formasyon hızı (D30), Double DQN, ayrıştırılmış Q, Deep Sets, aday tabanlı eylem uzayı, roller ve hareket kuralları (D10).

**Dünyalar:**
- Eğitim: `build_world("train", bölüm_no, 4040)`. Kaynak 4040 daha önce hiçbir koşuda kullanılmadı (2026–2028 `ana_s*`, 3030 `mufredat_v3`). B'deki her harita yeni ve A'da görülmemiş.
- Test: `build_world("bench", p, 2026)`. Bench bölümü A'da da B'de de eğitimde hiç kullanılmadı; SHA-256 tohum uzayı ayrı (D5).

**Tekrarlanabilirlik:** Bölümler sabit tohumlarla oynanır, sonuçlar gönderim sırasıyla işlenir ve öğrenici deterministiktir (`torch.use_deterministic_algorithms`). Durma anı duvar saatine bağlıdır; `durum.json`'daki tur sayısı `--max-rounds` ile verilirse aynı eğitim birebir yeniden üretilir.

**Kayıtlar:**
- `soy.json`: başlangıç dosyası, SHA-256, kaynak koşunun yapılandırması ve durumu.
- `bolumler.csv`: her eğitim bölümü; `phase` = tarama/odak ve seçilme ağırlığı.
- `test.csv`, `sonuc.md`: test sonuçları.

### Aşama C: `runs/v5_kademeli` (D35)

**B'nin sonucu (bench, ε 0, 19 tur × 1280):** başarı %37,9, kopma %38,3, zaman aşımı %23,9. Eğitim başarısı 38 saat boyunca ~%49'da sabit kaldı. Aynı 477 koşulda B (%45), A'nın (%56) altında kaldı. Teşhis: (1) gerginlik potansiyeli, düşük eşikte zincir için gereken "eşiğe yakın durma"yı cezalandırdı (ground'suz eşik 50: %83 → %3); (2) ağırlıklı örnekleme koşul başına ~70 bölüm bıraktı.

**Başlangıç modelinin seçimi (ölçüme dayalı):** üç aday mevcut motorda, aynı bench dünyalarında (2 tur × 1280 koşul, ε 0) oynatıldı:

| Model | Bench başarı |
|---|---|
| `ana_s0/global/latest.pt` (3 tohumlu iteratif eğitim, tohum 0, 25 iterasyon) | **%43,1** |
| `v4_40saat` (aşama B) | %40,1 |
| `mufredat_v3/latest.pt` (aşama A) | %29,3 |

Seçilen: ana_s0. Not: ana_s0 eski ödülle (v3 öncesi) ve D30 sürü hızı öncesi motorla eğitildi; C'de ödül v3 ile ince ayar yapılır (Q ölçeği yeniden uyarlanır). Genişletme 242 → 245 (zincir öznitelikleri, sıfır ağırlık).

**Protokol:** gerginlik KAPALI (λ 0); n-step 5, zincir öznitelikleri, kotalı hafıza korunur. Kolaydan zora; önce 10 drone hariç 960 koşul, sonra 10 droneli 320 koşul. Her koşul 240 bölüm (aşama A'da %80'e ulaşan 390 koşulun %90'ı ≤240 bölüm; medyan 54). Son 50 aktif bölüm başarısı %35–%80 arası kalırsa +480 bölüm ek eğitim; sonuç `kademe.csv`'de dört sınıfla: bütçede ulaştı / ek eğitimle ulaştı / ek eğitime rağmen ulaşamadı / ulaşamadı (<%35). %25 tekrar (ulaşılmış koşullardan, bütçeye sayılmaz). Yeni dünyalar `train/5050`. Test: bench × 10 tur, `ana_final.pt` (10 drone öncesi) ve `final.pt`.

### Makalede dürüstçe söylenmesi gerekenler

1. **İki aşama aynı ağı paylaşıyor ama kodları farklı.** B'deki dört değişiklik A'da yoktu. B'nin sonucu "A + B" boru hattının sonucudur. Tek tek katkı ablasyonla ölçülmelidir (örneğin B'yi bir değişiklik kapalı olarak tekrar koşmak).
2. **Çoklu ziyaret B'de ilk kez görülüyor.** Tarama aşamasındaki ilk çoklu ziyaret bölümleri, A'dan aktarımın kabaca bir ölçüsüdür. Ancak bu bölümler oynanırken model öğrenmeye devam ediyor (saf sıfır-atış değil).
3. **Eğitim içi başarı ≠ test başarısı.** Raporlanacak sayı yalnızca `test.csv`'dir (bench, ε = 0).
4. **Tek tohum.** Varyans tohumlar arasında değil, bench dünyaları arasında (güven aralığı) raporlanır.
5. **Eşik 50 + ground koşulları** kural tabanlı çözücü için de zor (çoğu zaman aşımı); bu koşullardaki düşük başarı kısmen görevin süre sınırından kaynaklanıyor (`sonuclar/fizibilite_mufredat.md`).


---

# Bölüm D — Sonuçlar

## D.1 v4_40saat test sonucu

> Kopya; asıl `runs/v4_40saat/sonuc.md` yerinde duruyor.


_Bench dünyaları (eğitimde hiç görülmedi), ε = 0, öğrenme yok. 24320 bölüm, 19 tur (tur p: her koşul bench/p dünyasında bir kez)._

**Genel başarı: %37.9**

##### Ortam

| Ortam | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Koşul ≥%80 |
|---|---|---|---|---|---|
| Duvarlı, rüzgârlı | 6080 | 37.4 | 37.1 | 25.5 | 89/320 |
| Duvarlı, rüzgârsız | 6080 | 37.9 | 39.6 | 22.5 | 86/320 |
| Duvarsız, rüzgârlı | 6080 | 37.7 | 36.9 | 25.3 | 87/320 |
| Duvarsız, rüzgârsız | 6080 | 38.4 | 39.3 | 22.3 | 89/320 |

##### Ziyaret

| Ziyaret | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Koşul ≥%80 |
|---|---|---|---|---|---|
| coklu | 12160 | 35.1 | 44.8 | 20.2 | 162/640 |
| tek | 12160 | 40.6 | 31.7 | 27.6 | 189/640 |

##### Ground × eşik

| Ground / eşik | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Koşul ≥%80 |
|---|---|---|---|---|---|
| var / 50 | 3040 | 11.8 | 59.4 | 28.7 | 8/160 |
| var / 100 | 3040 | 15.3 | 52.6 | 32.1 | 12/160 |
| var / 200 | 3040 | 22.7 | 55.4 | 21.9 | 10/160 |
| var / 500 | 3040 | 85.5 | 5.3 | 9.2 | 124/160 |
| yok / 50 | 3040 | 5.6 | 37.3 | 57.1 | 0/160 |
| yok / 100 | 3040 | 21.3 | 55.0 | 23.7 | 10/160 |
| yok / 200 | 3040 | 49.4 | 33.6 | 17.0 | 40/160 |
| yok / 500 | 3040 | 91.2 | 7.4 | 1.4 | 147/160 |

##### Drone × hedef

| Drone / hedef | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Koşul ≥%80 |
|---|---|---|---|---|---|
| 2 / 1 | 1216 | 84.4 | 3.3 | 12.3 | 52/64 |
| 2 / 3 | 1216 | 58.3 | 23.9 | 17.8 | 24/64 |
| 2 / 5 | 1216 | 42.6 | 34.5 | 22.9 | 14/64 |
| 2 / 10 | 1216 | 22.5 | 45.1 | 32.5 | 5/64 |
| 2 / 20 | 1216 | 10.3 | 51.9 | 37.8 | 1/64 |
| 3 / 1 | 1216 | 69.4 | 7.7 | 22.9 | 30/64 |
| 3 / 3 | 1216 | 39.7 | 33.1 | 27.2 | 20/64 |
| 3 / 5 | 1216 | 30.6 | 47.9 | 21.5 | 16/64 |
| 3 / 10 | 1216 | 25.5 | 56.7 | 17.8 | 13/64 |
| 3 / 20 | 1216 | 20.2 | 63.9 | 15.9 | 11/64 |
| 5 / 1 | 1216 | 59.4 | 8.1 | 32.5 | 24/64 |
| 5 / 3 | 1216 | 38.7 | 32.9 | 28.5 | 19/64 |
| 5 / 5 | 1216 | 33.9 | 43.3 | 22.9 | 16/64 |
| 5 / 10 | 1216 | 27.2 | 57.6 | 15.2 | 16/64 |
| 5 / 20 | 1216 | 24.7 | 59.1 | 16.2 | 14/64 |
| 10 / 1 | 1216 | 54.4 | 9.7 | 35.9 | 23/64 |
| 10 / 3 | 1216 | 39.0 | 29.6 | 31.4 | 16/64 |
| 10 / 5 | 1216 | 31.9 | 41.2 | 26.9 | 16/64 |
| 10 / 10 | 1216 | 26.3 | 55.6 | 18.1 | 13/64 |
| 10 / 20 | 1216 | 18.2 | 59.9 | 22.0 | 8/64 |

##### Ziyaret × ground

| Ziyaret / ground | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Koşul ≥%80 |
|---|---|---|---|---|---|
| coklu / var | 6080 | 30.6 | 47.1 | 22.4 | 68/320 |
| coklu / yok | 6080 | 39.6 | 42.5 | 18.0 | 94/320 |
| tek / var | 6080 | 37.1 | 39.3 | 23.6 | 86/320 |
| tek / yok | 6080 | 44.2 | 24.1 | 31.6 | 103/320 |



## D.2 Müfredatta takılan 30 koşul: kural tabanlı çözücüyle karşılaştırma (18 Aralık 2026)

> Asıl: `sonuclar/fizibilite_mufredat.md`. Bu ölçüm yalnızca "görev çözülebilir mi" sorusu için yapıldı; kural tabanlı algoritma makale tablolarına girmez (belge 2, K9).


Yöntem: kural tabanlı connectivity_current ve greedy, aynı eğitim dünya üreticisi (train, 3030), koşul başına 30 dünya. Biri çözebiliyorsa koşul çözülebilir demektir. DQN sütunu: son 50 bölüm / en iyi oran.

```
duvarsiz_ruzgarsiz|tek|var|100|10|1        DQN %38/76 | current %100 {'all_goals_visited': 30} | greedy % 10 {'network_disconnected': 27, 'all_goals_visited': 3}
duvarli_ruzgarsiz|tek|var|100|10|1         DQN %46/68 | current %100 {'all_goals_visited': 30} | greedy % 10 {'network_disconnected': 27, 'all_goals_visited': 3}
duvarsiz_ruzgarli|tek|var|100|10|1         DQN %32/68 | current %100 {'all_goals_visited': 30} | greedy % 10 {'network_disconnected': 27, 'all_goals_visited': 3}
duvarli_ruzgarli|tek|var|100|10|1          DQN %16/58 | current %100 {'all_goals_visited': 30} | greedy % 10 {'network_disconnected': 27, 'all_goals_visited': 3}
duvarsiz_ruzgarsiz|tek|var|50|10|1         DQN %8/28 | current % 46 {'timeout': 16, 'all_goals_visited': 14} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarsiz|tek|var|50|10|1          DQN %6/26 | current % 43 {'timeout': 17, 'all_goals_visited': 13} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarli|tek|var|50|10|1          DQN %12/26 | current % 53 {'timeout': 14, 'all_goals_visited': 16} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarli|tek|var|50|10|1           DQN %10/24 | current % 50 {'timeout': 15, 'all_goals_visited': 15} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarsiz|tek|var|200|3|3         DQN %50/60 | current % 93 {'all_goals_visited': 28, 'timeout': 2} | greedy % 13 {'network_disconnected': 26, 'all_goals_visited': 4}
duvarli_ruzgarli|tek|var|200|5|3           DQN %62/78 | current % 96 {'all_goals_visited': 29, 'timeout': 1} | greedy % 10 {'network_disconnected': 27, 'all_goals_visited': 3}
duvarsiz_ruzgarsiz|tek|var|100|5|3         DQN %14/18 | current % 80 {'all_goals_visited': 24, 'timeout': 6} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarsiz|tek|var|100|5|3          DQN %6/14 | current % 73 {'all_goals_visited': 22, 'timeout': 8} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarli|tek|var|100|5|3          DQN %6/12 | current % 80 {'all_goals_visited': 24, 'timeout': 6} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarli|tek|var|100|5|3           DQN %0/12 | current % 70 {'all_goals_visited': 21, 'timeout': 9} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarsiz|tek|var|50|5|3          DQN %2/6 | current % 46 {'timeout': 16, 'all_goals_visited': 14} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarsiz|tek|var|50|5|3           DQN %0/6 | current % 40 {'timeout': 18, 'all_goals_visited': 12} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarli|tek|var|50|5|3           DQN %4/4 | current % 53 {'timeout': 14, 'all_goals_visited': 16} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarli|tek|var|50|5|3            DQN %0/6 | current % 43 {'timeout': 17, 'all_goals_visited': 13} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarsiz|tek|var|200|10|3        DQN %38/64 | current %100 {'all_goals_visited': 30} | greedy % 16 {'network_disconnected': 25, 'all_goals_visited': 5}
duvarli_ruzgarsiz|tek|var|200|10|3         DQN %44/54 | current %100 {'all_goals_visited': 30} | greedy % 16 {'network_disconnected': 25, 'all_goals_visited': 5}
duvarsiz_ruzgarli|tek|var|200|10|3         DQN %46/70 | current %100 {'all_goals_visited': 30} | greedy % 13 {'network_disconnected': 26, 'all_goals_visited': 4}
duvarli_ruzgarli|tek|var|200|10|3          DQN %42/58 | current %100 {'all_goals_visited': 30} | greedy % 13 {'network_disconnected': 26, 'all_goals_visited': 4}
duvarsiz_ruzgarsiz|tek|var|100|10|3        DQN %0/4 | current % 96 {'all_goals_visited': 29, 'timeout': 1} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarsiz|tek|var|100|10|3         DQN %4/6 | current % 80 {'all_goals_visited': 24, 'timeout': 6} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarli|tek|var|100|10|3         DQN %2/4 | current % 93 {'all_goals_visited': 28, 'timeout': 2} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarli|tek|var|100|10|3          DQN %0/4 | current % 83 {'all_goals_visited': 25, 'timeout': 5} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarsiz|tek|var|50|10|3         DQN %0/0 | current % 10 {'timeout': 27, 'all_goals_visited': 3} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarsiz|tek|var|50|10|3          DQN %0/0 | current %  6 {'timeout': 28, 'all_goals_visited': 2} | greedy %  0 {'network_disconnected': 30}
duvarsiz_ruzgarli|tek|var|50|10|3          DQN %0/2 | current % 13 {'timeout': 26, 'all_goals_visited': 4} | greedy %  0 {'network_disconnected': 30}
duvarli_ruzgarli|tek|var|50|10|3           DQN %0/0 | current %  6 {'timeout': 28, 'all_goals_visited': 2} | greedy %  0 {'network_disconnected': 30}
```

Greedy bağlantıyı gözetmediği için her bölümde kopuyor, ölçüt değil.


## D.3 `ana_s0` iterasyon 24 analizi (14 Aralık 2026) — özet

> Asıl: `sonuclar/seed0_iter24.md` (1369 satır tablo; arşiv zip'inde). Başlığı:

```
# Seed 0 · iterasyon 24 (son) · eğitim verisi, ε = 0.05

Toplam 7680 bölüm (1280 koşul × 6). Hücreler: başarı %. Ortam/ziyaret/eşik üzerinden ortalama (hücre başı 96 bölüm; ground ayrımlı tablolarda 48).

### Tümü: başarı %

| Drone \ Hedef | 1 | 3 | 5 | 10 | 20 |
|---|---|---|---|---|---|
| 2 | 98 | 93 | 89 | 55 | 32 |
| 3 | 81 | 72 | 60 | 43 | 22 |
| 5 | 72 | 60 | 51 | 37 | 18 |
| 10 | 65 | 53 | 45 | 24 | 18 |
```

**Bulgular** (7680 bölüm, ε 0,05, genel başarı %54,5 — eğitim haritalarında):

- **Donma:** bölümlerin %10'u (zaman aşımlarının %39'u) sıfır ziyaretle bitiyor. Ground varken %17, yokken %3. En kötü: ground + 5/10 drone (~%27), ground + eşik 50/100 (~%25). Donan koşulların %76'sı önceki iterasyonda da donmuştu.
- **Çırpınma:** başarısız bölümlerde drone-adım başına 0,5 karar değişimi (başarılılarda 0,145). Değişim cezası 5/L ≈ 0,003; bölüm başına −14'e birikiyor. Zaman aşımının toplam ödülü (−15) kopmadan (−9,3) kötü.
- **Ground + uzak hedef:** başarı, (ground'a en uzak hedef) / (drone × eşik) oranına bağlı. Oran < 0,25: %71. Oran 0,75–1,0: %20.
- **ε = 0 ölçümü** (ground, 3 drone, 10 hedef, eşik 100): zaman aşımlarında adımların %72–82'sinde kimse hareket etmiyor; tipik durum (Free, Slave, Slave).
- Diğer kayıtlı koşu raporları: `runs/ana_s*/ilerleme_tablosu.md`, `runs/ana_s*/iter_XXXX/ozet.md`, `runs/mufredat_v3/mufredat.md`.


---

# Bölüm E — Forklanan projenin README ve CHANGELOG'u

> Asıllar: `README.md` (10 Aralık 2026 hâli) ve `CHANGELOG.md`. README'deki deney bölümü v2.1 dönemini anlatır (2880 koşul); güncel durum §0.

## E.1 README


A modular simulation environment for autonomous flying ad hoc networks (FANETs) with pluggable routing algorithms and support for both simulated and real-world UAV hardware.

#### 🎯 Overview

This project provides a flexible simulation framework for studying heterogeneous UAV networks. It separates the core simulation engine from algorithm implementations, allowing easy development and testing of new routing strategies. The architecture supports both simulated environments and real drone hardware (DJI Tello, CoDrone).

#### ✨ Features

- **Modular Architecture**: Clean separation between core simulation engine, domain models, and algorithms
- **Pluggable Algorithms**: Easy to implement and test new routing algorithms
- **Multi-UAV Support**: Simulate heterogeneous networks with different drone types
- **Real Hardware Integration**: Support for DJI Tello and CoDrone drones
- **Graphical User Interface**: Interactive simulation visualization and control
- **Comprehensive Testing**: Unit tests for core functionality
- **Publication-Ready**: Cite in your research using provided CITATION files

#### 📁 Project Structure

```
├── simulation_core/        # Engine, walls, wind zones, shared world generator (worlds.py), API, registry
├── simulation_app/         # Domain entities, GUI, hardware integrations
├── algorithms/             # DQN agent (reinforcementagent.py, model.py), Greedy, Connectivity-aware
├── experiments/            # Condition grid, episode runner, recording, iterative trainer, statistics
├── tools/replay.py         # Replays any recorded episode exactly from its decision log
├── train.py                # Iterative global-DQN training (resumable)
├── benchmark.py            # Common-world benchmark over the full condition grid
├── tablolar.py             # Per-condition and combined result tables
├── tests/                  # Unit tests
└── docs/                   # MIMARI_V2.md (design decisions), KOD_DOKUMANTASYONU.md (code documentation)
```

#### 🔬 Experiments (architecture v2)

Full description: [docs/MIMARI_V2.md](docs/1_PROJE_VE_GECMIS.md) and [docs/KOD_DOKUMANTASYONU.md](docs/1_PROJE_VE_GECMIS.md).

```bash
python train.py --name ana_s0 --seed 0      # train (≤10 iterations per run; rerun the same command to continue)
python train.py --name ana_s1 --seed 1      # same experiment, other training seed (≥3 seeds for papers)
python train.py --name ana_s2 --seed 2
python benchmark.py --run runs/ana_s0 runs/ana_s1 runs/ana_s2 --out results/bench_ana   # unseen common worlds
python tablolar.py results/bench_ana        # rebuild tables
for s in 0 1 2; do python train.py --name ana_s$s --seed $s; done   # D26: 3 seeds x 25 iterations (~9 days)
python tools/tum_tablolar.py                # ALL tables (training per seed, seed summary, every benchmark) -> sonuclar/RAPOR.md
python tools/tum_tablolar.py --benchmark    # run the final test first (all seeds + Greedy, resumable), then all tables
python tools/replay.py --run runs/ana_s0 --iteration 12 \
    --condition duvarli_ruzgarli/ziyaret_coklu/ground_var/esik_200/drone_05/hedef_010 --episode 3
```

- One global DQN for all 2880 conditions (4 environments × single/multi visit × no ground/ground × thresholds 50/100/200/500 × 2/3/5/10/20 drones × 1–100 goals).
- Multi visit: every goal must be visited 3 times with a 100-step cooldown (step clock, deterministic). Ground: a fixed station at the swarm centre is part of the network; goals lie within 0.8 × drones × threshold of it.
- The network sees every goal and every drone individually (Deep Sets: shared MLP + mean/max pooling, no attention); every free goal is a leader candidate.
- Fair, per-episode time limit: ⌈2.5 × reference⌉ + 200 steps, where the reference is a single virtual drone's nearest-goal tour; identical for every algorithm in the same episode (MIMARI_V2 §5).
- Training budget per condition = β × its typical time limit (≈3 h per iteration); β and the global update count are measured once and frozen in `config.json`, so training is bit-reproducible on the same software/hardware (MIMARI_V2 §4).
- Every drone decides every step; "keep" is always available; changing a decision costs −0.02 (switch component).
- Reward components (decomposed Q heads), normalised by task size (V = required visits, L = episode limit): visit +1/V, success +1, step −0.5/L, switch = 10 steps of time, disconnect −(1 + remaining/V + 1 + 0.5·steps_left/L).
- Training and benchmark worlds come from disjoint seed spaces; within each, all conditions and algorithms share the same worlds (prefix design), verified with SHA-256 fingerprints.

#### 🚀 Installation

##### Prerequisites

- Python 3.11 or higher
- pip or conda package manager

##### Basic Installation

```bash
# Clone the repository
git clone https://github.com/ErcanErkalkan/Simulation.git
cd Simulation

# Install in development mode
pip install -e .
```

##### With Optional Hardware Support

```bash
# With CoDrone support
pip install -e ".[codrone]"

# With DJI Tello support
pip install -e ".[tello]"

# With all optional dependencies
pip install -e ".[codrone,tello]"
```

#### 📖 Usage

##### Running the Graphical User Interface

```bash
# Method 1: Direct execution
python ground_main.py

# Method 2: Using installed command (after pip install -e .)
simulation-ui
```

##### Running Simulations Programmatically

```python
from simulation_core import SimulationEngine, SimulationConfig, AlgorithmRegistry
from algorithms import GreedyAlgorithm

# Create configuration
config = SimulationConfig(
    area_width=1000,
    area_height=1000,
    num_uavs=5,
    num_goals=10,
    uav_speed=2.0
)

# Initialize engine and register algorithm
registry = AlgorithmRegistry()
registry.register("greedy", GreedyAlgorithm)

engine = SimulationEngine(config, algorithm="greedy")

# Run simulation
for step in range(100):
    engine.step()
    print(f"Step {step}: {engine.get_statistics()}")
```

##### Running Tests

```bash
# Run all tests
python -m unittest -v

# Run specific test module
python -m unittest tests.test_simulation -v

# Run with pytest (if installed)
pytest tests/ -v
```

#### 🎮 UI Controls

- **Condition & world panel**: choose environment, visit mode, ground, threshold, drone and goal counts, train/benchmark world and index; "Dünyayı Yükle" loads it with the same generator used by training and benchmark.
- **Modeli İzle**: runs the latest global model of a training run (`runs/<name>`) on the loaded world with ε = 0.
- **Yapay Zeka Eğit**: starts `train.py --name <name>` as a subprocess (same code as the terminal); the stop button interrupts it safely.
- **Algorithm Selection**, **Speed**, **Threshold**, **Hardware Mode** (Tello / CoDrone) as before.

#### 🧪 Testing

The project includes comprehensive unit tests covering:

- Core simulation engine functionality
- Algorithm implementations
- Domain entity operations
- Configuration management

Run tests with:

```bash
python -m unittest discover -s tests -t . -v
```

#### 📚 Extending the Framework

##### Creating a Custom Algorithm

1. Create a new file in `user_algorithms/`:

```python
from simulation_core import SimulationAlgorithm, AlgorithmPlan

class MyCustomAlgorithm(SimulationAlgorithm):
    """Custom routing algorithm."""
    
    def get_plan(self, context):
        """Generate allocation plan for current simulation state."""
        # Implement your algorithm logic here
        plan = AlgorithmPlan()
        # ... populate plan ...
        return plan
```

2. Register and use it in the simulation

3. See `user_algorithms/example_user_algorithm.py` for a complete example

#### 📰 Citation

If you use this simulation framework in your research, please cite:

```bibtex
@article{erkalkan2024returnvisit,
  title   = {Addressing the Return Visit Challenge in Autonomous Flying Ad Hoc Networks Linked to a Central Station},
  author  = {Erkalkan, Ercan and Topuz, Vedat and Buldu, Ali},
  journal = {Sensors},
  volume  = {24},
  number  = {23},
  pages   = {7859},
  year    = {2024},
  doi     = {10.3390/s24237859}
}
```

#### 📋 Requirements

##### Core Dependencies
- numpy >= 1.26
- scipy >= 1.11

##### Optional Dependencies
- codrone-edu >= 2.0 (for CoDrone hardware support)
- djitellopy >= 2.5.0 and opencv-python >= 4.8.0 (for DJI Tello support)

See `requirements.txt` for full dependency list.

#### 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

#### 🤝 Contributing

Contributions are welcome! To contribute:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

#### 👨‍💼 Author

**Ercan Erkalkan**

- GitHub: [@ErcanErkalkan](https://github.com/ErcanErkalkan)
- Research: Autonomous Flying Networks, UAV Routing

#### 📚 Related Publications

- Erkalkan, E., Topuz, V., & Buldu, A. (2024). "Addressing the Return Visit Challenge in Autonomous Flying Ad Hoc Networks Linked to a Central Station." *Sensors*, 24(23), 7859.

#### 🙏 Acknowledgments

This research was conducted as part of PhD studies in Computer Engineering at [University Name].

#### 📞 Support

For questions, issues, or suggestions:
- Open an issue on GitHub
- Contact the author directly

---

**Last Updated**: 2026-05-03
**Version**: 0.1.0


## E.2 CHANGELOG


All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

#### [0.1.0] - 2026-05-03

##### Added

- Initial public release of the Heterogeneous Network Simulation framework
- Core simulation engine for autonomous flying ad hoc networks (FANETs)
- Modular architecture separating core engine from algorithm implementations
- Algorithm API for implementing custom routing algorithms
- Built-in routing algorithms:
  - Greedy algorithm
  - Current algorithm
- Graphical user interface (GUI) for simulation control and visualization
- Support for real UAV hardware:
  - DJI Tello drone integration via djitellopy
  - CoDrone support via codrone-edu package
- Domain models for:
  - UAVs with position and velocity tracking
  - Goals and goal assignments
  - Ground stations
  - Network topology representation
- Comprehensive unit tests
- Example user algorithm implementation
- Documentation with installation and usage instructions
- Citation files (CITATION.cff and CITATION.bib) for academic references
- Requirements management with optional dependencies for hardware support

##### Features

- Simulation of heterogeneous UAV networks with configurable parameters
- Real-time or accelerated simulation execution
- Pluggable algorithm framework for easy algorithm development and testing
- Visualization of UAV positions, goals, and network connections
- Support for multiple drone types in the same simulation
- Hardware abstraction layer for swappable drone implementations
- Configuration management system
- Algorithm registry for dynamic algorithm loading
- Comprehensive logging capabilities

##### Dependencies

- Python 3.11+
- numpy >= 1.26
- scipy >= 1.11
- Optional: codrone-edu >= 2.0 (for CoDrone support)
- Optional: djitellopy >= 2.5.0, opencv-python >= 4.8.0 (for DJI Tello support)

##### Documentation

- Complete README with installation, usage, and extension instructions
- Inline code documentation
- Example user algorithm
- API documentation in module docstrings
- Related publication: Erkalkan, E., Topuz, V., & Buldu, A. (2024). "Addressing the Return Visit Challenge in Autonomous Flying Ad Hoc Networks Linked to a Central Station." *Sensors*, 24(23), 7859.

##### Project Structure

- `simulation_core/`: Core simulation engine and APIs
- `simulation_app/`: Application layer with UI and hardware integration
- `algorithms/`: Built-in routing algorithms
- `user_algorithms/`: User-defined algorithms
- `tests/`: Unit tests
- `CITATION.cff`: Citation metadata in CFF format
- `CITATION.bib`: Citation in BibTeX format
- `pyproject.toml`: Project metadata and dependencies
- `requirements.txt`: Python dependencies

---

#### Version History Notes

##### Release Criteria for Future Versions

- Comprehensive test coverage (>80%)
- Updated documentation
- Backward compatibility notes in changelog
- Semantic versioning compliance

##### Future Directions

Planned enhancements may include:

- GUI improvements and enhanced visualization
- Additional algorithm implementations
- Performance optimization
- Extended hardware support for other drone types
- Distributed simulation capabilities
- Advanced statistical analysis tools

