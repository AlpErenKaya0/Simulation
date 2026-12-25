# 1 — Kod sadeleştirme ve verimlilik raporu

24 Aralık 2026, 23:50. Rol: kod sadeleştirme ve verimlilik. Bu turda **hiçbir mevcut dosya değiştirilmedi**, hiçbir süreç başlatılıp durdurulmadı. Yalnızca okuma ve tek süreçli kısa ölçümler yapıldı (her biri 60 saniyenin altında). Bu belge, eğitimler ve sabahki test zinciri bittikten sonra uygulanacak planı içerir.

Okunan kod: `algorithms/model.py` (777 satır), `algorithms/reinforcementagent.py` (1641), `experiments/pilot.py` (436), `experiments/episode.py`, `experiments/conditions.py`, `experiments/timeout.py`, `experiments/recording.py`, `simulation_core/engine.py` (ilgili kısımlar), `simulation_core/worlds.py` (ilgili kısımlar), `tools/tablo_kosusu.py`, `tools/egitim_sonrasi.py`, `tools/replay.py`, `train_pilot.py`, `tests/`.

Görev metnindeki iki bilgi diskle uyuşmuyor:
- `docs/3_YAPI_NASIL_ISLIYOR.md` diskte yok (`docs/` altında yalnız `1_`, `2_`, `YAYIN_YOL_HARITASI.md` ve bir zip var). Okunamadı.
- Proje bir git deposu. Son commit `984755c` (23 Aralık). D52–D62 değişiklikleri (22 dosya) sahnelenmiş ama commit edilmemiş.

Bu rapordaki ölçümlerin hepsi, iki eğitim arka planda koşarken alındı. Süreler bu yüzden olduğundan uzun çıkmış olabilir; oranlar daha güvenilir.

---

## 0. En önemli bulgu: `gerg` kolunda D62 hiç çalışmadı

**`runs/sifir_s_tam_gerg` kolu germe cezası (D62) olmadan eğitiliyor.** İşçilerin kullandığı ayarda `v3_stretch_frac = 0.0` ve `stretch_event = False`.

Neden:
1. Kol, 20.108 bölümlük kaydın kopyalanıp `config.json` içindeki `agent` bölümünün elle değiştirilmesiyle açıldı.
2. Devam ederken eğitici ajanı `config.json`'dan değil, kayıt dosyasından kurar: `experiments/pilot.py:282` `load_checkpoint(latest)` → `reinforcementagent.py:1578` `Learner(AgentConfig.from_dict(payload["config"]))`.
3. 20.108 kaydında D62 alanları yoktu. `AgentConfig.from_dict` (`reinforcementagent.py:266-269`) eksik alanı sessizce varsayılanla doldurur: 0.0 ve False.
4. İşçiler ağırlıkları ve ayarı `oyuncu.pt`'den okur (`experiments/mufredat.py:102-107`, `pilot.py:243-246`). Algoritma ayarını öğreniciden alır (`model.py:72-73`).
5. `config.json`'dan okunan `agent` yalnız üç yerde kullanılır: başlangıç log satırı (`pilot.py:291-293`), `batch_size` (`pilot.py:389`) ve öğrenme hızı çizelgesi (`pilot.py:393`). Log satırı bu yüzden "varyant s_tam_gerg" yazar ve hatayı gizler.

Kanıt (ölçüm betiği `ck_cfg.py`, `ck_cfg2.py`, `ck_all.py`):

| Dosya | Kayıttaki `v3_stretch_frac` | Kayıttaki `stretch_event` | `config.json` |
|---|---|---|---|
| `sifir_s_tam_gerg/model/latest.pt` (bölüm 54.665) | 0.0 | False | 0.5 / True |
| `sifir_s_tam_gerg/model/oyuncu.pt` (işçilerin okuduğu) | 0.0 | False | 0.5 / True |
| `sifir_s_tam_gerg/model/val_0052016.pt` | 0.0 | False | 0.5 / True |

`runs/` altındaki `config.json`'lu 33 koşunun tamamı tarandı. Kayıt ile `config.json` yalnız iki koşuda ayrışıyor: `gerg` (yukarıdaki) ve `lr3` (`lr`: kayıtta 3e-4, `config.json`'da 1e-4).

`lr3` kolu doğru çalışıyor, ama tesadüfen: `lr_end > 0` olduğu için `pilot.py:393` her turda öğrenme hızını `config.json`'daki değerden yeniden hesaplıyor. Ölçülen: `latest.pt` içindeki optimizer hızı 5,22e-5; beklenen 1e-4 + (3e-5 − 1e-4) × 61.452/90.000 = 5,22e-5. `lr_end = 0` olsaydı bu değişiklik de sessizce yok sayılırdı.

