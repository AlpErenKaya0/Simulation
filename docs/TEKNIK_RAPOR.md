# Teknik Rapor — Bağlantı Korumalı Çok-İHA Hedef Ziyareti için Olay Tabanlı, Parametre Paylaşımlı DQN

> **Bu belgenin amacı:** Makaleyi yazacak kişiye ya da yapay zekaya sistemin TAM ve DOĞRU tanımını vermek.
> Belgedeki her sayı, her formül ve her tasarım kararı kaynak koddan okunmuştur (commit `83a6ff9`, dal `stoch_barriers_environments`).
> Köşeli parantez içindeki `dosya:satır` referansları kaynağı gösterir.
> **Kural:** Bu belgede olmayan bir özelliği (ör. dikkat mekanizması, PER, dueling ağ, iletişim kanalı, yönlü rüzgâr) makalede İDDİA ETME.
> Bölüm 12, makalede söylenebilecek ve söylenmemesi gereken şeyleri listeler.

---

## 0. Tek paragraflık özet

Bir grup İHA (drone), 2B bir alanda dağılmış hedeflerin hepsini ziyaret etmeye çalışır. Bu sırada İHA'lar (ve varsa yer istasyonu) arasındaki haberleşme grafı hiçbir zaman kopmamalıdır. Bir kenar, iki düğüm arasındaki Öklid mesafesi `comm_thr = 200 px` değerini aşmıyorsa vardır.

Her İHA dört rolden birindedir: **Free** (beklemede), **Leader** (bir hedefe gidiyor), **Slave** (bir lideri takip ediyor), **Relay** (lider ile ağ arasında aracı noktada duruyor).

Rolleri, tüm İHA'ların paylaştığı **tek bir derin Q-ağı** seçer. Ağ, her İHA için **ben-merkezli (egosentrik) bir gözlem** ile **değişken sayıda aday eylemi** ayrı ayrı puanlar. Bu yapı sayesinde aynı ağ, İHA ve hedef sayısı değişse de yeniden eğitim gerektirmeden çalışır.

Kararlar her adımda değil, **olaylar** tetiklendiğinde alınır. Öğrenme **yarı-Markov (SMDP)** yapısındadır; hedef değerde `γ^k` indirimi kullanılır. Algoritma **Double DQN**'dir; hedef ağ Polyak ortalamasıyla güncellenir, kayıp Huber, optimizer AdamW'dir. Eğitim bir **müfredat** (curriculum) ile yapılır.

Ortamda iki tür gözlemlenmeyen bozucu vardır:
- **Duvarlar:** hareketi engelleyen doğru parçaları. Drone duvara çarpınca duvar boyunca kayar.
- **"Rüzgâr" bölgeleri:** içinde hızın yarıya düştüğü daireler.

İkisi de ajana **verilmez**. Ajan bunları yalnızca kendi gerçekleşen hareket vektöründen dolaylı olarak hisseder. Her ortam kombinasyonu için ayrı bir model eğitilmiştir.

---

## 1. Kod haritası

| Dosya | Görev |
|---|---|
| `algorithms/reinforcementagent.py` | Sabitler, ödül fonksiyonu, graf yardımcıları, `WorldView` (gözlem + aday üretimi + sanal rol uygulama), `CandidateQNet` (ağ), replay tamponu, `SharedAgent` (eylem seçimi + eğitim + kayıt) |
| `algorithms/model.py` | `DroneDQNAlgorithm`: motor ile ajan arasındaki köprü (karar zamanlaması, SMDP geçiş biriktirme, terminal kontrolü, dinamik relay güncelleme). Ortam varyantı sınıfları ve kontrol noktası yolları |
| `simulation_core/engine.py` | Simülasyon motoru: adım döngüsü, plan uygulama, hareket, duvar kayması, rüzgâr yavaşlatması |
| `simulation_core/walls.py` | Duvar geometrisi, üretimi ve kayma (slide) hareketi |
| `simulation_core/slow_zones.py` | Yavaşlatma ("rüzgâr") bölgeleri |
| `simulation_core/topology.py` | Bağlı bileşenler (scipy `connected_components`) |
| `simulation_app/domain/uav.py` | İHA hareket primitifleri (`get_next_position`, hedefe varış) |
| `train_headless.py` | GUI'siz eğitim, müfredat, periyodik değerlendirme, en iyi model seçimi |
| `benchmark.py` | Bilimsel değerlendirme (ortak dünya, eşleştirilmiş istatistik, tablolar) |
| `algorithms/greedy.py`, `algorithms/current.py` | Karşılaştırma algoritmaları |

---

## 2. Problem ve ortam

### 2.1 Alan ve varlıklar
- **Tuval:** 960 × 760 px [`train_headless.py:CANVAS_W/H`].
- **Haberleşme eşiği:** `comm_thr = 200 px`.
- **İHA hızı:** `uav_speed = 5 px/adım` (nominal).
- **Yer istasyonu (ground):** isteğe bağlı, sabit bir düğüm. Haberleşme grafına dahildir ama hareket etmez.
- **Hedefler:** sabit noktalar. Durumları `Free`, `Assigned` ya da `Visited` olabilir.
- **Görev modu:** `single_visit`. Her hedefi bir kez ziyaret etmek yeterlidir.

### 2.2 Haberleşme grafı ve kopma
- **Düğümler:** tüm İHA'lar ve (varsa) yer istasyonu.
- **Kenar:** `‖p_i − p_j‖ ≤ comm_thr`.
- **Kopma (terminal):** grafın birden fazla bağlı bileşeni varsa. Bileşenler `find_connected_components(..., threshold_ratio=1.0)` ile bulunur [`model.py:finish_step`].
- **Darboğaz oranı:** `b = (MST'nin en uzun kenarı) / comm_thr` [`reinforcementagent.py:bottleneck_edge`, Prim algoritması]. Graf ancak ve ancak `b ≤ 1` ise bağlıdır.
  - `b > 0.9` "alarm" (riskli) bölgesi sayılır (`MARGIN_ALARM_RATIO = 0.9`).

### 2.3 Hareket kuralları (motor; ajan bu fiziği doğrudan kontrol etmez, yalnızca rol atar)
Her adımda her İHA sırayla hareket eder [`engine.py:_advance_uavs`]:
- **Leader:** atanmış hedefe düz çizgide `speed` kadar ilerler. Kalan mesafe `≤ speed` ise tam hedef noktasına "yapışır".
  - Hedefe varınca hedef `Visited` olur, liderin hedefi boşalır ve lider `Free` olur.
  - Liderin ekibi (slave ve relay listesi) dağıtılır; ekip üyeleri de `Free` olur [`uav.py:move_to_target`, `delete_my_slave_list`].
- **Slave:** yalnızca lidere uzaklığı `> 0.8 · comm_thr` ise lidere doğru ilerler, aksi halde bekler.
- **Relay:** kendi relay noktasına ilerler.
  - Relay noktası = lider ile, liderin ekibi dışındaki en yakın ağ düğümünün **orta noktası** [`compute_relay_point`].
  - Takipçisi olmayan relay'lerin noktası **her adımda** yeniden hesaplanır. Nokta 10 px'ten fazla kaydıysa güncellenir (`DYNAMIC_RELAY = True`, `RELAY_UPDATE_MIN_SHIFT = 10.0`) [`model.py:_dynamic_relay_updates`].
- **Free:** hareket etmez.
- `Ground_Leader` motor durumu, ajan tarafında `Leader` olarak normalize edilir [`normalize_role`].

### 2.4 Duvarlar (gözlemlenmeyen engel) [`walls.py`]
- **Sayı ve uzunluk:** bölüm başına `U{2..4}` adet doğru parçası; uzunluk `U[80, 250] px`, yön `U[0, π)`.
  - Tamamen tuvalin içinde olmalıdır.
  - Tüm drone, hedef ve yer istasyonu noktalarına en az 25 px uzakta olmalıdır (`clearance`).
- **Çarpışma:** bir adımın hareket doğru parçası bir duvarı keserse ya da ona değerse, normal hareket yerine **kayma** uygulanır.
  - Hareket vektörü `m`, duvar yönü `w` üzerine izdüşürülür: `t = (m·w)/‖w‖²`, yeni konum `start + t·w`.
  - Kayma başka bir duvara takılıyorsa drone **yerinde kalır**.
  - Duvara dik çarpmada paralel bileşen 0 olduğu için drone durur.
- **Haberleşme:** duvarlar haberleşmeyi ENGELLEMEZ.
- **Gözlem:** ajanın gözlemine hiçbir duvar bilgisi girmez.
- **Önemli ayrıntı:** kayma adımında `move_to_target` çağrılmaz. Bu yüzden hedefe varış yalnızca engelsiz normal bir adımda gerçekleşir.

### 2.5 "Rüzgâr" = hız düşürme bölgeleri [`slow_zones.py`]
- **Sayı ve boyut:** bölüm başına `U{2..4}` daire; yarıçap `U[60, 140] px`, merkez tuvalin herhangi bir yerinde olabilir.
- **Etki:** daire içindeki İHA'nın o adımdaki hızı `speed × 0.5` olur. Bölgeler üst üste binse bile çarpan tek kez uygulanır.
- **Yön yoktur:** sürüklenme ya da yönlü kuvvet yoktur. Makalede bu "yönsüz hız azaltma bölgesi (wind/drag proxy)" olarak tanımlanmalıdır, gerçek rüzgâr modeli olarak değil.
- **Gözlem:** etki yalnızca hareketi etkiler. Gözlemdeki `speed` alanı nominal hızdır, yani bölge bilgisi sızmaz [`engine.py:_advance_uavs` yorumu].