Sonuçları:
- `lr3` ile `gerg` arasındaki gerçek fark: öğrenme hızı (1e-4 → 3e-5 ve 3e-4 → 3e-5), işçi sayısı (4 ve 3) ve buna bağlı tur/örnekleme sırası. **D62 fark değil.**
- `gerg`, fiilen durdurulmuş `sifir_s_tam` kolunun (lr 3e-4, focus 0,5, 4 işçi) 3 işçili tekrarı. İkisinin doğrulama ana ölçütü: 24.000'de 58,8 ve 62,1; 28.000'de 62,9 ve 70,0 (240'ar bölüm). Aynı ayarın iki koşusu arasında 3 ve 7 puan fark var. İki nokta, genelleme yapmaya yetmez; ama kollar arası 2–5 puanlık farkları yorumlarken akılda tutulmalı.
- Sabahki test zinciri geçerli kalır: test, kaydın kendi ayarıyla koşar ve bu ayar eğitimdekiyle aynıdır. Yanlış olan yalnız etiket. **`gerg` sonuçları hiçbir tabloda "D62" diye sunulmamalı.**
- "D62 işe yaradı / yaramadı" yönünde bugüne kadar yazılmış her yorum geçersiz. D62 hiç denenmedi.
- Kullanıcının yeni fikri (0,97 üstü + lider davranışı cezası) D62'nin üstüne kurulacaksa önce D62'nin kendisi gerçekten koşmalı.

Düzeltme (eğitimler bitince, Adım 1):
- Devamda kayıttaki ayar ile `config.json` karşılaştırılır; fark varsa eğitim açık bir hata mesajıyla durur.
- Ayar değiştirerek dal açmak yalnız `widen_learner(old, new_cfg)` ile yapılır (önceki sıcak başlangıçlar böyle yapılmıştı; `soy.json` yazıyorlar). Boyut değişmese de bu yol yeni ayarı kayda yazar ve optimizer durumunu taşır.
- Log satırı `learner.cfg`'den yazılır.

---

## 1. Diğer doğruluk riskleri

### 1.1 Test tablosundaki "Ödül ort." sütunu eğitimde kullanılmayan ödülü gösteriyor
- `experiments/episode.py:162-164` her bölümün ödülünü `team_reward` (v2 ödülü) ile hesaplar. `tools/tablo_kosusu.py:11` ve `:68` bu `reward_total` değerini "Ödül ort." diye yazar.
- Model v3 ödülüyle eğitiliyor (`reward_version = 3`, `model.py:716-717`).
- Veri kanıtı: `sonuclar/tablo_ana_v6g_pilot/tablo.csv`, başarılı 7.556 bölümde `reward_total` en çok 2,91. v2'de üst sınır 3'tür (ziyaret 2 + başarı 1). v3'te başarılı bir bölüm yalnız ziyaret ve başarıdan en az 8 alır.
- Öneri: tabloya v3 ödülü (`alg.last_episode["reward"]`) yazılsın ya da sütun kaldırılsın. Tezde bu sütun bugünkü haliyle kullanılmamalı.

### 1.2 `widen_learner` aday sütunlarını sessizce kaydırabiliyor
- `reinforcementagent.py:250-261` (`cand_cols`) sütun yerini eklenme tarihine göre değil sabit bir sıraya göre verir: bağ (6), ekip (6), sonra `home`, `tight`, `carry`, `invest`, `tension`.
- `widen_learner` içindeki `cpad` (`:1613-1616`) eski ağırlıkları olduğu gibi başa kopyalar, yeni sütunları sona ekler. Yeni sütun ortaya giriyorsa eski ağırlıklar yanlış sütuna denk gelir. Hata vermez.
- Ölçüm (`olc4.py`, `lr3` `val_0056000.pt` ağırlıkları, 5 drone'lu bir durum): `s_tam` → `s_tam` + D55 genişletmesinde en büyük |Q farkı| **3,36**. `tension` sütunu 46'dan 48'e kayıyor. Kontrol: sona eklenen sütunda fark 0,0.
- Mevcut test (`tests/test_v6.py:514-535`) yalnız sona eklenen durumları sınıyor, bu yüzden geçiyor.
- Bugünkü iki kol etkilenmedi (boyut değişmedi). Risk, ablasyon kollarını sıcak başlangıçla açarken doğar.
- Öneri: genişletme sütunları ada göre eşlesin; eşleyemezse hata versin.

### 1.3 Relay noktası üç ayrı yerde hesaplanıyor, biri farklı
- Aday özelliği: `reinforcementagent.py:1073-1084`.
- Kararın ilk noktası: `VirtualRoles.apply`, `reinforcementagent.py:1245-1255`.
- Sonraki adımlardaki güncelleme: `model.py:463-507`.
- İlk ikisi drone'un kendi takipçilerini aday düğümlerden çıkarmaz. Üçüncüsü çıkarır (`model.py:480-489`, D38).
- Ölçüm (`olc3.py`, `lr3` `val_0056000.pt`, ε = 0, 5 drone'lu 16 doğrulama bölümü): 1.913 relay kararının 278'inde drone'un takipçisi var. Bunların 155'inde (tüm relay kararlarının %8,1'i) iki formül 10 pikselden fazla ayrışıyor. Ölçüm yalnız drone'un kendi alt ağacını hesaba kattı; gerçek fark bundan az olamaz.
- Anlamı: bu kararlarda ağa gösterilen "varacağım nokta" sütunları (D43) ile drone'un bir adım sonra yönlendirildiği nokta aynı değil.
- Kopmalara etkisi ölçülmedi.

### 1.4 Sıralı kararda bekleme: sıra en yüksek Q'ya göre, yaşa göre değil
- `model.py:323-330`: aynı adımda birden çok drone'un olayı varsa yalnız en yüksek Q'lu karar verir, diğerleri sonraki adıma kalır. Bekleyenler arasında öncelik yine Q'ya göredir.
- Risk olayı 2 adımda bir yenilendiği için (`event_risk_repeat = 2`) riskli iki drone sırayı dönüşümlü alıp üçüncüyü bekletebilir.
- Ölçüm (`olc3.py`, aynı 16 bölüm, 4.440 karar): bekleme ortalaması 1,46 adım, ortanca 0, %90'lık dilim 4, %99'luk dilim 12, **en uzun 123 adım**. Kararların %5,9'u 5 adım ve üstü, %1,8'i 10 adım ve üstü bekledi.
- Ölçek: 10 adım 50 piksel eder; eşik 50'de bu, eşiğin tamamı.
- `event_max_wait = 50` bunu çözmez: bekleyen drone'un olayı zaten açık, sıra ona gelmiyor.
- Kopmayla nedensellik bu ölçümde kurulmadı. `sonuclar/yapi_kontrolu_24aralik.md` 72 kopmanın 58'inde bağın bir ucunun sıra beklediğini yazıyor; bu bulgu onunla uyumlu.
- Bu bir davranış kuralı değil, karar sırası. Değişiklik olarak değerlendirilecekse ("en uzun bekleyen önce") yeniden eğitim gerekir.

### 1.5 Sessiz varsayılanlar
- `v3_tension_from` için kodda üç ayrı yedek değer var: `model.py:624` 0,8; `model.py:259` ve `:662` 0,9. `AgentConfig` varsayılanı 0,8 (`reinforcementagent.py:134`). Alan her zaman var olduğu için yedekler hiç kullanılmıyor; yalnız okuyanı yanıltıyor.
- Asıl tuzak: aynı alan üç işi birden yönetiyor: D34 gerginlik potansiyeli, D62 cezasının başlangıcı ve D62 olayı. Biri diğerinden bağımsız ayarlanamıyor. Kullanıcının "0,97" fikri ayrı bir alan ister.
- `AgentConfig(v3_stretch_frac=0.5)` yazıp `v3_tension_from` vermeyen biri, belgede yazan 0,9 yerine 0,8'den başlayan ceza alır.
- `AgentConfig.from_dict` bilinmeyen anahtarı atar, eksik anahtarı varsayılanla doldurur. Bölüm 0'daki hatanın kaynağı bu.

### 1.6 Devam eden eğitim, kesintisiz eğitimle aynı değil
- `pilot.py:8` ve `:287`: devamda hafıza boş başlar; rezervuar sayaçları da sıfırlanır.
- Tez koşularında bir kesinti (yeniden başlatma, elle durdurma) koşuyu tohumuyla yeniden üretilemez yapar.
- Öneri: nazik durdurmada hafıza diske yazılsın (300.000 geçiş, tahmini 1,4–1,8 GB) ya da son koşularda devam yasaklansın.

### 1.7 Küçük tutarsızlıklar
- **`reach` sütunu ground'suz koşullarda anlamsız.** Menzil yalnız ground'lu hedefleri etkiler (`simulation_core/worlds.py:182-185`). Ama ground'suz koşulların da menzil değeri tutuluyor ve yazılıyor: `lr3`'te `yok|50|5|3` 0,35, `yok|50|5|10` 0,45. Eğitim bölümlerini "tam menzil" diye süzen bir analiz bu bölümleri yanlışlıkla dışarıda bırakır. Logdaki "menzil 0,91" de bu değerleri içeriyor (`lr3`: tümü 0,912, yalnız ground'lu 0,915).
- **`sifir_s_tam_gerg/model/val_0024000.pt`, `lr3`'ün dosyasının kopyası** (md5 aynı). `gerg`'in kendi 24 bin ölçümü `val_0024002.pt`. Seçim betiği `val.csv`'ye baktığı için bu dosyayı kullanmaz; elle seçen biri yanılabilir.
- **D62 toplamı yalnız tekdüze germede "yarım ziyaret".** `model.py:663-665` her yeni uzamayı keser. Bağ 0,92 ↔ 0,95 arasında gidip gelirse ceza her seferinde yeniden kesilir. Test (`tests/test_v6.py:557-567`) yalnız tekdüze durumu sınıyor. Koddan okundu, sıklığı ölçülmedi.
- **Ground yokken "çapa" dört farklı şey:** zincir özniteliğinde MST merkezi (`reinforcementagent.py:516-518`), aday bağ sütunlarında ve "çapaya dön"de drone'ların ortalaması (`:1092`, `:1259`), D56'da diğer drone'ların ortalaması (`:704`), D49'da en büyük bileşen (`:1122`).
- **0,8 sabiti beş yerde:** `simulation_core/engine.py:599`, `reinforcementagent.py:74` ve `:1069`, `experiments/conditions.py`, `simulation_core/worlds.py:58`.
- **Test süresi dakika ile veriliyor** (`tools/egitim_sonrasi.py`, `--minutes 120`). Deneme sayısı makinenin o günkü hızına bağlı kalır. `--rounds` ile sabit tur daha düzgün; kollar aynı haritalarda eşlenmiş olur.
- **Bölüm satırındaki bağ ölçümü ile ajanın gördüğü farklı duyarlıkta:** gözlem float32'ye yuvarlanmış konumdan (`model.py:191`), ödül ve kopma kararı tam konumdan (`model.py:705-712`) hesaplanır. Fark çok küçük; bilinçli bir tercih, ama birleştirirken karıştırılmamalı.

---

## 2. Ölü ve kullanılmayan kod

`s_tam_gerg` yolunda `AgentConfig`'in 63 alanından 24'ü varsayılandan farklı. Aşağıdaki tablo o yolda hiç çalışmayan dalları gösterir.

| Ne | Nerede | `s_tam` yolunda | Tez için gerekli mi | Öneri |
|---|---|---|---|---|
| v2 ödülü (`reward_version = 2`, `team_reward`, `switch_penalty`) | `model.py:718-722`, `reinforcementagent.py:276-309` | Ajanda çalışmıyor; ama `episode.py:162` her adımda hesaplıyor | Hayır (yalnız eski v3–v5 koşularını yeniden üretmek için) | Ajandan çıkar, `arsiv/`'e taşı; `reward_version != 3` ise açık hata. `episode.py` satırı için bkz. 1.1 |
| Her adım karar (`event_decisions = False`), `keep_chunk`, `explore_keep_prob` | `model.py:286`, `:348`, `:365` | Çalışmıyor | Yalnız "olaysız" ablasyonu yapılacaksa | Ablasyon listesi kesinleşene kadar kalsın |
| D50 toparlama ödülü | `model.py:666-677`; `rec_*` durumu; CSV'de `recoveries`, `r_recover` | Çalışmıyor (0) | Yalnız "denendi, bırakıldı" diye raporlanacaksa | Arşiv adayı; CSV sütunları hep 0 |
| D55 / D56 kişiye yazılan ceza | `model.py:395-403`, `:725`, `:729`; aday sütunları `carry`, `invest` | Ceza çalışmıyor; sayaçlar (`carry_leaves`, `goal_drops`) çalışıyor | Hayır: kişiye ceza kullanıcı kararına aykırı | Ceza ve üç sütun arşive; sayaçlar ölçüm olarak kalsın |
| D57 `reach_full_share` | `pilot.py:373-376` | Çalışmıyor (0) | Hayır | Arşiv |
| `max_goal_candidates` | `reinforcementagent.py:983-984` | Çalışmıyor (0) | Hayır | Sil |
| Eğitim bütçesi kesmesi (`cut_steps`, `budget_cut`) | `model.py:758-760`, `episode.py` | Pilot hiç kullanmıyor | Hayır | Eski eğiticiyle birlikte arşive |
| Algoritma içinde yerel öğrenme (`_emit` içindeki `train_batch`, `enable_training`) | `model.py:90-93`, `:550-554` | Çalışmıyor (işçide `warmup = 10^12`) | Hayır; bir test kullanıyor | Testi öğreniciye taşı, sonra sil |
| `relay_anchor = False`, `keep_team = False`, `shared_goals = False`, `event_stagger = False` dalları | `model.py:500-501`, `reinforcementagent.py:1221-1229` ve benzeri | Çalışmıyor | Evet, bileşen ablasyonları için | Kalsın |
| `getattr(cfg, "...", varsayılan)` sarmalayıcıları | 43 yer (`model.py` 28, `reinforcementagent.py` 15) | Yedek değer hiç kullanılmıyor | Hayır | Doğrudan alan erişimine çevir |
| `Features.unvisited` "(geri uyum)" | `reinforcementagent.py:649` | Kullanan yok | Hayır | Sil |
| `KINDS` içe aktarımı | `model.py:33` | Kullanılmıyor | Hayır | Sil |
| Eski eğiticiler ve betikler | `experiments/training.py` (880), `mufredat.py` (310), `butceli.py` (400), `kademeli.py` (373), `train.py`, `train_butceli.py`, `train_kademeli.py`, `train_mufredat.py`, `benchmark.py` (273), `tablolar.py` (481), `tools/tum_tablolar.py`, `tools/ilerleme_tablosu.py` | Çalışmıyor | Hayır (eski koşuların kaydı olarak) | `arsiv/`'e taşı; toplam yaklaşık 3.170 satır |
| `tools/replay.py` | — | Pilot koşularını oynatamaz: `iter_XXXX/.../decisions.parquet` ve `master_seed` bekliyor; pilot bunları yazmıyor | Evet (yeniden oynatma güvencesi) | Pilot biçimine uyarlanmalı (Bölüm 5) |

Pilot, eski eğiticilerden yalnız yedi küçük yardımcı alıyor: `Log`, `_append_csv`, `_init_worker`, `_seed`, `_start_caffeinate`, `_weights` (`mufredat.py`) ve `group_key` (`butceli.py`). `_start_caffeinate` de `training.py`'den geliyor. Yani 436 satırlık pilot, toplam 1.590 satırlık üç eski dosyaya (`mufredat.py`, `butceli.py`, `training.py`) bağlı.

`VARIANTS` içindeki 23 girdiden yalnız 13'ü `config.json`'ı olan bir koşu klasöründe görünüyor. `v6_olaysiz`, `v6_durmasiz`, `v6_risksiz`, `v6_relaysiz`, `v6_ortaksiz` bu klasörlerin hiçbirinde yok. Bunlar v6'ya göre ablasyon; tezin ablasyonları `s_tam`'a göre olacaksa yeniden tanımlanmaları gerekir.

---

## 3. Tekrar

### 3.1 `VARIANTS` kopyala-yapıştır
`experiments/pilot.py:98-182`: 23 varyant, toplam 323 anahtar-değer. Kalıtımla aynı sözlükler 43 anahtar-değerle yazılabiliyor. Bu doğrulandı (`varyant.py`: kalıtım ağacı bugünkü `VARIANTS` ile birebir aynı).

```
eski → v6 → v6b → v6c → v6d → v6e → v6f → v6g_bilgi → v6g
                                     │         ├→ v6h → v6h_gergin / v6h_tasima / v6h_yatirim / v6h_bag
                                     │         └→ v6g_bag
                                     └→ s_sade → s_tam → s_tam_gerg
v6 → v6_olaysiz / v6_durmasiz / v6_risksiz / v6_relaysiz / v6_ortaksiz (birer anahtar çıkarılır)
```

Öneri: her varyant "ata + fark" olarak yazılsın. Bugünkü çözülmüş sözlükler bir JSON'a dondurulup testle karşılaştırılsın.

### 3.2 Aynı graf hesabı defalarca
5 drone'lu bölümlerde adım başına `bottleneck_edge` 4,3 kez çağrılıyor (`profil.py`: 5.761 adımda 24.865 çağrı):
- `episode.py:147` (bölüm satırı için),
- `model.py:709` (kopma kararı),
- `model.py:623` (`_phi`, adımda iki kez: önceki ve sonraki durum),
- `reinforcementagent.py:631` (özellikler, yalnız karar adımında).

Ayrıca aynı mesafe matrisinde Prim algoritması üç ayrı işlevde yeniden yazılmış: `bottleneck_edge` (`:322`), `mst_edges` (`:388`), `chain_structure` (`:471`). Bir karar adımında aynı matris için dört Prim koşuyor: `_events` (`model.py:252`), `Features` içinde darboğaz, D58 ve zincir.

Sınır: özellik tarafı yuvarlanmış konumla, ödül tarafı tam konumla çalışır. Paylaşım yalnız her ailenin kendi içinde birebir kalır.

### 3.3 Relay noktası
Bölüm 1.3'teki üç yer. Dışlama kümesi, kardeş listesi ve aralık seçimi üç kez yazılmış.

### 3.4 `model.py` ile `Features` arasında çift hesap
- Lider zinciri: `Features.__init__` içinde iki ayrı döngü (`anc`, `:674-681` ve `root`, `:689-695`); `VirtualRoles._cycle` (`:1175-1182`) üçüncüsü.
- Komşuluk matrisi iki kez: `:635` ve `:1114`.
- Hedef-drone en yakın mesafe: `_phi` (`model.py:614-616`) ve `Features.dist_gu` (`:651-652`).
- Kalan ziyaret: `goal_need` bir adımda en az dört kez (`model.py:281`, `:182`, `:629-630`, `:701`).

### 3.5 CSV alan listeleri
`pilot.py:230-234` (`EP`, `VAL`, `KEYS`), `tools/tablo_kosusu.py:10-11` (`FIELDS`), `mufredat.py` (`EP_FIELDS`). Aynı satır dört ayrı listeyle tanımlanıyor.

---

## 4. Verimlilik

### 4.1 Eğitim döngüsü: asıl darboğaz eşzamanlı yapı
Ölçüm (`hiz.py`; `lr3`, bölüm 20.108 sonrası 10.569 tur, 4 işçi; duvar saati `egitim.log`'daki doğrulamasız 85 beş dakikalık aralıktan):

| | Süre (tur başına) |
|---|---|
| Duvar saati | 2,81 sn |
| Bölüm aşaması (4 bölümün en uzunu) | 1,22 sn (%43) |
| Bölüm dışı: öğrenme + aktarım + kayıt | 1,59 sn (%57) |
| Dört işçinin toplam çalışma süresi | 2,54 sn |

- İşçiler tur süresinin %23'ünde çalışıyor (2,54 / (4 × 2,81)). Öğrenme sırasında dördü de boş; bölüm sırasında en uzun bölümü bekliyorlar (bu aşamada %48 boş).
- Tur başına 82,3 güncelleme var. Tek güncelleme 13,9–20,6 ms ölçüldü (`profil2.py`, `olc5.py`; tek iş parçacığı, yük altında). 82,3 × 14–19 ms = 1,15–1,56 sn; bölüm dışı sürenin neredeyse tamamı öğrenme.
- Makinede 10 çekirdek var. İki eğitim birlikte anlık yaklaşık 3,5 çekirdek kullanıyor (`ps`). **Eğitim işlemciyle değil, sıralı yapıyla sınırlı.**
- `gerg` (3 işçi) için aynı tablo: 2,20 sn, 1,03 sn, 1,17 sn.

Öneri: öğrenme ile bölüm oynatma üst üste binsin. İşçiler tur r+1'i oynarken ana süreç tur r'nin güncellemelerini yapar; işçiler bir tur eski ağırlık kullanır. Sonuç yine tohumla belirlenir, çünkü veri sırası ve güncelleme sayısı zamanlamaya bağlı değildir.
- Beklenen: tur süresi 1,22 + 1,59 yerine ikisinin büyüğü, yaklaşık 1,6 sn. Bölüm/saat 5.290'dan yaklaşık 9.300'e (en çok 1,77 kat). **Tahmin; uçtan uca ölçülmedi.**
- Sonrasında sınır öğrenici olur (bölüm başına 20,6 güncelleme). Daha fazla işçi eklemek tek başına hızlandırmaz.
- Bu birebir aynı eğitim değildir (bir tur gecikme). Yeni "eğitim protokolü" olarak sabitlenmeli ve bütün tohumlar ile ablasyonlar aynı protokolle koşmalı.

### 4.2 Öğrenme adımı
Döküm (`olc5.py`, yığın 64, 50 güncelleme, tek iş parçacığı, toplam 20,6 ms):

| Parça | Süre | Pay |
|---|---|---|
| Geri yayılım | 5,4 ms | %26 |
| İleri geçiş, şimdiki durum | 4,3 ms | %21 |
| İleri geçiş, hedef ağ | 3,3 ms | %16 |
| İleri geçiş, sonraki durum | 3,2 ms | %16 |
| Kırpma + optimizer adımı | 2,9 ms | %14 |
| `collate` (dolgu) | 0,9 ms | %4 |
| Hedef ağ güncellemesi | 0,5 ms | %3 |

Denenip işe yaramadığı görülenler (önerilmiyor):
- **Dolgusuz (düz) aday puanlama.** Yığındaki aday yuvalarının %40'ı dolgu. Buna rağmen düz sürüm hızlanma vermedi: 13,8 ve 14,3 ms; ikinci turda 18,7 ve 16,1 ms (gürültü içinde). Kayıp değeri iki sürümde birebir aynı (fark 0,0).
- **Büyük yığın.** Süre yığınla doğrusal: 64'te 305, 128'de 269, 256'da 243, 512'de 265 mikrosaniye/örnek. Bedava kazanç yok.
- **4 iş parçacığı.** 17,3 ms; tek iş parçacığı 13,9 ms. Bu yük altında fayda yok. Boş makinede ölçülmedi.
- **`collate`.** Sürenin %4'ü; uğraşmaya değmez.

### 4.3 Bir karar anının maliyeti
Ölçüm (`profil2.py`; `lr3` `val_0056000.pt`, ε = 0,05, 5 drone'lu 16 eğitim bölümü, 10.765 adım, 14,35 sn; 1,33 ms/adım):

| Parça | Pay | Çağrı başına |
|---|---|---|
| `build_plan` toplamı | %75,3 | 1,0 ms |
| → `Features.candidates` | %25,3 | 976 µs |
| → `q_flat` (ağ) | %14,8 | 571 µs |
| → `Features.observations` | %12,0 | 464 µs |
| → `Features.__init__` | %5,8 | 226 µs |
| → `_dynamic_relay_updates` | %4,1 | 55 µs |
| → `_events` | %3,0 | 40 µs |
| `compute_relay_point` (her yerden) | %10,9 | 15 µs × 105.553 çağrı |
| `finish_step` | %11,9 | 159 µs |
| → `_reward_v3` | %7,6 | 102 µs |
| Motor (`_build_context`, `_advance_uavs`, `_apply_plan`) | %5,4 | — |

- Adımların %35'inde karar var. Karar adımında olayı olan drone sayısı ortalama 2,35 (5 üzerinden).
- Ground'lu 5 drone'lu koşullar eğitim bölümlerinin %39'u, bölüm süresinin %53'ü (`lr3`, bölüm 20.108 sonrası).
- `compute_relay_point` karar adımı başına 28–38 kez çağrılıyor (iki ayrı ölçüm: `profil2.py` 105.553 / 3.719, `profil.py` 69.485 / 1.829; sayıya güncelleme ve karar çağrıları da dahil). Çoğu aday tablosundan: her (drone, lider) çifti için hem güvenli hem gergin relay. İkisi yalnız aralıkta ayrışır; düğüm havuzu ve `anchored_nodes` ortak.

Denenip önerilmeyen:
- **Özellikleri yalnız olayı olan drone'lar için hesaplamak.** Ölçüm (`olc6.py`, 3.552 karar adımı): özellik + ağ süresi 2,22 ms'den 1,79 ms'ye (%19). Beklenenden az, çünkü maliyetin çoğu drone sayısından bağımsız. Sonuç birebir de değil: en büyük |Q farkı| 1,9e-4; 3.552 adımın 4'ünde sıradaki drone değişiyor. Kazanç küçük, altın testleri bozar.

Birebir kalan ve önerilen küçük işler:
- Darboğaz/MST tekrarını kaldırmak (Bölüm 3.2). `bottleneck_edge` + `pairwise_distances` bölüm süresinin yaklaşık %7,5'i; dörtte üçü kalkarsa yaklaşık %5 kazanç. Tahmin.
- Relay noktasında güvenli/gergin çifti için ortak hesap. Yaklaşık %5. Tahmin.
- İkisi birlikte bölüm süresinde yaklaşık %10. Eğitimde duvar saatine etkisi %5'in altında (bölüm aşaması %43 ve öğrenici sınırlayıcı). Test tablosu koşularında (yalnız bölüm oynatma) etkisi doğrudan yaklaşık %10.

### 4.4 Bellek
- Ana süreç 300.000 geçişle 1,8 GB (`ps`, 23:30). Yani geçiş başına yaklaşık 6 KB.
- Ölçülen veri boyu (5 drone ağırlıklı 1.829 geçiş): ortalama 4.586 bayt; bunun yaklaşık %70'i aday tablosu (ortalama 17,8 aday × 47 sütun × 2 bayt, şimdiki ve sonraki durum için).
- İşçi başına yaklaşık 265 MB.
- İki eğitimin toplamı yaklaşık 5,5 GB. 24 GB'lık makinedeki baskının çoğu eğitim dışından geliyor.
- Hafızayı 600.000'e çıkarmak koşu başına yaklaşık 1,8 GB ekler. Tek eğitim koşarken uygulanabilir.
- İşçiden ana sürece aktarım ucuz: 1.829 geçiş için yazma 21,8 ms, okuma 11,7 ms.

---

## 5. Davranışı bozmadan yeniden düzenleme

### 5.1 Güvence: altın çıktılar
Önkoşul ölçüldü: aynı bölüm aynı tohumla iki kez oynatıldığında bölüm satırı ve üretilen geçişlerin özeti birebir aynı (`profil.py`: 167 geçiş, özet `ff5361808290bd9a`, iki koşuda da).

Mevcut testlerin durumu (bugünkü kodla, değişiklik yapmadan koşuldu): `tests.test_d34` + `tests.test_agent` 18 test, 12,8 sn, hepsi geçti. `tests.test_v6` 35 test, 13,0 sn, hepsi geçti. `test_simulation` ve `test_worlds` koşulmadı.

Yeniden düzenlemeden **önce**, bugünkü kodla şu beş altın çıktı üretilip `tests/golden/` altına yazılır:

| | Ne dondurulur | Neyi yakalar |
|---|---|---|
| G1 | Sabit (koşul, harita, tohum, ε, ağırlık) listesi için: adım adım konumların özeti, bitiş, adım, ziyaret, ödül vektörü, üretilen geçişlerin özeti. Hem `lr3` `val_0056000.pt` hem küçük rastgele ağ ile; 2, 3, 5 drone; ground var/yok; tek/çoklu; ε = 0 ve 0,05 | Karar, olay, ödül, özellik, motor bağlantısı |
| G2 | G1'den alınan sabit geçişlerle 20 güncelleme: kayıp dizisi ve ağırlık özeti | Öğrenici, `collate`, hedef hesabı |
| G3 | Tezde anılacak her kayıt dosyası için sabit bir durumda Q değerleri | Eski kayıtların yüklenebilirliği |
| G4 | G1 bölümlerinin karar kaydı ve bu kayıttan zorla yeniden oynatma | `tools/replay.py` yolunun `s_tam` ayarında da birebir olduğu |
| G5 | Küçük pilot koşusu (32 bölüm, 2 işçi, 2 doğrulama haritası): `bolumler.csv` ve `val.csv` (süre sütunları hariç) ile son ağırlıkların özeti | Eğitim döngüsünün tamamı |

Notlar:
- G5'in çok iş parçacıklı ana süreçle iki koşuda birebir çıktığı **doğrulanmadı**. İlk iş, değişiklik yapmadan iki kez koşup karşılaştırmak.
- Özetler makineye ve kitaplık sürümüne bağlıdır; torch ve numpy sürümü altın dosyaya yazılmalı.
- `tools/replay.py` bugün pilot koşularını oynatamıyor (Bölüm 2). Mevcut zorla oynatma testi (`tests/test_agent.py:133-160`) yalnız varsayılan (her adım karar, v2) ayarı sınıyor. G4 bu boşluğu kapatır.
- Zorla oynatmada olaylar çalışmaz (`model.py:286`): yörünge ve bölüm ödülü birebir çıkar, geçişlerin bölünmesi çıkmaz. Geçişler G1 ile korunur.

### 5.2 Kayıt dosyalarının yüklenebilirliği
Değişmemesi gerekenler:
- Ağ modüllerinin adları (`goal_enc`, `uav_enc`, `obs_enc`, `cand_enc`, `obs_proj`, `cand_proj`, `head_norm`, `head`). Ağırlık anahtarları bunlardan türüyor.
- `AgentConfig` alan adları ve varsayılanları. Bir alan silinecekse `from_dict` eski kayıtta o alan varsayılandan farklıysa hata vermeli; sessizce atmamalı.
- `OBSERVATION_VERSION = 12` ve gözlem/aday sütun sırası.
- `cand_cols` sırası.

### 5.3 Adım sırası
Her adımdan sonra G1–G5 ve mevcut 53+ test koşar. "Birebir" yazan adımda tek bir özet değişirse adım geri alınır.

| # | Adım | Birebir mi | Risk | İş |
|---|---|---|---|---|
| 0 | Bugünkü ağacı commit et ve etiketle. Altın çıktıları üret. | — | Yok | 0,5 gün |
| 1 | **Ayar koruması:** devamda kayıt ile `config.json` farklıysa dur; dal açma yalnız `widen_learner` ile; log `learner.cfg`'den. `widen_learner` sütunları ada göre eşlesin. | Doğru koşular için evet | Düşük | 0,5 gün |
| 2 | Test tablosu: v3 ödül sütunu, sabit tur, satıra harita özeti ve model özeti. | Bölüm davranışı evet; tablo biçimi değişir | Düşük | 0,5 gün |
| 3 | Yedi yardımcıyı `experiments/ortak.py`'ye taşı; eski eğiticileri ve betikleri `arsiv/`'e taşı. | Evet | Düşük (içe aktarma yolları) | 0,5 gün |
| 4 | `getattr(cfg, ...)` → doğrudan alan (43 yer). Kullanılmayan içe aktarımlar ve `unvisited`. | Evet | Çok düşük | 2 saat |
| 5 | `VARIANTS` kalıtımla; çözülmüş sözlükler dondurulmuş JSON ile test edilir. | Evet | Çok düşük | 2 saat |
| 6 | Ödülü `algorithms/odul.py`'ye saf işlev olarak taşı (durum: önceki gerginlik, toparlama sayaçları). D62 başlangıcı için ayrı alan (`v3_stretch_from`, varsayılan = `v3_tension_from`). | Evet | Orta: ödül sırası ve kayan nokta toplama sırası korunmalı | 1 gün |
| 7 | `build_plan`'ı üçe böl: seçim, geçiş kaydı, plan yazımı. | Evet | Orta: rastgele sayı tüketim sırası korunmalı | 1 gün |
| 8 | Graf bilgisini tek yerde hesapla (özellik ailesi ve ödül ailesi ayrı). Relay noktası için tek işlev, bugünkü üç davranışı bayrakla koruyarak. | Evet | Orta: Prim sırası ve eşitlik bozma aynı kalmalı | 1 gün |
| 9 | Ölü dallar: v2 ödülü ajandan, `max_goal_candidates`, bütçe kesmesi, yerel öğrenme; karar verilirse D50/D55/D56/D57. | `s_tam` yolu için evet | Düşük; eski kayıtlar G3 ile denetlenir | 0,5 gün |
| 10 | **Davranış değişiklikleri (ayrı karar, yeni D numarası, yeniden eğitim):** relay noktasında aday ile güncellemeyi eşitlemek (1.3); karar sırası (1.4); üst üste binen eğitim döngüsü (4.1); hafızanın diske yazılması (1.6). | Hayır | Yüksek: sonuçları değiştirir | 2–3 gün + koşu |

Sıra gerekçesi:
- 1 ve 2 en öne, çünkü sonraki her ablasyon kolu ve her tablo bunlara dayanıyor.
- 3–5 mekanik; sonraki adımların okunmasını kolaylaştırır.
- 6–8 asıl sadeleştirme; altın çıktılar olmadan yapılmamalı.
- 10'daki hiçbir şey 0–9 ile karıştırılmamalı. Karışırsa "sonuç değişti, neden?" sorusu yanıtlanamaz.
- Son tohumlar ve ablasyonlar, 10'daki kararlar verilip protokol dondurulduktan **sonra** başlamalı. Aksi halde kollar farklı kodla koşmuş olur (bugünkü D61/D62 sorununun tekrarı).

### 5.4 Kullanıcı kısıtlarına uygunluk
Bu plandaki hiçbir adım kural tabanlı bağlantı koruma, veto, eylem maskesiyle güvenlik, hiyerarşi ya da drone'a özel ödül eklemez. D55/D56 için öneri tam tersine kaldırmaktır. Karar sırası (1.4) bir davranış kuralı değil; yine de hakem rolünün onayına bırakılmalı.

---

## 6. Ölçüm betikleri

Hepsi `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/` altında; tek süreç, dosya yazmaz.

| Betik | Ne ölçer |
|---|---|
| `ck_cfg.py`, `ck_cfg2.py`, `ck_all.py` | Kayıttaki ajan ayarı ile `config.json` karşılaştırması (iki kol ve tüm koşular) |
| `val_ozet.py` | Üç kolun doğrulama eğrisi |
| `hiz.py` | Tur başına süre dökümü, koşul başına bölüm süresi |
| `profil.py` | cProfile, belirlenimcilik, geçiş boyu |
| `profil2.py` | Profil yükü olmadan döküm, olaylı drone sayısı, güncelleme süresi |
| `olc3.py` | Karar bekleme süresi, relay formül farkı, başlangıç gerginliği |
| `olc4.py` | `widen_learner` sütun tuzağı, düz/dolgulu öğrenme adımı |
| `olc5.py` | Öğrenme adımı dökümü, yığın boyu |
| `olc6.py` | Yalnız olaylı drone için özellik: eşdeğerlik ve hız |
| `varyant.py` | `VARIANTS` kalıtım ağacının birebirliği |

---

## 7. Açık sorular

1. D62 gerçekten denenecek mi? Denenecekse 20.108 yedeğinden mi, sıfırdan mı? Bugünkü `gerg` kolu D62'siz olduğu için karşılaştırma kolu olarak yeniden adlandırılmalı.
2. Tezin ablasyon listesi nedir? Hangi bayrakların kalacağı buna bağlı (Bölüm 2).
3. D50, D55, D56, D57 kodu arşive alınsın mı?
4. Bir tur gecikmeli eğitim döngüsü son koşuların protokolü olarak kabul edilir mi?
5. Karar sırasının değiştirilmesi (en uzun bekleyen önce ya da aynı adımda herkes) kullanıcı kısıtları içinde sayılır mı?
6. Relay noktasında aday ile güncellemeyi eşitlemek hangi yöne yapılacak: aday da alt ağacı dışlasın mı, güncelleme dışlamasın mı?
7. `docs/3_YAPI_NASIL_ISLIYOR.md` nerede? Diskte yok.