### 2.6 Bir simülasyon adımının sırası [`engine.py:move_uavs`]
1. `context` oluşturulur (tüm İHA, hedef ve yer istasyonu görünümleri).
2. `algorithm.build_plan(context)` çağrılır. Karar turu gerekiyorsa roller seçilir.
3. `_apply_plan` uygular. Sıra sabittir: `free_uav_ids → goal (Leader) → relay → slave`.
   - Her atamadan önce ilgili İHA serbest bırakılır; serbest bırakılan İHA'nın ekibi de dağılır.
4. `_advance_uavs`: tüm İHA'lar hareket eder (duvar ve rüzgâr burada uygulanır).
5. `next_context` oluşturulur, ardından `algorithm.finish_step(context, next_context)` çağrılır. Ödül, terminal kontrolü ve olay tespiti burada yapılır.

---

## 3. Karar süreci (olay tabanlı, SMDP)

### 3.1 Karar turunun tetikleyicileri [`model.py:build_plan`, `finish_step`]
Aşağıdakilerden biri olursa bir **karar turu** açılır:
1. Bölüm başlangıcı (`_force_decision = True`).
2. Önceki adımda en az bir hedef ziyaret edildi.
3. Motor bir İHA'nın rolünü ajanın beklediğinden farklı değiştirdi (ör. lider hedefe varıp Free oldu ve ekip dağıldı).
4. Darboğaz oranı `0.9` eşiğini **yukarı yönde** geçti (`ratio > 0.9 ≥ önceki ratio`).
5. Son karardan bu yana `MAX_DECISION_INTERVAL = 20` adım geçti.

Karar turu yoksa yalnızca dinamik relay güncellemeleri uygulanır.

### 3.2 Bir karar turunun içi [`model.py:_decision_round`]
- **Sıra:** tüm İHA'lar **sırayla** karar verir. Eğitimde sıra her turda rastgele karıştırılır, değerlendirmede İHA kimlik sırası kullanılır.
- **Sanal uygulama:** her karar `WorldView.apply` ile hemen *sanal olarak* uygulanır. Böylece sonra karar veren İHA, öncekinin seçimini kendi gözleminde görür. Bu bir haberleşme kanalı değildir; aynı tur içindeki ortak gözlemdir.
- **Motoru taklit:** sanal uygulama, motorun plan işleme sırasını ve ekip dağıtma kurallarını birebir taklit eder [`WorldView._release`, `APPLY_STAGE`].
- **Plan:** tur sonunda yalnızca rolü değişen İHA'lar plana yazılır.

### 3.3 SMDP geçişi [`model.py`]
- **Bekleyen geçiş:** her İHA için bir bekleyen geçiş tutulur: `(obs, aday_özellikleri, seçilen_aday)`.
- **Birikimli ödül:** iki karar turu arasındaki k ortam adımı boyunca **takım ödülü** birikir:
  `R = Σ_{i=0}^{k−1} γ^i r_{t+i}`, `discount = γ^k`.
  Bu ödül **tüm İHA'lar için aynıdır** (ortak/takım ödülü; ayrı kredi ataması yok).
- **Geçişin kapanması:** bir sonraki karar turunda o İHA'nın yeni gözlemi ve aday seti `next` olarak eklenip geçiş replay'e yazılır.
- **Terminal (kopma ya da başarı):** `done = True`; bootstrap yapılmaz.
- **Zaman sınırı (`MAX_EPISODE_STEPS = 4000`):** **terminal sayılmaz**. Kesme (truncation) durumunda son durumdan bootstrap yapılır (`done = False`).
- **Bitiş kodları:** `all_goals_visited`, `network_disconnected`, `time_elapsed`.

---

## 4. Ödül fonksiyonu [`reinforcementagent.py:step_reward`]

Her ortam adımında takım ödülü:

```
r_t = −STEP_COST
      + REWARD_VISIT · (yeni_ziyaret_sayısı)
      − [kopma] · (DISCONNECT_BASE_PENALTY + REWARD_VISIT · kalan_hedef + REWARD_SUCCESS)
      + [başarı ∧ ¬kopma] · REWARD_SUCCESS
      − [USE_MARGIN_COST ∧ b > 0.9] · MARGIN_COST
```

| Sabit | Değer | Anlamı |
|---|---|---|
| `STEP_COST` | 0.002 | Her adım küçük zaman cezası (hızlı bitirmeye teşvik) |
| `REWARD_VISIT` | 1.0 | Ziyaret edilen her yeni hedef |
| `REWARD_SUCCESS` | 5.0 | Tüm hedefler ziyaret edildi (terminal) |
| `DISCONNECT_BASE_PENALTY` | 2.0 | Kopma taban cezası |
| `USE_MARGIN_COST` | **False** | Marj cezası **kapalı** (ablation bayrağı) |
| `MARGIN_COST` | 0.01 | (kapalı) darboğaz > 0.9 ise adım başına |
| `GAMMA` | 0.995 | **Ortam adımı başına** indirim |

**Tasarım gerekçesi (koddaki yorum):** Kopma cezası, kalan potansiyel ödülden (`kalan_hedef · 1 + 5`) büyük olacak şekilde, kalan hedef sayısına bağlı seçilmiştir. Aksi halde erken kopma, gelecekteki adım maliyetlerinden "kaçmanın" kârlı bir yolu olurdu. Yani kopmanın getirisi her zaman `≤ −2` olur.

**Ödül ölçeği örneği:** 10 hedef, 500 adımda başarı → toplam `10·1 + 5 − 500·0.002 = 14.0`.

**Ödülde olmayanlar:** mesafe ya da yol uzunluğu ödülü, ödül şekillendirme (potential-based shaping), duvar/rüzgâr cezası, enerji cezası, rol değiştirme cezası, hedefe yaklaşma ödülü. Hiçbiri yoktur.

> ⚠️ README'deki "+1 ziyaret ödülü bölüm içinde azalır, +10 başarı, −10 kopma" anlatımı **güncel değildir**; geçerli değerler yukarıdaki tablodadır. `tests/test_dqn_reward_decay.py` eski tasarıma ait olabilir.

---

## 5. Gözlem (egosentrik, 135 boyut) [`WorldView.observation`]

Tüm konumlar **bu İHA'ya göre** (Δx, Δy) ve `comm_thr` ile normalize edilir, `[−6, 6]` aralığına kırpılır (`REL_CLIP = 6`). Bir "nokta bloğu" 4 değerdir: `[var_mı, Δx/thr, Δy/thr, mesafe/thr]`.

| # | Grup | Boyut | İçerik |
|---|---|---|---|
| 1 | Genel | 8 | ziyaret edilmiş hedef oranı; `min(kalan,20)/20`; `min(N_İHA,10)/10`; yer istasyonu var mı; `min(b, 3)` (darboğaz oranı); `b > 0.9` bayrağı; `speed/thr` (nominal); `adım/max_adım` |
| 2 | Kendi durumu | 10 | rol one-hot (4); roldeki süre `min(t,200)/200`; **gerçekleşen hareket vektörü** `(Δx, Δy)/nominal_hız`, `[−1,1]`'e kırpılmış (2); en yakın diğer düğüme mesafe/thr; darboğaz kenarının ucunda mıyım; **eklem noktası** mıyım (ben çıkarsam graf kopar mı) |
| 3 | Kendi hedef noktası | 4 | Leader → hedef; Slave → lider; Relay → relay noktası (yoksa lider); Free → sıfır |
| 4 | Yer istasyonu | 4 | nokta bloğu (yoksa sıfır) |
| 5 | Diğer İHA'ların ağırlık merkezi | 2 | Δx, Δy |
| 6 | En yakın K=4 İHA | 4×14=56 | her biri: var(1), Δx,Δy,mesafe(3), rol one-hot(4), "benim takipçim mi"(1), "benim liderim mi"(1), onun hedef noktası bloğu(4) |
| 7 | En yakın K=6 ziyaret edilmemiş hedef | 6×8=48 | her biri: var(1), Δx,Δy,mesafe(3), `Assigned` mı(1), benim hedefim mi(1), **benim dışımdaki** en yakın düğüme mesafe/thr(1), "bu hedefe en yakın İHA ben miyim"(1) |
| 8 | Kalan hedefler (ilk 6 dışı) | 3 | ağırlık merkezi Δx,Δy; `min(sayı,20)/20` |
| | **Toplam** | **135** | (`OBS_DIM`, çalışma anında `assert` ile doğrulanır) |

**Duvar ve rüzgâr nasıl hissedilir:** Grup 2'deki *gerçekleşen hareket / nominal hız* özelliği tek kanaldır. Duvara takılan drone'un hareketi küçülür ya da yön değiştirir; rüzgâr bölgesindekinin hareketi yaklaşık 0.5'e düşer. Ajanın elinde başka bir engel ya da harita bilgisi yoktur.

**Eksik bilgiyle ölçeklenme:** İHA sayısı 4'ten, hedef sayısı 6'dan fazlaysa en yakınlar alınır; fazlası ağırlık merkezi ve sayıyla özetlenir. Sayı azsa bloklar sıfırla doldurulur (`var = 0`).

**Gözlemlenebilirlik notu:** Gözlem İHA'ya göre kodlanmış olsa da **küresel bilgi** içerir: tüm düğümlerin MST darboğazı, eklem noktası, diğer İHA'ların rolleri ve hedefleri. Yani yürütme tam merkezi olmayan ama **küresel duruma erişen** bir yapıdır. Makalede "tam merkeziyetsiz yürütme" İDDİA EDİLMEMELİDİR.

---

## 6. Eylem uzayı: değişken boyutlu aday kümesi [`WorldView.candidates`]

Her İHA için o anki geçerli adaylar:

| Aday | Ne zaman üretilir |
|---|---|
| `keep` | İHA Free değilse (mevcut rolü sürdür) |
| `free` | Her zaman |
| `leader(g)` | Her `Free` hedef `g` için. Bu turda serbest bırakılmış hedefler ve İHA'nın zaten hedeflediği hedef hariç |
| `slave(v)` | Diğer her İHA `v` için. Takip döngüsü oluşturacaksa (A→B→A) hariç; zaten v'nin slave'iyse hariç |
| `relay(v)` | Diğer her İHA `v` için. Döngü yoksa; zaten v'nin relay'i değilse; v bu turda Slave olmadıysa (motor relay'i slave'den önce işler, kural bu çakışmayı önler) |

- **Küme boyutu:** yaklaşık `2 + |Free hedef| + 2(N−1)`. 100 hedefli bir senaryoda yüzden fazla aday olabilir.
- **Davranış kuralı yok:** "bağlantıyı koru", "en yakını seç" gibi elle yazılmış bir politika kuralı yoktur. Yalnızca **yapısal geçerlilik maskesi** vardır: ziyaret edilmiş ya da başkasına atanmış hedefe atama yok, kendine lider olma yok, takip döngüsü yok.

### 6.1 Aday özellikleri (23 boyut) [`candidate_features`]

| Grup | Boyut | İçerik |
|---|---|---|
| Tür | 5 | one-hot (`keep, free, leader, slave, relay`) |
| Değişim | 1 | bu aday rol değişikliği mi |
| Hedef noktası | 4 | keep → mevcut hedef noktası; leader → hedef; slave/relay → referans İHA konumu; free → sıfır |
| Leader'a özel | 2 | hedefin benim dışımdaki en yakın düğüme mesafesi/thr; hedefin en yakın diğer ziyaret edilmemiş hedefe mesafesi/thr |
| Slave/Relay'e özel | 10 | referans İHA rol one-hot(4); referansın lideri ben miyim(1); referansın takipçi sayısı `min(.,4)/4` (1); referansın hedef noktası bloğu(4) |
| Keep'e özel | 1 | roldeki süre (yalnızca keep için) |
| **Toplam** | **23** | (`CAND_DIM`) |

---

## 7. Ağ mimarisi [`CandidateQNet`]

```
gözlem (135) ──► Linear(135→128) → LayerNorm(128) → ReLU ──► o (128) ──┐  (C adaya kopyalanır)
                                                                        ├─ concat (256) ─► Linear(256→128) → LayerNorm → ReLU → Linear(128→1) ─► Q(s, a_c)
aday_c (23) ───► Linear(23→128)  → LayerNorm(128) → ReLU ──► c (128) ──┘
```

- **Çıktı:** her aday için tek bir skaler Q. Biçim `(B, C)`; `C` bölümden bölüme ve karardan karara değişir.
- **Seçim:** eylem `argmax_c Q(s, a_c)`.
- **Toplam parametre:** **54.273**.
- **Aktivasyon:** ReLU. **Normalizasyon:** LayerNorm (her gizli katmanda).
- **Olmayanlar:** dropout, dueling başlık, dikkat (attention), tekrarlayan katman (RNN). Hiçbiri yoktur.
- **Parametre paylaşımı:** tek ağ, tüm İHA'lar ve tüm İHA/hedef sayıları için aynıdır. Bu, **İHA ve hedef sayısından bağımsız (size-agnostic)** çalışmayı sağlar.

---

## 8. Öğrenme algoritması [`SharedAgent`]

| Bileşen | Değer / Yöntem |
|---|---|
| Algoritma | **Double DQN**: sonraki eylem çevrimiçi ağla seçilir, değeri hedef ağla ölçülür |
| Hedef değer | `y = R + γ^k · (1 − done) · Q_target(s', argmax_{a'} Q_online(s', a'))` |
| Geçersiz adaylar | Sonraki durumda dolgu (padding) adayları `−∞` ile maskelenir (`next_mask`) |
| Kayıp | Huber (`F.smooth_l1_loss`, β = 1) |
| Optimizer | **AdamW**, lr = **3e-4**, weight_decay = **1e-4** |
| Gradyan kırpma | Global norm **10.0** |
| Hedef ağ | **Polyak** yumuşak güncelleme, τ = **0.005**, her eğitim adımından sonra |
| Replay | Düz (uniform) örnekleme, kapasite **100.000** (dairesel), **PER yok** |
| Batch | **64** |
| Eğitime başlama | Replay'de en az **1.000** geçiş birikince |
| Eğitim sıklığı | Her **4** yeni geçişte 1 gradyan adımı |
| İndirim | γ = **0.995** ortam adımı başına; karar başına `γ^k` |
| Keşif | ε-greedy. ε, **karar sayısına** göre 1.0'dan 0.05'e **20.000 kararda** doğrusal düşer |
| Keşif dağılımı | Rastgele eylemde, `keep` mümkünse %50 olasılıkla `keep`, kalanında düz rastgele aday (`EXPLORE_KEEP_PROB = 0.5`). Koddaki gerekçe: tamamen rastgele rol değişimi ağı çok erken koparıyor ve anlamsız örnek üretiyor. Bu bir politika kuralı değil, keşif dağılımıdır |
| Değerlendirme | ε = 0 (açgözlü), sıra karıştırılmaz → deterministik |
| Seed | `torch.manual_seed(seed)`, Python `random.Random(seed)` |

**Kontrol noktası uyumluluğu:** kayıtta `observation_version = 8`, `obs_dim`, `cand_dim`, `hidden_size` ve `gamma` saklanır. Uyumsuz bir kontrol noktası yüklenmez [`SharedAgent.load`].

---

## 9. Eğitim protokolü [`train_headless.py`]

### 9.1 Müfredat (curriculum)
Aşama ilerleme koşulu: aşamada en az **200** bölüm geçmiş olmalı **ve** son **100** eğitim bölümünde başarı oranı **≥ 0.6** olmalı.

| Aşama | İHA | Hedef | İHA aralığı (× thr) | Hedefin İHA'ya uzaklığı (× thr) | Yer ist. olasılığı |
|---|---|---|---|---|---|
| s1_kolay | 2–3 | 2–3 | 0.5–0.6 | 0.5–1.2 | 0.0 |
| s2 | 3–4 | 3–5 | 0.6–0.7 | 0.5–1.8 | 0.3 |
| s3 | 3–5 | 5–8 | 0.7–0.8 | 0.5–2.5 | 0.3 |
| s4 | 3–6 | 8–11 | 0.8–0.9 | 0.5–3.0 | 0.3 |
| gui | 3–6 | 8–15 | 0.9 | GUI üreteçleri (tüm tuval) | 0.3 |

- **Sahne üretimi:** İHA'lar zincir hâlinde bağlı yerleştirilir. Hedefler İHA'ların çevresine, birbirinden en az 50 px uzakta yerleştirilir.
- **Engel ve bölge üretimi:** duvarlar sahne kurulduktan sonra üretilir; bölgeler sabit seed ofsetleriyle üretilir.
- **Eğitim dağılımı:** **en az 2 İHA** ve **en fazla 15 hedef** ile eğitilmiştir. 1 İHA ve 100 hedef **eğitim dağılımının dışındadır**.

### 9.2 Değerlendirme ve model seçimi (eğitim sırasında)
- Her **250** bölümde bir, **30 sabit seed** (`10.000.000 + k`) üzerinde ε = 0 ile değerlendirme yapılır: hem mevcut aşamada hem `gui` aşamasında.
- **En iyi model** `gui` aşaması skoruna göre kaydedilir. **Skor = başarı oranı + ortalama ziyaret oranı** (aralık [0, 2]).
- GUI içinde eğitimde (`model.py`) ise "en iyi", son 50 bölümün ortalama **getirisine** göre kaydedilir. Bu yüzden `best_avg` alanı modeller arasında **farklı ölçekte** olabilir (bkz. 9.4).

### 9.3 Ortam varyantı modelleri ve ısıtmalı başlangıç (warm start) [`model.py`]

| Sınıf | Ortam | Kontrol noktası | Kendi kaydı yoksa başlangıç |
|---|---|---|---|
| `DroneDQNAlgorithm` | serbest | `drone_dqn_shared_*.pth` | sıfırdan |
| `DroneDQNSlowZoneAlgorithm` | rüzgâr | `drone_dqn_zones_*.pth` | shared |
| `DroneDQNWallAlgorithm` | duvar | `drone_dqn_walls_*.pth` | shared |
| `DroneDQNWallZoneAlgorithm` | duvar + rüzgâr | `drone_dqn_walls_zones_*.pth` | walls → zones → shared |

Isıtmalı başlangıçta üç şey sıfırlanır: karar sayacı `min(karar, 10.000)`'e çekilir (ε yaklaşık 0.525'e döner), bölüm sayacı sıfırlanır, en iyi skor sıfırlanır.

**Mimari tüm varyantlarda aynıdır.** Farklı olan yalnızca eğitim verisinin geldiği ortamdır.

### 9.4 Kayıtlı modellerin eğitim istatistikleri (kontrol noktalarından okundu)

| Kontrol noktası | Karar | Geçiş | Gradyan güncellemesi | Bölüm | `best_avg` |
|---|---|---|---|---|---|
| shared_best | 446.870 | 446.866 | 110.372 | 4.313 | 10.60 (getiri ölçeği) |
| zones_best | 38.035* | 235.439 | 58.112 | **154** | 5.66 (getiri ölçeği) |
| walls_best | 2.297.686 | 2.495.085 | 622.524 | 10.656 | 1.108 (başarı + ziyaret ölçeği) |
| walls_zones_best | 1.248.997 | 1.696.016 | 422.487 | 6.390 | 1.125 (başarı + ziyaret ölçeği) |

\* Karar sayısı ısıtmalı başlangıçta 10.000'e çekildiği için geçiş sayısından küçüktür. Bölüm ve karar sayaçları warm start sonrasını gösterir; kümülatif değildir.

> ⚠️ **Rüzgâr modeli yalnızca 154 bölüm ek eğitim görmüş** (shared modelden ısıtmalı). Makalede ya yeniden ve daha uzun eğitilmeli ya da bu durum açıkça belirtilmelidir. Benchmark'ta "DQN (temel model)" satırının rüzgârda "ortama özel" modelden iyi çıkması bununla tutarlıdır.

---

## 10. Karşılaştırma algoritmaları

- **Greedy Distance** (`greedy_distance`): her Free İHA, en yakın Free hedefe Leader olarak atanır. Bağlantı mantığı, relay ve slave **yoktur**.
- **Connectivity-Aware / "Current"** (`connectivity_current`): elle yazılmış kural tabanlı lider/slave/relay mantığıdır. Bağlı bileşenleri, `0.9·thr` eşiğini ve riskli bağlantıları kullanarak bağlantıyı korumaya çalışır [`algorithms/current.py`].
- İkisi de **deterministiktir** (rastgelelik yok).

---

## 11. Değerlendirme protokolü (`benchmark.py`)

- **Faktörler:**
  - Ortam {serbest, duvar, rüzgâr, duvar+rüzgâr}
  - Algoritma {ortama özel DQN, temel (serbest) DQN, Greedy, Bağlantı-korumalı}
  - İHA {2, 3, 5, 10} × hedef {1, 10, 100}
  - Yer istasyonu: varsayılan yok
- **Ortak dünya (common random numbers):** bölüm `k` için yalnızca `(seed, k)` ile belirlenen tek bir dünya üretilir: duvarlar, bölgeler, yer istasyonu noktası, sıralı 10 İHA ve sıralı 100 hedef.
  - Her hücre bu dünyanın **ön ekini** kullanır: n İHA = ilk n İHA, m hedef = ilk m hedef.
  - Ortamlar katmanları açar ya da kapatır.
  - Katmanlar ayrı rastgele akışlardan üretilir. Duvarlar önce üretilir; İHA ve hedefler duvarlardan ≥ 25 px uzakta yerleştirilir.
  - Her kayıtta dünyanın SHA-1 parmak izi tutulur. Rapor, aynı `k` için tüm hücrelerin aynı izi kullandığını doğrular.
- **Eşit koşullar:** her hücre için aynı N bölüm (varsayılan N = 1000). Tüm algoritmalarda aynı adım sınırı (4000), hız, eşik ve bitiş kuralları uygulanır: başarı / kopma / zaman aşımı.
- **Ödül:** DQN ödül fonksiyonu **tüm algoritmalar için** aynı şekilde hesaplanır. Her bölümde `step_reward` toplamıyla eşitliği `assert` ile kontrol edilir.
- **Metrikler:**
  - Başarı (%100 tamamlama) ve tamamlanamama (kopma ve zaman aşımı ayrı)
  - Kapsama
  - Başarılı bölümlerde tamamlama süresi
  - 100 adımda ziyaret edilen hedef sayısı
  - Ziyaret edilen hedef başına toplam yol
  - Adım başına ödül ve adım başına ceza
  - Duvar teması ve takılma oranı
  - Rüzgâr bölgesinde geçen süre oranı
  - Riskli adım oranı (`b > 0.9`), maksimum darboğaz oranı
  - Adım başına hesaplama süresi
- **İstatistik:**
  - Oranlar için Wilson %95 GA; sürekli değerler için t-tabanlı %95 GA.
  - Aynı dünyalar üzerinde eşleştirilmiş testler: başarı için McNemar kesin testi (uyumsuz çiftlerde binom), kapsama ve ödül/adım için Wilcoxon işaretli sıra testi.
  - Etki büyüklüğü: eşleştirilmiş rank-biserial korelasyon. p-değerleri Holm–Bonferroni ile düzeltilir.
- **Çıktılar:** `results/benchmark/` → `tables.md`, `tables.tex`, `summary.csv`, `tests.csv`, `scenarios.csv`, `episodes.csv.gz`.

---

## 12. Makale yazımı için kesin kurallar

### 12.1 Doğru ve güvenle iddia edilebilir
- **Paylaşımlı ağ:** tek bir paylaşımlı Q-ağı, değişken boyutlu aday kümesini puanlar. İHA ve hedef sayısından bağımsızdır; yeni sayılar için yeniden eğitim gerekmez.
- **Olay tabanlı karar ve SMDP:** karar aralığı değişkendir; hedefte `γ^k` kullanılır.
- **Zaman sınırı:** zaman sınırı kesmesi terminal sayılmaz, bootstrap yapılır (truncation ≠ termination).
- **Gözlemlenmeyen bozucular:** duvarlar ve hız bölgeleri ajana verilmez. Etkileri yalnızca gerçekleşen hareket özelliğiyle hissedilir.
- **Ödül tasarımı:** kopma cezası kalan potansiyel ödülden büyüktür; bu sayede "erken kopma" istismarı engellenir.
- **El yazımı politika kuralı yok:** yalnızca yapısal geçerlilik maskesi vardır.
- **Algoritma bileşenleri:** Double DQN, Polyak (τ = 0.005), Huber, AdamW (3e-4, wd 1e-4), LayerNorm + ReLU, 54.273 parametre.
- **Müfredat:** yukarıdaki tablodaki 5 aşamalı müfredat.
- **Deney tasarımı:** ortak rastgele sayılarla (common random numbers) eşleştirilmiş, tekrarlanabilir değerlendirme.

### 12.2 İddia EDİLMEMELİ ya da dikkatle ifade edilmeli
- ❌ "Tam merkeziyetsiz yürütme" ve "İHA'lar arası iletişim yok". Gözlem küresel graf bilgisi içerir ve aynı turdaki önceki kararları görür. Doğru ifade: *paylaşımlı küresel durumdan egosentrik kodlama; tur içi sıralı karar*.
- ❌ "Gerçek rüzgâr modeli". Yönsüz, yalnızca hızı 0.5'e düşüren dairesel bölgelerdir.
- ❌ "Duvarlar haberleşmeyi engeller". Engellemez; yalnızca hareketi engeller.
- ❌ PER, dueling, attention, GNN, recurrent, multi-step (n-step) return, ödül şekillendirme, enerji modeli. Hiçbiri yoktur.
- ❌ "1 İHA ile çalışır". Eğitim en az 2 İHA ile yapılmıştır. 1 İHA testlerinde politika çoğu zaman `Free`'de bekler (dağılım dışı).
- ⚠️ 100 hedef ve 10 İHA eğitimde görülmemiştir (en çok 15 hedef, 6 İHA). Bu sonuçlar **genelleme** olarak sunulmalıdır.
- ⚠️ Rüzgâr modelinin ek eğitimi kısadır (154 bölüm).
- ⚠️ Kredi ataması yoktur; tüm İHA'lar aynı takım ödülünü alır.
- ⚠️ `USE_MARGIN_COST = False`. Marj cezası tanımlıdır ama kullanılmaz. Ablation yapılacaksa ayrıca eğitilmelidir.
- ⚠️ Eğitimdeki `best` model seçim ölçütleri (getiri ya da başarı + ziyaret) modeller arasında farklıdır.

### 12.3 Notasyon önerisi
`N` İHA sayısı, `M` hedef sayısı, `R_c = comm_thr = 200`, `v = 5` px/adım, `G_t = (V_t, E_t)` haberleşme grafı, `b_t = max_{e∈MST(G_t)} ‖e‖ / R_c` darboğaz oranı, `A_i(s)` İHA i'nin aday kümesi, `φ(s, i) ∈ ℝ^135` gözlem, `ψ(a) ∈ ℝ^23` aday özelliği, `Q_θ(φ, ψ)`.

---

## 13. Hiperparametre tablosu (makale ekine doğrudan konabilir)

| Parametre | Değer |
|---|---|
| Gözlem boyutu / aday boyutu | 135 / 23 |
| Gizli birim | 128 (3 gizli katman: 2 kodlayıcı + 1 birleşik) |
| Aktivasyon / normalizasyon | ReLU / LayerNorm |
| Parametre sayısı | 54.273 |
| Optimizer | AdamW (lr 3·10⁻⁴, weight decay 10⁻⁴) |
| Kayıp | Huber (β = 1) |
| Gradyan norm kırpma | 10 |
| Hedef ağ güncelleme | Polyak τ = 0.005 (her gradyan adımında) |
| γ (ortam adımı başına) | 0.995 |
| Replay kapasitesi / batch / ısınma | 100.000 / 64 / 1.000 |
| Eğitim sıklığı | 4 geçişte 1 güncelleme |
| ε programı | 1.0 → 0.05, 20.000 kararda doğrusal; keşifte P(keep) = 0.5 |
| En yakın İHA / hedef sayısı (gözlem) | K_U = 4, K_G = 6 |
| Göreli mesafe kırpma | ±6 · R_c |
| Maks. karar aralığı | 20 adım |
| Bölüm adım sınırı | 4.000 |
| Alarm eşiği | b > 0.9 |
| Ödül: adım / ziyaret / başarı / kopma tabanı | −0.002 / +1 / +5 / −(2 + kalan + 5) |
| Haberleşme eşiği / hız | 200 px / 5 px·adım⁻¹ |
| Duvar: sayı / uzunluk / güvenlik mesafesi | 2–4 / 80–250 px / 25 px |
| Rüzgâr bölgesi: sayı / yarıçap / hız çarpanı | 2–4 / 60–140 px / 0.5 |
| Slave takip eşiği | lidere mesafe > 0.8 · R_c |
| Relay güncelleme eşiği | 10 px |
