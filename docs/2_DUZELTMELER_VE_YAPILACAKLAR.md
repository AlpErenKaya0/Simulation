# 2 — Düzeltmeler ve yapılacaklar

> **Bu belge ne?** Neyin bozuk olduğu, neyin nasıl ve neden düzeltildiği, ve bundan sonra ne yapılması gerektiği. Projeyi devralan kişi ya da model (Claude/Fable) **önce Bölüm 1–4'ü** okumalı; oradaki kararlar bağlayıcıdır.
>
> **Eş belge:** [1_PROJE_VE_GECMIS.md](1_PROJE_VE_GECMIS.md) — yapının nasıl çalıştığı ve tüm geçmiş. Yayın planı: [YAYIN_YOL_HARITASI.md](YAYIN_YOL_HARITASI.md).
>
> **Son güncelleme:** 21 Aralık 2026. Birleştirilen belgeler: `docs/MIMARI_V2.md` §6 ve `docs/BILIMSEL_INCELEME.md` (asılları `docs/arsiv_belgeler_2026-12-21.zip`).

## İçindekiler

1. Durum ve asıl sorun
2. Bağlayıcı kullanıcı kararları (21 Aralık 2026)
3. Yapılacaklar: v6 tasarımı
4. Küçültülmüş ızgara, eşikler ve fizibilite
5. Kodda iyileştirilebilir yapılar
6. Daha önce düzeltilenler (kronolojik)
7. Denenip bırakılanlar ve dersleri
8. Devralan için çalışma kuralları
- Ek A: Bağımsız kod incelemesi (9 Aralık 2026)
- Ek B: Bilimsel inceleme (14 Aralık 2026)

---

## 1. Durum ve asıl sorun

Görülmemiş test haritalarında başarı %38–43'te takıldı (belge 1, §0.3). Dört farklı eğitim düzeni (iterasyonlu, müfredatlı, bütçeli, kademeli) aynı duvara çarptı; sorun eğitim süresi ya da düzeni değil, **karar yapısı ve ödül**:

1. **Kilitlenme.** Lider hedefi ziyaret edince boşa (Free) düşer. Free drone'un hareketi yoktur; Slave ise lideri 0,8 × eşikten uzaklaşmadıkça kıpırdamaz (`engine._advance_uavs`). Kimse hareket etmez. Ölçüm (14 Aralık, ε = 0): zaman aşımıyla biten bölümlerde adımların %72–82'sinde hiçbir drone hareket etmiyor.
2. **Durmak bedava.** Durmak kopmayı imkânsız kılar. Ödül v3'te tüm bölüm boyunca durmanın bedeli −2,5 (adım −1,5 + zaman aşımı −1), kopmanın bedeli −3. Model "koru" demeyi öğrenir.
3. **Her adımda karar.** Bölüm ~3000 adım; her drone her adımda seçim yapıyor. Başarısız bölümlerde drone'lar 2 adımda bir fikir değiştiriyor (başarılılarda 7 adımda bir).
4. **Zincir kurmak sıralı bir ekip işi**, ama drone'lar aynı anlık görüntüden puanlanıyor; sonraki drone öncekinin seçimine göre yeniden puanlanmıyor.
5. **Relay kuralında iki kusur** (§3.4).

Görevler çözülebilir: geometrik fizibilite testinde imkânsız koşul çıkmadı (10 Aralık). Sorun öğrenmede.

---

## 2. Bağlayıcı kullanıcı kararları (21 Aralık 2026)

| # | Karar | Not |
|---|---|---|
| K1 | **Yalnızca RL.** Kural tabanlı hiçbir şey eklenmez. Forklanan algoritmalar (`algorithms/current.py`, `greedy.py`) değiştirilmez ve kullanılmaz | "Zinciri kural kursun, ağ görev atasın" önerisi **reddedildi**: zinciri ağ kendisi öğrenecek |
| K2 | **Bağlantı kural/veto ile korunmaz.** Kopma bölümü bitirmeye devam eder; kopmamayı ağ ödülden öğrenir | Hareket vetosu önerisi **reddedildi** |
| K3 | **Olay bazlı karar.** Her adımda karar (D6) yerine, yalnızca bir olay olduğunda karar | Kabul edildi |
| K4 | **Durmaya ceza verilebilir** | Kullanıcının önerisi |
| K5 | **Risk eşiği fikri** (örnek değerlerle): bağ gerginliği ~%80'i geçince riskli drone'un Slave/Relay olması daha iyi ödül getirir; ~%90'ı geçmek bir karar olayıdır | Kullanıcı "örnek olarak" dedi; değerler pilotla belirlenecek |
| K6 | **Aynı hedefe iki lider gidebilir.** İlk varan ziyareti yapar, ikisi de boşa düşer. Zaten seçilmiş hedefe gitmek ek ödül getirmez | Bugün motor ve geçerlilik maskesi bunu engelliyor; kaldırılacak |
| K7 | **Relay kuralındaki iki kusur düzeltilecek** (§3.4) | |
| K8 | **Tek model.** "Koşul başına ayrı hafıza" fikrinden vazgeçildi | D1 geçerli |
| K9 | **Kural tabanlı algoritma tablolarda yok** | Gerekçe: bizim çalışmamız değil, forklandı. Tekrar önerilmeyecek |
| K10 | **"Rüzgâr" adı "yavaş bölge" olacak** | |
| K11 | **Ablasyon yapılacak** | Hiçbir tasarım kararı şimdiye dek tek başına sınanmadı |
| K12 | **3 tohum için ızgara küçültülebilir.** Şartlar: belgeye yazılır; fizibilite ölçülür; imkânsız durum içermeyecek şekilde tasarlanır | §4 |
| K13 | **Eşik 500 ana koşuda kalır**; küçük ızgara için makul eşikler tanımlanır | §4 (yorumum; teyit edilmeli) |
| K14 | Yayın yol haritası ayrı dosya olarak kalır; diğer belgeler iki dosyada birleşir | Yapıldı |

Daha önceki ve hâlâ geçerli ilkeler: dürüst sonuç; eğitim/test haritaları ayrı; adil, göreve özgü zaman sınırı; tekrarlanabilirlik; attention yok (Deep Sets); roller ve hareket kuralları (lider, slave 0,8, relay orta noktası) kalır; eğitilen modelin soy ağacı kayıt altında.

---

## 3. Yapılacaklar: v6 tasarımı

> **Durum (21 Aralık 2026, akşam):** §3.1–3.5 kodlandı (D36–D39), hepsi `AgentConfig` bayrağıyla açılıp kapanıyor; bayraklar kapalıyken eski davranış birebir aynı (61 test geçiyor). Pilot eğitici ve `val` bölümü yazıldı (D40). `runs/pilot_v6` ve `runs/pilot_eski` koşuyor. **Sıradaki iş:** pilot sonucunu oku (`runs/pilot_v6/val.csv`, `egitim.log` içindeki DOGRULAMA satırları), §3.8'deki ölçütle karşılaştır; tutarsa ablasyonlar (`train_pilot.py --variant v6_olaysiz` vb.), sonra §4. Tutmazsa §3.6–3.7.
>
> **Pilot 1 sonucu (`runs/pilot_v6`, 18.000 bölüm, 50 dk):** doğrulama başarısı %10–27 arasında düz, kopma %70–88, hareketsiz adım %43 → %20. Durma cezası kilitlenmeyi kırdı ama ağ erken kopmaya kaçtı (ortanca kopma anı sınırın %18'i): tüm bölüm durmak −8,5, kopmak sabit −3 idi. Eski yapı (`runs/pilot_eski`) aynı koşullarda %0–3 başarı, hareketsiz adım %85.
>
> **Pilot 2–3 sonucu (21 Aralık gece).** Hepsi aynı 6 koşul, `val` haritaları, ε = 0:
>
> | Koşu | Eklenen | Son başarı | Kopma | Zaman aşımı | Not |
> |---|---|---|---|---|---|
> | `pilot_eski` | (bugünkü yapı) | %0–3 | %30–47 | %52–70 | Hareketsiz adım %85; 3.108. bölümde durduruldu |
> | `pilot_v6` | D36–D39 | %10–27 | %70–88 | %0–13 | Erken kopmaya kaçış |
> | `pilot_v6b` | + D41 | %22–30 | %57–72 | %7–15 | Kopma biraz düştü, öğrenme yok |
> | `pilot_v6c` | + D42 | ~%13 (6.600. bölümde) | %58 | %28 | Eşzamanlı lider kalktı, başarı aynı |
> | `pilot_v6d` | + D43 | koşuyor (22:29) | | | |
>
> **Teşhis (`pilot_v6c` modeli adım adım izlendi, en kolay koşul):** Başlangıç doğru (bir lider, diğerleri ardışık adımlarda takipçi, yakın hedefler ziyaret ediliyor). Ground'a 200–240 px uzaktaki hedef kaldığında kimse lider olmuyor; drone'lar 50 adımda bir boşta duran birbirlerine slave/relay olup süreyi bitiriyor. O andaki Q'lar −6…−9 ve seçenekler arası fark ~0,2: ağ o durumdan başarıyla çıkan örnek görmemiş. Mevcut ödülde denemek, ancak başarma olasılığı ~%25'in üstündeyse beklemekten iyi. **Ceza oranı tek başına çözmüyor:** kopma ucuzken deneyip kopuyor, pahalıyken denemiyor.
>
> **Uzak hedefi zorlaştıranlar:** (a) takipçi adaylarında bağ bilgisi yoktu → D43; (b) **lider hedef değiştirince ya da ziyaret yapınca motor ekibini dağıtıyor** (`engine._free_uav`, `uav.move_to_target`), diziliş her hedefte baştan kurulmak zorunda; (c) relay orta noktası 200 px ötesinde bir bağı mutlaka eşiğin üstüne çıkarıyor (3 drone, eşik 100). Bağlantı için önemli olan roller değil konumlardır; birden çok lider ve boşta duran drone da geçerli halkadır.
>
> **Kullanıcı onayladı (21 Aralık 23:25):** ekip dağılmasın (D45) ve kopma ek bedeli 3 → 1.
>
> **Kolay koşul kontrolü (`runs/pilot_karma`, v5'in %86–100 aldığı 8 koşul, varyant v6d, sıfırdan):** `val` başarısı %86–95. Yeni yapı kolay koşulları bozmuyor; rastgele başlatılmış ağ bile bu kümede %44 alıyor (3 koşulda %90), yani o koşullar bağlantı becerisini ölçmüyor.
>
> **Zor 6 koşulda son durum:** v6d (D43) %12–23; sabit takvimli müfredat (D44) eğitimde menzil büyüdükçe düşüyor. Kullanıcı isteğiyle uyarlamalı müfredat (D46) yazıldı.
>
> **Gece koşuları (21 Aralık 23:54'ten itibaren, kapak açık kalmalı):** `runs/gece_v6e` (zor 6 koşul, v6e + D46, en çok 9 saat) ve `runs/gece_kucuk` (432 koşul, v6e + D46, koşul başına 240 bölüm; pilotlar bitince kendiliğinden başlar). Fizibilite: `tools/fizibilite.py --split val --worlds 20` → `runs_fizibilite_val.log`.
>
> **Gece koşularının sonucu (22 Aralık 2026 sabah).** Hepsi `val` haritaları, tam menzil, ε = 0.
>
> | Koşu | Koşul kümesi | Bölüm | Son doğrulama | Not |
> |---|---|---|---|---|
> | `pilot_v6d_muf` | zor 6 | 18.000 | %28–42 | sabit takvimli müfredat (D44) |
> | `pilot_v6e` | zor 6 | 18.000 | %28–43 | + D45; ekip etkisi gürültü içinde |
> | `gece_v6e` | zor 6 | 114.025 (9 sa) | %50–58, 65.000. bölümden sonra düz | koşullar: 3 drone'lular %65–100; 5\|3 eşik 200 %50–65; 5\|3 eşik 100 %5–30; **5\|10 eşik 100 her doğrulamada %0** (menzil 0,70'te takıldı) |
> | `gece_kucuk` | küçük ızgara, 432 koşul | 103.680 (8,4 sa) | %33,0 → 68,9 → **73,8** → 71,7 → 68,9 | v4 aynı 432 koşulda (bench haritaları) %45,6 |
>
> **Küçük ızgara kırılımı (son doğrulama, koşul başına 3 harita; parantez içinde v4):** ground yok %83,8 (49,2), ground var %54,0 (41,9); eşik 100 %50,9 (12,9), 200 %63,7 (33,6), 500 %92,1 (90,2); drone 2 %86,1 (50,0), 3 %66,4 (42,4), 5 %54,2 (44,3); hedef 3 %79,2, 5 %73,1, 10 %54,4; tek %77,2, çoklu %60,6; dört ortam %67–70 (fark yok). Koşul bazında v6e 285 koşulda üstün, v4 47'de, 100 eşit. **Zayıf hücre:** ground var × eşik 100/200 × 3–5 drone: %0–28 (5 drone eşik 100: %0, v4 de %0). Uyarı: eğitim menzilleri koşu bitene kadar 0,50–0,65'te kaldı (tam menzilde hiç eğitilmedi), doğrulama 51.840'tan sonra düşüyor; v4 başka haritalarda ölçüldü.
>
> **Teşhis (22 Aralık, `gece_v6e` modeli, 20 `val` haritası):** 5 drone / eşik 100 / ground'lu koşullarda hedefler ground'dan eşiğin 3–4 katı uzakta (üst sınır 0,8 × 5 = 4 kat; 3 drone'da ortalama 2,06 / 2,4). Kopmaların çoğunda kopan halkanın bir ucu hareket eden lider, diğer ucu duran bir düğüm. **Koşul imkânsız değil:** elle yazılmış ideal zincir (lider hedefe; diğer drone'lar ground–lider doğrusunda eşit aralıklı, relay hedef noktasıyla) aynı haritalarda 5\|10 eşik 100'de 19/20, 5\|3 eşik 100'de 19/20 başarı veriyor, sürenin ~%33'üyle. Düz Lider←Slave←Slave zinciri ise 0/20 ve 6/20. **Sonuç: sorun eğitim süresi değil, eylem kümesi.** Relay kuralı yalnızca orta noktaya gidebildiği için ağ 4–5 halkalı eşit aralıklı zinciri ifade edemiyor. (Bu elle yazılmış zincir yalnızca fizibilite ölçümüdür; tabloya yöntem olarak girmez, K: kural tabanlı yöntem yok.)
>
> **D47 (22 Aralık, kullanıcı 22 Aralık 13:10'da ONAYLADI; bayrak varsayılan kapalı):** `AgentConfig.relay_spread`. Aynı liderin m relay'i taban düğüm–lider hattını m+1 eşit parçaya böler (m = 1 bugünkü orta nokta). Kimin relay olacağına yine ağ karar verir. Varyant `v6f`. Pilotlar: `runs/pilot_v6f` (sıfırdan) ve `runs/pilot_v6f_sicak` (`gece_v6e` ağırlıklarından), zor 6 koşul, 22 Aralık 10:06'da başladı.
>
> **`pilot_v6f` sonucu (22 Aralık 15:05, zor 6 koşul, sıfırdan, 70.000 bölüm):** doğrulama 12.000–29.000 arasında %78–89 (tepe %89,2 @19.200; `gece_v6e` %50–58), 5\|10 eşik 100 %0 → %65–95. **Sonra geriledi:** 40.000'den sonra %67–83, 5\|10 eşik 100 %15–55'e düştü; 3 drone'lu koşullar %80–100'de kaldı. Öğrenme oranı sabit ve en iyi model saklanmıyordu → `pilot.py` artık her doğrulamanın modelini `model/val_XXXXXXX.pt` olarak saklıyor (en iyi model `val` ile seçilir, `bench` ile raporlanır). Geç dönem gerilemesinin nedeni ayrıca incelenmeli (öğrenme oranı azaltma, hafıza dengesi). `pilot_v6f_sicak` (eski modelden devam) %52–58'de kaldı, 40.888'de durduruldu: eski kuralla öğrenilmiş model yeni kuralı kullanmıyor, sıfırdan eğitim gerekir. `runs/kucuk_v6f` (432 koşul, v6f, 129.600 bölüm, menzil 0,5 başlangıç / 0,1 basamak / 20 pencere) 13:11'de başladı.
>
> **`kucuk_v6f` ara durumu (22 Aralık 18:30, 77.760 bölüm):** doğrulama %33,3 → 70,8 → 73,1 → 73,1 (gece v6e %68,9); 311/432 koşul menzil 1,0'da. Ground'lu dar hücreler açılmadı: eşik 100 × 3 drone %19, × 5 drone %6; eşik 200 × 3 drone %36, × 5 drone %17. Yorum: kural yeterli (pilot gösterdi) ama zor koşullara düşen tekrar on kat az → D48 odaklı seçim. `runs/kucuk_v6f_odak` (`kucuk_v6f` modelinden devam, `--focus 0.7`, 150.000 bölüm, en çok 11 sa) `kucuk_v6f` bitince kendiliğinden başlar.
>
> **`kucuk_v6f` bitti (22 Aralık 20:56, 129.600 bölüm):** doğrulama %33,3 → 70,8 → 73,1 → 73,1 → 72,5 → **72,9** (51.840'tan sonra düz). `runs/kucuk_v6f_odak` 21:12'de başladı.
>
> **Zayıf bölge teshisi (22 Aralık akşam, `tools/teshis/zayif_bolge.py`; 72 ground'lu koşul × 8 `val` haritası, `kucuk_v6f` ~86.000. bölüm modeli; 'ideal' = elle eşit aralıklı tek zincir, yalnızca fizibilite):** eşik 100: 2 drone ideal %100 / model %99; 3 drone %90 / %32; 5 drone %71 / %2. Eşik 200: %98 / %85; %90 / %38; %85 / %36. Bulgular: (1) kopma anında lider ground'dan ortalama 1,5 × eşik uzakta, yani menzil ucunda değil yolun başında kopuyor; (2) aynı anda ortalama 2,4 (3 drone) ve 3,3–4,4 (5 drone) lider var; en sık kopan halkalar Ground–Lider 64, Lider–Relay 36, Ground–Slave 34, Lider–Lider 34; (3) başarı hedef sayısıyla geometrik düşüyor (3 hedef %50 → 10 hedef %9–12; hedef başına ~%79 güvenilirlik, 0,79¹⁰ ≈ %10), yani hata geçiş başına sabit ve birikiyor; (4) 5 drone'lu ground'lu 48 koşulun hiçbiri eğitimde menzil 1,0'a ulaşmadı; en uzak hedef / (N × eşik) < 0,6 iken model %46, > 0,7 iken %3–7; (5) ideal zincir de 5 drone / eşik 100 / 10 hedefte %56, duvarlıda %75 (duvarsız %93): tavan %100 değil. Açık sorular: çok liderli davranışın kaynağı (kolay koşullardan genelleme mi, ödül mü), başarı yanında kapsama ve hedef başına güvenilirlik raporlanması, menzil katsayısı 0,8.
>
> **`kucuk_v6f_odak` (D48, 22–23 Aralık):** doğrulama %72,9 → 71,5 → 75,8 → **76,2** (45.000 bölüm); 55.000 civarında durduruldu (sürdürülebilir; modeller `model/val_*.pt`). Zayıf hücreler açılmadı (ground var: eşik 100 × 5 drone %0–6, × 3 drone %11–36; eşik 200 × 3 drone %11–36, × 5 drone %11–35). Odak zayıf kaldı: en zor hücre bölümlerin %12'sini aldı (eşit dağıtımda %5,6); ağırlık formülü keskinleştirilmeli. Bu hücre iki koşuda toplam ~10.800 bölüm gördü ve açılmadı → "yalnızca tekrar eksik" açıklaması zayıfladı.
>
> **Kullanıcı kararları (23 Aralık 00:30):** (1) lider sayısı zorunluluk değil, kural tabanlı sınır YOK; (2) ağa ekip bilgisi verilsin → D49; (3) kopma cezasını büyütmek / ziyaret ödülünü küçültmek yerine, bağlantı tehlikeye girdiğinde (darboğaz > %90) onu ayakta tutan hareket ödüllendirilsin; bu ödül sağılsa bile görevi son anda bitirmekten az kalsın ve tablolarda ayrı pay olarak gösterilsin → D50. Varyantlar `v6g` (D49 + D50) ve `v6g_bilgi` (yalnız D49).
>
> **Karşılaştırma koşuları (23 Aralık 00:38):** `runs/orta_v6f`, `runs/orta_v6g_bilgi`, `runs/orta_v6g`; koşul kümesi `orta` (küçük ızgaranın 96 koşulluk dengeli alt kümesi: kolay çoğunluk + zayıf bölge), 48.000 bölüm, odak 0,5, 3'er işçi. Bakılacak: ground var × eşik 100/200 hücreleri ve aynı andaki lider sayısı (`tools/teshis/zayif_bolge.py`).
>
> **Sıradaki iş:** (1) `pilot_v6f*` 5 drone'lu eşik 100 koşullarını açıyor mu (`tools/durum.py pilot_v6f pilot_v6f_sicak`, 2. ve 6. sütun). (2) Açıyorsa kullanıcı onayıyla küçük ızgara v6f ile yeniden; açmıyorsa relay adayına "ground tarafı / lider tarafı" gibi daha açık bir seçenek ya da makalenin kapsamını daraltma. (3) Küçük ızgarada menzil basamağı çok yavaş (koşul başına 240 bölümde 0,35 → 0,65): bölüm sayısı ya da basamak büyütülmeli. (4) Ablasyonlar kazanan varyanta göre yeniden tanımlanacak.
>
> **Durumu görmek:** `.venv/bin/python tools/durum.py`
>
> **İlk hız ölçümü (eğitimsiz ağ, küçük örnek):** olay bazlı yapıda 0,31 ms/adım, eski yapıda 1,22 ms/adım; drone-adım başına 0,13 karar anı.

Sıra önemlidir. Her madde `Bölüm B`ye (belge 1) yeni bir D kararı olarak yazılır (D36'dan başlayarak) ve öncesi/sonrası küçük ölçümle doğrulanır. Gözlem ya da aday boyutu değişince `OBSERVATION_VERSION` artar; eski modeller açılamaz (ya da `widen_learner` ile sıfır ağırlıkla genişletilir).

### 3.1 Olay bazlı karar (K3)

**Ne:** Drone yalnızca bir olay olduğunda seçim yapar. Olaylar arasında rolünü kurallarla yürütür; "koru" o aralıkta örtük olarak geçerlidir.

**Olay listesi (öneri):**
- drone'un kendi görevi bitti (lideri hedefi ziyaret etti, lideri boşa düştü, relay noktasına vardı);
- herhangi bir hedef ziyaret edildi ya da bekleme süresi dolup yeniden serbest kaldı (çoklu ziyaret);
- drone'un bir bağı risk eşiğini geçti (§3.3);
- son karardan beri N adım geçti (emniyet zamanlayıcısı; öneri N = 50).

**Nerede:** `algorithms/model.py: build_plan`. Bugün her adımda tüm drone'lar için aday puanlanıyor. Geçişler zaten parça parça kapanıyor (`_close`, `keep_chunk = 10`, n-step); değişecek olan parçanın **ne zaman** açılıp kapandığı: olayda kapanır, olayda açılır. `keep_chunk` yerini olay listesine bırakır.

**İndirim:** γ parça uzunluğuyla (γ^k) uygulanmaya devam edebilir; alternatif karar başına sabit γ (ör. 0,99). Pilotta ikisi denenir.

**Neden:** Ufuk ~3000 seçimden bölüm başına onlarca seçime iner; çırpınma yapısal olarak biter; değişim cezasına (switch) gerek kalmayabilir.

**Dikkat:** `tools/replay.py` karar kaydına dayanır (adım, drone, sıra); olay bazlı yapıda kayıt biçimi aynı kalmalı ki yeniden oynatma bozulmasın. Keşif: ε artık karar başına uygulanır; `explore_keep_prob = 0,99` (her adım karar varsayımıyla seçilmişti) yeniden ayarlanmalı.

### 3.2 Kilitlenmeyi ödülle kırmak: durma cezası (K2, K4)

Veto yok; kopmamayı ağ öğrenecek. Bu yüzden durmanın bedava olması ödülle giderilmeli.

**Öneri:** Ziyaret edilecek hedef varken **hiçbir drone'un hareket etmediği** adıma ayrı bir ceza (yeni Q bileşeni `stall` ya da adım bileşeninin içinde). Zaman cezasından ayrı tutulmalı.

**Oran mantığı (pilotla doğrulanacak):**
- Tüm bölüm boyunca durmanın toplam bedeli, kopmanın bedelinden **büyük** olmalı (bugün −2,5 < 3; durmak kopmaktan iyi görünüyor).
- Ama "erken kopmak beklemekten ucuz" tuzağı (D22'de düzeltilen) geri gelmemeli. Çözüm: ceza **süreye** değil **hareketsizliğe** bağlanır. Güvenli biçimde hareket eden ekip bu cezayı ödemez; cezadan kaçmanın yolu kopmak değil hareket etmektir.
- Başlangıç önerisi: durma cezası toplamı (tüm bölüm durulursa) = 2 × kopma cezası. Kopma cezası kalan iş kadar büyümeye devam eder.

**Bilinen risk:** Ağ, cezadan kaçmak için "yerinde salınmayı" öğrenebilir (hareket var, ilerleme yok). Bunu yaklaşma potansiyeli (Φ) ve §3.1'deki emniyet zamanlayıcısı sınırlar; pilotta ölçülecek metrik: "ilerleme olmayan adım oranı".

**Free rolü:** K1 gereği Free'ye kural tabanlı hareket eklenmeyecek. Bunun yerine: lider ziyareti yapınca ekibin tamamı için karar olayı doğar (§3.1), böylece "herkes işsiz" durumu bir karar anıyla başlar; ağ orada durmayı seçerse cezasını öder.

### 3.3 Risk eşiği: olay + ödül (K5)

**Olay:** Bir drone'un ağa bağlandığı halka (MST'deki üst halkası ya da darboğaz kenarının ucu olması) eşiğin ~0,9'unu geçince o drone ve halkanın öbür ucu için karar olayı. Gözlemde 0,9 alarmı zaten var (`MARGIN_ALARM_RATIO`).

**Ödül:** Riskli halkayı gevşeten karar ödüllenir. Uygulama önerisi: potansiyel tabanlı, Φ'ye −λ · max(0, darboğaz/eşik − 0,9).

**Önemli ders (D34):** Aynı fikir v4'te 0,8 eşiğiyle denendi ve **zarar verdi** (ground'suz eşik 50: %83 → %3). Neden: Slave kuralı zaten 0,8 × eşikte durur; sağlıklı bir zincir doğal olarak 0,8'de gerilidir ve ceza zincir kurmayı cezalandırdı. Bu yüzden ödül eşiği Slave dinlenme mesafesinin (0,8) **üstünde** başlamalı (0,9) ve küçük bir λ ile pilotta sınanmalı. Kullanıcının verdiği %80/%90 değerleri örnekti.

### 3.4 Relay kuralındaki iki kusur (K7)

1. **Yanlış düğüme bakıyor.** `reinforcementagent.py: compute_relay_point` relay noktasını "lider ile, liderin ekibi dışındaki **en yakın** düğüm" arasına koyar. O düğümün ağın geri kalanına (ground varsa ground'a) bağlı olması aranmaz. **Düzeltme:** aday düğümler, çapaya (ground; yoksa en büyük bağlı bileşen / MST merkezi) bağlı bileşendeki düğümlerle sınırlanır; en yakını seçilir. `chain_structure` çapayı zaten hesaplıyor.
2. **Takipçili relay güncellenmiyor.** `model.py: _dynamic_relay_updates` arkasında Slave/Relay olan relay'i atlıyor (`continue`). Sebep: güncelleme `_free_uav` çağırıp ekibi dağıtıyor. **Düzeltme:** relay noktasını ekibi dağıtmadan güncelleyen bir yol (`RelayAssignment`'ın "yalnızca nokta güncelle" biçimi ya da motor tarafında `target_position`'ı doğrudan değiştiren atama) ve atlamanın kaldırılması.

Bunlar yeni kural değil, var olan relay kuralının (D10) kusur düzeltmesidir. Ölçüm: 5–10 drone'lu ground koşullarında öncesi/sonrası. `VirtualRoles` da aynı fonksiyonu kullanır; ikisi birlikte değişmeli ve `test_agent.py`'deki rol tutarlılık testi (ajan–motor 0 uyuşmazlık) geçmeli.

### 3.5 Aynı hedefe iki lider (K6)

- Motor: `engine._apply_goal_assignment` ve `VirtualRoles.valid` "başkasına atanmış hedefe atama yok" kısıtını kaldırır. `tests/test_simulation.py: GoalInvariantTests` buna göre güncellenir.
- İlk varan ziyareti yapar; hedef `Visited` olunca ona giden diğer lider(ler) ve ekipleri boşa düşer → karar olayı.
- Ödül takım ödülüdür; ikinci liderin varması ek ödül getirmez. Aday özelliklerinde "hedefe başka drone'un uzaklığı" ve "atanmış mı" zaten var; ağ gereksiz çift atamayı buradan öğrenebilir.
- Çoklu ziyarette bekleme süresindeki hedefe atama yasağı kalır.

### 3.6 Ödülün geri kalanı (v3'ten v6'ya)

`model.py: _reward_v3` içinde görülen zayıflıklar:
- **Değişim cezası** = 0,1 × ziyaret ödülü = 0,5/V. 60 ziyaretli görevde 0,008; yine görünmez. Olay bazlı kararda kaldırılabilir ya da sabit yapılır.
- **Yaklaşma potansiyeli** Φ = −(herhangi bir drone ile herhangi bir hedef arasındaki en küçük mesafe). Tek bir drone bir hedefe yakınsa diğerlerine sinyal kalmaz; hedef ziyaret edilince Φ sıçrar. Seçenek: hedef başına en yakın drone mesafelerinin ortalaması.
- **Zaman aşımı** sabit −1; bitirilmeyen işle orantılı değil (v2'de orantılıydı).
- **"En yakın hedef eki"** sürü ağırlık merkezine göre hesaplanıyor; uzun zincirde anlamı zayıf.
- **Kopma** sabit −3, görevin toplam ziyaret değeri 5: görevin başında kopmak ile sonunda kopmak aynı cezayı alıyor.

Hepsi tek seferde değiştirilmez (bkz. §7 dersleri). Öncelik: durma cezası (§3.2) → risk potansiyeli (§3.3) → diğerleri ablasyonla.

### 3.7 Sıralı puanlama (isteğe bağlı, pilot sonucuna göre)

Aynı olayda birden çok drone karar veriyorsa, sıradaki drone öncekinin seçimi uygulandıktan sonraki sanal durumdan yeniden puanlanır (`VirtualRoles` durumu zaten tutuyor; eksik olan özelliklerin o durumdan yeniden üretilmesi). Olay bazlı yapıda eşzamanlı karar sayısı azaldığı için maliyeti düşer.

### 3.8 Pilot ve ana koşu

1. **Pilot (1–2 gün):** 6 zor koşul (ground var; eşik 100 ve 200; 3 ve 5 drone; 3 ve 10 hedef; tek ve çoklu ziyaret karışık), sıfırdan eğitim, tek tohum. Karşılaştırma: aynı koşullarda bugünkü yapı. Başarı ölçütü önceden yazılır (öneri: bench'te ≥ %60 ve hareketsiz adım oranı < %10).
2. **Ablasyon (K11):** pilot koşullarında her değişiklik tek tek kapatılır: olay bazlı karar, durma cezası, risk potansiyeli, relay düzeltmesi, ayrıştırılmış Q (5 baş ↔ tek baş).
3. **Ana koşu:** küçültülmüş ızgara × 3 tohum (§4); sonra tam ızgara tek tohum (eşik 500 ve 50 dahil).
4. **Doğrulama seti:** `val` adlı üçüncü dünya bölümü eklenir (`worlds.derive_seed` bölüm adını tohumlar). Model seçimi yalnızca `val` üzerinde yapılır; `bench` yalnızca son rapor içindir. (v5'in başlangıç modeli bench skoruna göre seçildi; bu tekrarlanmamalı.)
5. **Karşılaştırma satırları (bizim kodumuz):** rastgele-geçerli politika (alt sınır) ve eğitimsiz ağ. Greedy isteğe bağlı; bağlantıyı gözetmediği için ölçüt değildir.

---

## 4. Küçültülmüş ızgara, eşikler ve fizibilite (K12, K13)

### 4.1 Öneri (kesinleşmedi; fizibilite ölçümünden sonra D kararı olarak yazılacak)

| Faktör | Tam ızgara (1280) | Küçük ızgara (3 tohum) | Gerekçe |
|---|---|---|---|
| Ortam | 4 | 4 | Dört ortam başarıyı az değiştiriyor ama makalenin iddiası |
| Ziyaret | tek, çoklu | tek, çoklu | |
| Ground | yok, var | yok, var | Asıl zorluk ground'da |
| Eşik | 50, 100, 200, 500 | **100, 200, 500** | Aşağıda |
| Drone | 2, 3, 5, 10 | **2, 3, 5** | 10 drone bölümleri çok uzun; makaleye girip girmeyeceğine kullanıcı karar verecek |
| Hedef | 1, 3, 5, 10, 20 | **3, 5, 10** | 1 hedef önemsiz; 20 hedef çoklu ziyarette 60 ziyaret |
| Toplam | 1280 | **432** | |

**Eşiklerin gerekçesi** (harita 960 × 760, köşegen ~1224 px, hız 5 px/adım):
- **50:** Bir adım eşiğin %10'u. Slave 40 px'de takip eder; kopmaya 10 px = 2 adım kalır. Kural tabanlı çözücü bile ground'lu koşullarda bölümlerin %47–94'ünde süreye takıldı (belge 1, Bölüm D). Küçük ızgaradan çıkarıldı; tam ızgarada "zorlu uç" olarak kalır, fizibilitesi ayrıca raporlanır.
- **100:** Kısıt her drone sayısında bağlayıcı (ground menzili 0,8 × N × 100 = 160–400 px).
- **200:** 2–3 drone'da bağlayıcı, 5 drone'da gevşek (menzil 320–800 px).
- **500:** Kısıt neredeyse hiç devreye girmez. **Kontrol koşulu** olarak kalır (K13): "kısıt olmadan görev ne kadar çözülüyor" sorusunu yanıtlar ve zor koşullardaki düşüşün kısıttan geldiğini gösterir.

Sonuçlar ayrıca "N × eşik / hedeflerin yayılımı" oranına göre de raporlanmalı (Ek B §2.10).

### 4.2 Fizibilite: imkânsız durum olmayacak

Kural tabanlı çözücü kullanılamayacağı için (K1) ölçüm algoritmadan bağımsız olmalı:

1. **Geometrik erişim (var: `tools/fizibilite.py`, H1):** her hedef, duvarları dolaşarak ve zincir menzili içinde erişilebilir mi.
2. **Zaman alt sınırı (var: H2, genişletilecek):** en uzak hedefe duvarı dolaşan yol / hız + bekleme süreleri ≤ sınır mı. **Eksik:** zinciri açma süresi ve yavaş bölgeler hesaba katılmıyor. Genişletme: zincirin en uzak hedefe uzanması için gereken toplam yol (N drone sırayla açılır) ve yavaş bölgede × 2 süre.
3. **Sonradan doğrulama:** eğitim bittiğinde, her (koşul, bench dünyası) çifti için "en az bir tohum/model en az bir kez başardı mı" tablosu. Hiç başarılmayan çiftler makalede ayrıca listelenir.

**Kural:** 1 ya da 2'den kalan (koşul, dünya) çifti ya ızgaradan çıkarılır ya da zaman sınırı formülü (κ = 2,5; +200) düzeltilir; hangisi yapıldıysa belgeye yazılır. Önceki ölçüm (10 Aralık, 30 bench dünyası, 21.600 çift): H1 = 0, H2 = 0 — ama zincir açma süresi dahil değildi.

---

## 5. Kodda iyileştirilebilir yapılar

İşaretler: **[D]** kodda görüldü / ölçüldü. **[H]** hipotez, ölçülmeli.

### 5.1 Karar ve eylem (`algorithms/model.py`)
- **[D]** Her adımda tüm drone'lar için tüm adaylar puanlanıyor (§3.1).
- **[D]** Karar sırası "en yüksek Q'lu drone önce"; sonraki drone yeniden puanlanmıyor, yalnızca geçersiz kalan adaylar eleniyor (§3.7).
- **[D]** Keşif: ε olasılıkla keşif, keşfin %99'u "koru". Olay bazlı yapıda yeniden tasarlanmalı.
- **[D]** `keep` her zaman ilk aday ve geçersiz durumda varsayılan seçim; "herkes Free + herkes keep" kilitlenmenin kod karşılığı.
- **[D]** `_dynamic_relay_updates` takipçili relay'i atlıyor (§3.4).

### 5.2 Ödül (`model.py: _reward_v3`, `reinforcementagent.py: team_reward`)
- **[D]** İki ödül sürümü (v2, v3) yan yana; `reward_version` ile seçiliyor. v6 gelince v2 kaldırılabilir ya da "eski" diye ayrılabilir.
- **[D]** §3.6'daki beş zayıflık.
- **[D]** Durmanın toplam bedeli (−2,5) kopmadan (−3) ucuz (§3.2).
- **[D]** Beş Q başı var ama v3'te `step` başına üç farklı şey yazılıyor: adım maliyeti, yaklaşma potansiyeli, zaman aşımı. "Her baş bir bileşeni açıklar" iddiası zayıflıyor; şekillendirme ayrı başa alınmalı.
- **[H]** Ayrıştırılmış Q'nun faydası hiç ölçülmedi (K11).

### 5.3 Gözlem ve ağ (`reinforcementagent.py`)
- **[D]** Aynı varlıklar üç kez kodlanıyor: en yakın K blok, kutupsal histogram, Deep Sets kümesi. Ablasyonla sadeleştirilebilir.
- **[D]** Slave/Relay adaylarında "bu rol beni nereye götürür ve sonrasında bağ ne kadar gerilir" bilgisi yok; lider adaylarında var (aday özelliği 27). Zincir kurmayı öğrenmek için en doğrudan eksik.
- **[D]** Zincir öznitelikleri (çapaya derinlik, yoldaki en gergin halka, üst halka) yalnızca gözlemde; aday tarafında yok.
- **[D]** Hafıza yok (yinelemeli katman ya da geçmiş kare). Duvar ve yavaş bölge yalnızca "gerçekleşen hareket" kanalından hissediliyor; ajan aynı duvara tekrar tekrar gidebilir.
- **[D]** Normalizasyon sabitleri eski ızgaraya göre (`MAX_UAVS_NORM = 20`, `MAX_GOALS_NORM = 100`, `MAX_EPISODE_STEPS = 12.000`); bugünkü ızgarada girdilerin çoğu dar bir aralıkta kalıyor.
- **[D]** Paylaşımlı parametreli bağımsız Q öğrenmesi; ortak eylem değeri (VDN/QMIX) ya da drone başına kredi yok. Hata değil; makalede varsayım olarak yazılmalı. (Yol haritasındaki 5. başlık.)
- **[H]** 386 bin parametre 1280 koşul için az olabilir; ölçülmedi. (Yol haritasındaki 2. başlık.)

### 5.4 Öğrenme döngüsü (`experiments/`)
- **[D]** Dört ayrı eğitici var: `training.py` (iterasyonlu, 880 satır), `mufredat.py`, `butceli.py`, `kademeli.py`. Son üçü büyük ölçüde aynı kodu tekrarlıyor. v6 için tek eğitici + yapılandırma daha güvenli.
- **[D]** `training.py`'deki adım bütçesi, kalibrasyon ve yeniden dengeleme kodu D26'dan beri ölü.
- **[D]** Doğrulama seti yok; eğitim içi başarı ε, öğrenme ve değişen dünyalarla karışık (§3.8).
- **[D]** v5'te tek bir uzun ömürlü işçi havuzu var; ağırlıklar dosyadan okunuyor. Çalışırken kod değiştirmek canlı süreci etkilemez ama devam eden koşuyu tutarsızlaştırır.
- **[D]** v5'in "son 50 bölümde %80" kapısı eğitim haritalarında ve ε = 0,05 ile ölçülüyor; iyimser ve gürültülü.
- **[D]** Replay: FIFO → kotalı rezervuar (D34) iyi çalıştı, korunmalı. Öncelikli örnekleme yok.
- **[D]** γ = 0,9995 adım başına; olay bazlı yapıda yeniden ele alınmalı (§3.1).

### 5.5 Motor ve ortam (`simulation_core/`)
- **[D]** Free'nin hareketi yok; Slave yalnızca > 0,8 × eşikte hareket eder (kilitlenmenin fiziksel kaynağı). K1 gereği kural eklenmeyecek; çözüm §3.1–3.2.
- **[D]** Drone'lar bir adımda **sırayla** hareket eder; sonuç drone sırasına bağlıdır.
- **[D]** Motor aynı hedefe iki lideri engelliyor (§3.5).
- **[D]** "Rüzgâr" adlandırması: `slow_zones.py` doğru adlı, ama koşul anahtarları (`duvarli_ruzgarli`), klasör adları ve tablolar "rüzgâr" diyor. Koşul anahtarını değiştirmek eski koşuların kayıtlarını okunamaz yapar; öneri: anahtar kalsın, **tablo ve makale etiketleri** "yavaş bölge" olsun (K10).
- **[D]** `wall_hits` çarpışma değil, duvar boyunca kayılan adım sayısı; etiketi düzeltilmeli.
- **[D]** Birimler piksel ve adım; fiziksel ölçek tanımı yok.
- **[D]** Zaman sınırı referansı duvarı, yavaş bölgeyi ve zincir açma süresini içermiyor; eşik 50 + ground'da dar (§4.2).
- **[D]** Çoklu ziyaret parametreleri (3 ziyaret, 100 adım bekleme) kullanıcı tarafından hiç teyit edilmedi.
- **[D] Eşik × drone sayısı: ground'lu hedefler menzilin ucunda (22 Aralık ölçümü).** Ground'lu koşullarda hedefler `0,8 × N × eşik` menzili içine yerleştiriliyor (`worlds.py: ground_reach`). 5 drone / eşik 100'de hedefler ground'dan eşiğin 3–4 katı uzakta (20 `val` haritasında en uzak hedef ortalama 3,74, en çok 3,97; üst sınır 4,0); 3 drone'da ortalama 2,06 / 2,4. Yani 5 drone'lu dar eşikte her hedef, bütün drone'ların neredeyse kusursuz bir zincir kurmasını ister; pay %1–7. Sonuç eşik × drone hücresine çok duyarlı: aynı ağ eşik 500'de %92, eşik 100 + ground + 5 drone'da %0 (D47 öncesi). Seçenekler: (a) menzil katsayısı 0,8'i düşürmek (ör. 0,6–0,7) ve bunu makalede yazmak; (b) olduğu gibi bırakıp sonuçları 'en uzak hedef / (N × eşik)' oranına göre raporlamak. Karar kullanıcıda; şimdilik (b).
- **[D] Fizibilite aracı bu darlığı görmüyor.** `tools/fizibilite.py` H1/H2 = 0 veriyor ama yalnızca geometriye bakıyor; 'hareket kurallarıyla bu zincir kurulabilir mi'yi ölçmüyor. 22 Aralık'ta elle iki kontrol yapıldı (betikler: `tools/teshis/zincir.py`, `lastik.py`, `iz.py`; `tools/fizibilite.py`'ye üçüncü ölçüt olarak taşınmalı): düz Lider←Slave zinciri 5\|10 eşik 100'de 0/20, eşit aralıklı ideal zincir 19/20. Yani 'geometrik olarak mümkün' ile 'eylem kümesiyle yapılabilir' ayrı şeyler; ikincisi de ölçülüp raporlanmalı.
- **[D] Orta nokta relay kuralı uzun zinciri ifade edemiyordu** → D47 ile düzeltildi (`relay_spread`). Slave kuralı hâlâ ground'a çapalı değil: zincirin kuyruğu lider tarafından sürüklenip ground'dan kopabiliyor.

### 5.6 İstatistik ve raporlama (`experiments/stats.py`, `tablolar.py`)
- **[D]** Birincil test 1280 koşulu bağımsız sayıyor; koşullar aynı bench dünyalarını paylaşıyor. p-değerleri olduğundan küçük çıkar. Düzeltme: dünya ve tohuma göre kümelenmiş bootstrap güven aralığı.
- **[D]** 3 tohumda "ortalama ± standart sapma" belirsizliği eksik gösterir; t-tabanlı aralık (t = 4,30) kullanılmalı.
- **[D]** Koşul başına ~3800 test tablosu ek malzemeye taşınmalı.

### 5.7 Depo düzeni
- **[D]** Son commit 15 Aralık; D34–D35 dosyaları commit edilmedi. `storage.py` kirli dosyaların özetini koşuya yazıyor, ama commit daha sağlam.
- **[D]** Üç sanal ortam (`.venv`, `.venv313`, `.venv-py39-backup`, toplam ~2,5 GB); yalnızca `.venv` kullanılıyor.
- **[D]** `runs/` 78 GB. `Simulation.worktrees/reinforcement-learning-parameters` eski bir çalışma kopyası.
- **[D]** Boş klasörler: `model/`, `results/`.
- **[D]** `.py` dosyalarındaki yorumlar hâlâ `docs/MIMARI_V2.md` ve `docs/KOD_DOKUMANTASYONU.md` adlarını anıyor; eğitim bitince `docs/1_PROJE_VE_GECMIS.md` olarak güncellenmeli.
- **[D]** `pyproject.toml` ve `README.md` forklanan projenin kimliğini taşıyor (yazar, sürüm 0.1.0, "University Name" yer tutucusu).

---

## 6. Daha önce düzeltilenler (kronolojik)

Ayrıntı ve ölçümler: belge 1 Bölüm B (D kararları) ve bu belgenin Ek A'sı.

| Tarih | Sorun | Yapılan | Sonuç |
|---|---|---|---|
| 8 Ara | v1 DQN kural tabanlıyı geçemedi (0 kazanç, 31 kayıp); yalnızca en yakın 6 hedefi görüyordu | Mimari v2: tek global model, her adım karar, ayrıştırılmış Q, Deep Sets, ortak dünyalar, adil zaman sınırı (D1–D23) | Altyapı kuruldu |
| 9 Ara | Kopma cezası −365'e çıkıyor, diğer Q başlarını bastırıyordu | D24: ödül görev büyüklüğüne göre normalize | Ölçek sabitlendi |
| 9 Ara | Bağımsız kod incelemesinin 11 bulgusu (float32 uyumsuzluğu, yanlış önbellek anahtarı, çift global güncelleme, keşifte lider hedefe varamıyor …) | Ek A'daki tablo | Düzeltildi |
| 9 Ara | ε ≈ 0,9 iken veri rastgele kopmalardan ibaretti | D25: ε 0,20 → 0,05 (sonra D26: 0,30 → 0,05) | |
| 10 Ara | 2880 koşulda tek bölüm saatler sürüyordu | D26: 1280 koşul, koşul başına 6 bölüm, 25 iterasyon × 3 tohum | Tohum başına ~3 gün |
| 10 Ara | **P1:** model kopmamayı öğrenip oyalanıyordu (zaman aşımı %52–58) | D27: γ 0,995 → 0,9995, zaman aşımı cezası, ziyaret ödülü +2 | Kısmen; oyalanma sürdü |
| 10 Ara | **P2:** imkânsız koşul var mı | `tools/fizibilite.py`: 21.600 çiftte imkânsız yok | Sorun görevde değil |
| 10–11 Ara | Her iterasyon aynı haritalar (ezber); tohum varyansı yalnızca ağdan | D28: her iterasyon yeni haritalar; D29: tohuma özgü haritalar | |
| 14 Ara | **P3:** düşük başarının kök nedeni arandı | Analiz: kilitlenme, çırpınma, ground'lu uzak hedef (Ek B) | Teşhis; kod değişmedi |
| 17 Ara | Yavaş bölgede lider tam hızla çıkınca takipçi kopuyordu | D30: sürü hızı (lider en yavaş takipçisinden hızlı gidemez) | Basit konvoy artık kopmuyor |
| 17 Ara | Ödül sinyali zayıf | D31: ödül v3 (yaklaşma potansiyeli, +5 görev, +3 başarı, −3 kopma) | 5 drone / 5 hedef tek ortamda ~5 dk'da %95 |
| 17 Ara | İterasyonlu yapı yavaş | D32: müfredatlı çevrimiçi eğitim (aşama A) | 477 koşulun 390'ı %80'e ulaştı; unutma %97 → %47 |
| 19 Ara | Unutma; kredi gecikmesi; zincir bilgisi eksik | D34: kotalı rezervuar hafıza, n-step 5, zincir öznitelikleri, gerginlik potansiyeli (aşama B) | Bench %37,9; gerginlik zarar verdi |
| 21 Ara | Gerginlik cezası düşük eşikte zincir kurmayı cezalandırdı | D35: gerginlik kapatıldı; `ana_s0`'dan koşul koşul 240 bölüm (aşama C) | Koşuyor |
| 21 Ara | Belgeler dağınık ve birbiriyle çelişkili | İki belgede birleştirildi | Bu dosya |
| 21 Ara | Kilitlenme, her adımda karar, durmanın bedava olması, relay kusurları | D36 olay bazlı karar, D37 durma cezası, D38 relay düzeltmesi, D39 ortak hedef, D40 pilot + `val` | Pilot koşuyor; sonuç bekleniyor |

---

## 7. Denenip bırakılanlar ve dersleri

| Denenen | Neden bırakıldı | Ders |
|---|---|---|
| Kopma cezasını büyütmek (D24, D27) | Model durmayı seçti | Durmak bedavayken ceza oranı tek başına çözmez; durmanın da bedeli olmalı (§3.2) |
| Gerginlik potansiyeli, eşik 0,8 (D34) | Zincir kurmayı cezalandırdı | Ödül eşiği Slave dinlenme mesafesinin üstünde olmalı (§3.3) |
| Dört değişikliği aynı anda koşmak (D34) | Hangisinin zarar verdiği 40 saat sonra anlaşıldı | Çok günlük koşudan önce küçük pilot; her seferinde tek değişiklik |
| "%80'e gelince sıradaki koşul" müfredatı (D32) | Unutma; kapı iyimser | Kotalı hafıza şart; kapı eğitim verisiyle ölçülmemeli |
| Odak ağırlıklı örnekleme (D34) | Koşul başına ~70 bölüm kaldı, başarı %49'da sabit | |
| Damıtma (distillation) | Başarısız, silindi | |
| Sabit haritalı iterasyon (D33) | Kullanıcı vazgeçti, silindi | |
| BEKLE rolü (17 Ara deneyi) | Ana koda alınmadı; yerine sürü hızı (D30) | |
| Koşul başına ayrı hafıza / ayrı model | Kullanıcı vazgeçti (K8) | Tek model |
| Hareket vetosu; kural katmanı üstünde RL | Kullanıcı reddetti (K1, K2) | Önerilmeyecek |
| Kural tabanlı algoritmayı tabloya almak | Kullanıcı iki kez reddetti (K9) | Önerilmeyecek |
| Test (bench) skoruyla başlangıç modeli seçmek (D35) | Yapıldı; yöntem hatası | `val` bölümü (§3.8) |

---

## 8. Devralan için çalışma kuralları

1. **Önce bak:** `ps aux | grep train_` ile koşan eğitim var mı; `runs/<isim>/durum.json` ve `egitim.log` ne diyor. Eğitim koşarken `.py` değiştirme.
2. **Karar önce belgeye:** her tasarım değişikliği belge 1 Bölüm B'ye yeni D kararı (tarih, neden, ölçüm) olarak yazılır; bu belgenin §3'ünde ilgili madde "yapıldı" diye işaretlenir, §6'ya satır eklenir.
3. **Kullanıcı kararlarını (§2) değiştirme, yeniden tartışmaya açma.** Reddedilenler §7'de.
4. **Pilot olmadan çok günlük koşu başlatma.** Her seferinde tek değişiklik; başarı ölçütü koşudan önce yazılır.
5. **Raporlanan sayı yalnızca bench, ε = 0.** Eğitim içi başarı makale sayısı değildir. Model seçimi bench ile yapılmaz.
6. **Soy ağacı:** başka bir modelden başlayan her koşu `soy.json` yazar (kaynak dosya, SHA-256, kaynak yapılandırma) ve belge 1 Bölüm C'ye eklenir.
7. **Forklanan koda dokunma:** `algorithms/current.py`, `algorithms/greedy.py`, `user_algorithms/`, `simulation_app/hardware/`.
8. **Testler geçmeden iş bitmiş sayılmaz:** `.venv/bin/python -m unittest discover -s tests -t .` (21 Aralık: 55 test, hepsi geçiyor).
9. **Açık sorular (kullanıcıya sorulacak):** K13 yorumu doğru mu (eşik 500 hem tam hem küçük ızgarada kontrol koşulu); v5 (311/1280'de durduruldu) devam ettirilsin mi; 10 drone makaleye girecek mi; çoklu ziyaret parametreleri (3 ziyaret, 100 adım); durma cezası ve risk eşiğinin sayısal değerleri pilotla mı belirlensin.
10. **Takvim:** ICHORA 2027 son gönderim 31 Ocak 2027.

---

# Ek A — Bağımsız kod incelemesi (9 Aralık 2026)

> Asıl: `docs/MIMARI_V2.md` §6. Aynen korundu.


Kod üç bağımsız inceleyiciye verildi: RL ajanı, deney boru hattı, simülatör ve taban algoritmalar. İnceleyiciler bulguları küçük betiklerle çalıştırarak doğruladı.

**Doğru bulunanlar (çalıştırılarak):**

- **Ödül toplamı:** Geçişlerin ödül toplamı bölüm ödülüne birebir eşit.
- **Öğrenme hedefi:** İndirim (γ^k), Double DQN hedefi ve maskeler doğru.
- **Eylem indeksi:** Yeniden kurulan adaylarda eylem indeksi 3.407 geçişte hiç kaymadı.
- **Rol tutarlılığı:** VirtualRoles ile motor arasında 31.500 kontrolde 0 uyumsuzluk.
- **İstatistik:** Wilson, McNemar, Wilcoxon ve Holm, scipy ile aynı sonucu veriyor.
- **Dünyalar:** Eğitim ve test dünyaları ayrı; ortak dünya tasarımı doğru.
- **Kayıt ve kesinti:** Yazımlar atomik; replay penceresi doğru.
- **Simülasyon kuralları:** Adım saati, çoklu ziyaretin bekleme süresi ve ziyaret sayımı doğru. Kopma denetimi ajanda ve ölçümde aynı.
- **Kaynaklar:** Bellek ~4,3 GB; disk tohum başına ~30 GB.

**Düzeltilenler:**

| # | Bulgu | Yapılan |
|---|---|---|
| 1 | Kopma cezası −365'e kadar çıkıyor ve koşuldan koşula ~100 kat değişiyordu. Toplam Q'yu kopma başının gürültüsü belirliyordu | D24: ödül görev büyüklüğüne göre normalize |
| 2 | Keşifte "koru" olasılığı 0,95 olduğu için lider hedefine varamıyordu; neredeyse hiç ziyaret olmuyordu | `explore_keep_prob` = 0,99 (rastgele değişiklikler arası ortalama 100 adım) |
| 3 | Konumlar diske float32 yazıldığı için global öğrenicinin yeniden kurduğu gözlem bazen farklıydı | Ajan da float32'ye yuvarlanmış konumla çalışıyor; fark ölçüldü: 0 |
| 4 | Kalibrasyon süreyi ~2,2 kat düşük tahmin ediyordu (iterasyon 3 saat değil 6–7 saat sürüyordu) | İterasyon 0'dan sonra gerçek süreye göre tek seferlik düzeltme (D23) |
| 5 | Bölüm sayısı sınırı (200) eşik 50'de bütçeyi yarıya indiriyordu | Sınır 2.000; bütçe pratikte sınırlanmıyor |
| 6 | Global öğrenmede dünya önbelleği yanlış anahtarlanmıştı, neredeyse hiç isabet etmiyordu | Dünya için LRU önbellek; bölüm sınırı geçişle birlikte saklanıyor |
| 7 | Kesintiden sonra devam ederken global güncelleme iki kez uygulanabiliyordu | Güncelleme özeti checkpoint'in içinde; zaten uygulanmışsa tekrar edilmiyor |
| 9 | Bağlantı-korumalı algoritmanın veto denetimi, drone duvar boyunca kayınca gerçek konumu denetlemiyordu. Duvarlı ortamda kopmaların sebebi buydu | Motor veto için gerçek sonraki noktayı veriyor. Duvarlı ortamda kopmalar 8/32'den 0/32'ye indi |
| 10 | Testler yalnızca tohum başınaydı; tohum değişkenliği hesaba katılmıyordu | Birincil test tohum düzeyinde: birim koşul, tohum ortalaması, Wilcoxon + Holm |
| 11 | Benchmark kilidi ödül tanımını, görev sabitlerini ve kod sürümünü denetlemiyordu; doğrulama başarısızken de tablo üretiliyordu | Kilide eklendi. Aynı bölümde aynı sınır da denetleniyor. Başarısız doğrulamada tablo yok (`--force` hariç) |
| – | Motor aynı hedefe iki lideri ya da beklemedeki hedefe atamayı engellemiyordu | Engelleniyor (test: `GoalInvariantTests`) |

**Açık kalanlar:**

- **8 — Taban algoritma hatası.** Bağlantı-korumalı algoritmanın kilitlenmesi algoritmanın kendisindeki bir hatadan kaynaklanıyor.
  - Çakışma çözümünün çalıştığı mesafe aralığı (0,90–0,99 × eşik) eşik 50'de 4,5 px, adım ise 5 px. Drone aralığı tek adımda atlıyor.
  - Ground varken röle rolleri her adımda atılıp yeniden kuruluyor.
  - Hız 2 px'e indirildiğinde 12/12 bölüm başarılı oluyor.
  - **Karar (9 Aralık 2026, kullanıcı):** bağlantı-korumalı algoritma tablolara alınmayacak; benchmark varsayılanı DQN tohumları + Greedy. İstenirse `--algorithms connectivity_current` ile koşulabilir.
- **Sınırlılık olarak yazılacaklar:**
  - Keşif sırasındaki "koru" adımları hedefe off-policy düzeltmesiz girer.
  - Bootstrap maksimumu aynı adımdaki geçerlilik kısıtını görmez (küçük iyimser yanlılık).
  - Bütçe kesmesi uzun bölümleri seçici kestiği için eğitim ilerleme oranları biraz yanlıdır. Benchmark etkilenmez.
  - Tablodaki "değişim" sayısı motorun ölçümüdür ve röle güncellemelerini de sayar. Ödül hesabı etkilenmez.


---

# Ek B — Bilimsel inceleme (14 Aralık 2026)

> Asıl: `docs/BILIMSEL_INCELEME.md`. Aynen korundu. **21 Aralık notu:** §2.5'teki "bağlantıyı koruyan algoritmayı tabloya al" ve §4 öneri 1'deki "boştaki drone'a varsayılan hareket" kullanıcı kararıyla (K1, K9) uygulanmayacak. Öneri 5 (zincir öznitelikleri) ve 7 (zorluk odaklı örnekleme) D34'te kısmen uygulandı. Diğerleri açık.


*14 Aralık 2026. Kodun tamamı (~6.700 satır), `runs/ana_s0` iterasyon 24 verisi ve birkaç kısa ölçüm üzerinden hazırlandı. Hiçbir dosya değiştirilmedi, eğitim etkilenmedi.*

İşaretler: **[D]** kodda veya ölçümde doğrulandı. **[H]** hipotez, ölçülmesi gerekiyor.

---

### 0. Beş cümlelik özet

1. **En büyük sorun bir kilitlenme:** başarısız bölümlerin çoğunda sürü, kimsenin hareket etmediği bir duruma düşüyor ve model o durumdan çıkmayı seçmiyor (§2.1).
2. Altyapı (tekrarlanabilirlik, kayıt, istatistik formülleri) yayın kalitesinde. Eksik olan **kanıt**: doğrulama eğrisi, ablasyonlar ve güçlü bir karşılaştırma algoritması.
3. **"Rüzgâr" aslında rüzgâr değil**, hızı yarıya düşüren sabit dairesel bölgeler. Makalede bu adla yazılırsa hakem itiraz eder.
4. Birincil istatistik testi gözlemleri bağımsız sayıyor, ama 1280 koşul aynı test dünyalarını paylaşıyor. Bu yüzden p-değerleri olduğundan küçük çıkar.
5. Önerilen düzeltmelerin hiçbiri elle yazılmış bir politika değil. Hepsi ödül, aksiyon anlamı, gözlem veya veri tarafında; RL'in ruhunu bozmuyor.

---

### 1. Güçlü yanlar (korunmalı)

| Konu | Neden değerli |
|---|---|
| Tam tekrarlanabilirlik | Tohumlu rastgele akışlar, deterministik torch, ağırlık hash'i, kod/ortam kaydı, tek bölüm yeniden oynatma (`tools/replay.py`). Çoğu RL makalesinde bu yok. |
| Görülmemiş test dünyaları | Eğitim (`train`) ve test (`bench`) dünyaları ayrı. Literatürdeki çoğu çalışma tek haritada eğitip aynı haritada test ediyor (örnek: Wu vd., ICCA 2026). |
| Sert bağlantı kısıtı | Kopma anında bölüm bitiyor. Yumuşak ceza kullanan çalışmalardan daha gerçekçi ve iddialı. |
| Geniş koşul ızgarası | Drone, hedef, eşik, ground, ziyaret modu ve ortam sistematik olarak taranıyor. |
| İstatistik formülleri | Wilson, McNemar, Wilcoxon ve Holm doğru uygulanmış (`experiments/stats.py`). |
| Ayrışmış Q başları | Ziyaret, başarı, kopma, adım ve değişim başları ayrı. Yorumlanabilirlik için güzel bir hikâye sunuyor. |

---

### 2. Eksikler: kritikten öneme doğru

#### 2.1 Kilitlenme: sürü durup kalıyor (KRİTİK)

**Ne gördük [D]:** model ε = 0 ile çalıştırıldı (ground var, 3 drone, 10 hedef, eşik 100, 8 test dünyası). Zaman aşımıyla biten bölümlerde, adımların **%72–82'sinde hiçbir drone hareket etmiyor**. Tipik durum *(Boşta, Takipçi, Takipçi)*: lider bir hedefi ziyaret edince boşa düşüyor, iki drone ona takipçi olarak bağlı kalıyor.

**Neden kimse kıpırdamıyor [D]:**
- Boştaki drone'ların motorda hareket kuralı yok (`simulation_core/engine.py:530-554`).
- Takipçi, lideri 0,8 × eşikten uzaklaşmadıkça hareket etmiyor (`engine.py:549-552`).
- Tek çıkış yolu politikanın yeni bir görev seçmesi. Model ise "koru" (KEEP) demeye devam ediyor.

**Neden "koru" diyor [D + H]:**
- Hareketsiz durmak kopmayı imkânsız kılar. Kopma cezası (−4,5'e kadar) ile zaman aşımı cezası arasındaki fark, kopmayı her zaman daha kötü gösteriyor.
- Zaman aşımı bölümün sonunda geliyor ve γ = 0,9995 ile ~1000 adım ileride değeri ~0,6'ya iniyor.
- Sonuç [H]: model "riskli hamle" yerine "güvenli bekleme"yi öğrenmiş, klasik bir yerel optimum. Bu, P1'in kalan kısmı.

**Veriyle tutarlılığı [D]:**
- Seed 0'ın 24. iterasyonunda bölümlerin %10'u hiç ziyaret yapmadan bitiyor; ground varken bu oran %17.
- Bu donmaların %76'sı önceki iterasyonda da aynı koşulda görülmüş, yani gürültü değil, sistematik.

#### 2.2 Karar çırpınması (YÜKSEK)

- **[D]** Başarısız bölümlerde her drone ~2 adımda bir karar değiştiriyor; başarılılarda ~7 adımda bir.
- **[D]** Bir değişimin cezası 5/L ≈ 0,001–0,003 (`algorithms/reinforcementagent.py:142-144`). Q tahminlerindeki gürültünün yanında görünmez kalıyor, yani pratikte "kararında dur" baskısı yok.
- **[D]** Aynı adımdaki drone kararları tek bir anlık görüntüden puanlanıyor. Sıralı atamada sonraki drone, öncekinin seçimini görüp yeniden puanlanmıyor (`algorithms/model.py:207-245`). İki drone aynı işe koşup sonra ikisi birden vazgeçebilir.

#### 2.3 Röle zinciri kuralı (ORTA, kısmen doğrulandı)

- **[D]** Röle noktası, lider ile "liderin ekibi dışındaki en yakın düğüm" arasına konuyor. O düğümün ground'a bağlı olması aranmıyor (`reinforcementagent.py:254-266`).
- **[D]** Arkasında başka bir drone olan bir röle, bir kez yerleştikten sonra hiç güncellenmiyor (`model.py:339`).
- **[D] Ölçümde etkisi küçük:** 3 drone'da rölelerin %92–100'ü ground yönüne bakıyordu, takipçili röle ise nadirdi (~%1). 3 drone'daki başarısızlığın ana sebebi bu değil, §2.1.
- **[H]** 5–10 drone'luk uzun zincirlerde bu kural sorun çıkarabilir; ölçülmeli.

#### 2.4 Doğrulama eğrisi ve model seçimi yok (YÜKSEK)

- **[D]** Sadece `train` ve `bench` bölünmesi var, ayrı bir doğrulama (`val`) seti yok.
- **[D]** Eğitim tablolarındaki sayılara üç şey karışıyor: ε keşfi, koşul içi yerel öğrenme ve her iterasyonda değişen dünyalar.
- **[D]** Her iterasyonda tüm 1280 koşul **aynı 6 dünyayı** oynuyor (`experiments/training.py:270`). Bu yüzden iterasyondan iterasyona ±7 puanlık dalgalanma, öğrenmeden çok "bu iterasyonun 6 dünyası kolay mı zor mu" sorusundan geliyor. Binom hatası tek başına ±0,6 puan olurdu.
- **Risk:** benchmark sonucuna bakıp "en iyi iterasyonu" seçmek, test verisiyle model seçmek olur. Hakem bunu yakalar.

#### 2.5 Karşılaştırma algoritmaları zayıf (YÜKSEK)

- **[D]** `greedy_distance` bağlantıyı hiç gözetmiyor. Eşik 500 altında neredeyse her bölümde, sürenin ilk ~%1'inde kopuyor. Ona karşı kazanmak bir şey kanıtlamaz; hakem buna "saman adam" (strawman) der.
- **[D]** Kodda bağlantıyı koruyan bir algoritma (`connectivity_current`) var ve bazı koşullarda %100 başarı alıyor. 9 Aralık kararıyla tablolardan çıkarılmıştı. Sadece hakem riski olarak not ediyorum, karar senin.
- Eksik olan alt sınır: geçerli aksiyonlar arasından rastgele seçen bir politika.

#### 2.6 İstatistikte birim hatası (ORTA)

- **[D]** "Birincil" tohum düzeyi test, 1280 koşulu bağımsız gözlem sayıp Wilcoxon uyguluyor. Oysa bütün koşullar aynı 200 test dünyasını paylaşıyor ve eğitim rastgeleliği sadece n = 3 tohum.
- Sonuç: p-değerleri gerçekte olduğundan küçük çıkar (anti-konservatif).
- Tohumlar arası "ortalama ± standart sapma" n = 3 ile belirsizliği eksik gösteriyor. t-tabanlı güven aralığı kullanılmalı (t = 4,30).
- Ana marjinal tablolarda güven aralığı yok.

#### 2.7 Ablasyon ve hiperparametre gerekçesi yok (ORTA)

Hiçbir tasarım kararı ayrıca test edilmemiş:
- 5 başlı ayrıştırma ile tek baş
- yerel öğrenici açık/kapalı
- değişim cezası
- gözlemdeki özellik blokları
- ε programı, 18.000 güncelleme, replay penceresi 3

Kısa bir konferans makalesi için 2–3 ablasyon yeter.

#### 2.8 Gözlemde zincir bilgisi sığ (ORTA)

- **[D]** Drone kendi rolünü ve hedefini görüyor, ama zinciri sadece bir halka derinliğinde biliyor: liderini ve takipçisini görüyor. "Ground'a kaç halka uzaktayım" veya "lider–ground yolunun üzerinde miyim" bilgisi yok.
- **[D]** Röle ve takipçi adaylarında, o rolün drone'u **nereye götüreceği** (röle noktası) ve o atamadan sonraki bağlantı riski kodlanmamış. Lider adaylarında bu risk özelliği var (`reinforcementagent.py:698-719`).

#### 2.9 Çok-ajanlı varsayım açıkça yazılmamış (DÜŞÜK, metin işi)

Yöntem, paylaşımlı parametreli bağımsız Q öğrenmesi ve herkese aynı takım ödülü. Ortak aksiyon değeri (VDN/QMIX gibi) ya da bireysel kredi ataması yok. Bu bir hata değil, ama makalede açıkça "varsayım ve sınırlılık" olarak yazılmalı.

#### 2.10 Ortam ve fizik modeli: hakemin soracakları

| Konu | Durum |
|---|---|
| "Rüzgâr" | **[D]** Yön, sürüklenme veya zamanla değişim yok. 2–4 sabit daire, içinde hız × 0,5, haritanın ortalama %12'si (`simulation_core/worlds.py:66-70`). Adı **"yavaş bölgeler"** olmalı. |
| Duvarlar | **[D]** Kalınlıksız 2–4 doğru parçası (80–250 px). Uçuşu engelliyor, telsizi engellemiyor. |
| Engeller zayıf mı? | **[D]** Hayır. Basit bir "lideri takip et" sezgiselinde duvarlar ve yavaş bölgeler başarıyı 30–60 puan düşürüyor. DQN'in sadece 2–5 puan etkilenmesi onun lehine bir bulgu. |
| `wall_hits` | **[D]** Çarpışma sayısı değil, duvar boyunca kayılan adım sayısı. Bölüm başına ~100 olması normal. Adı "duvar kayma adımı" olmalı. |
| Birimler | Her şey piksel ve adım cinsinden; fiziksel ölçek (m, m/s) yok. Bir ölçek tanımı eklenmeli. |
| İletişim modeli | Saf mesafe eşiği (unit-disk). Yol kaybı, gecikme ve görüş hattı yok. Sınırlılık olarak yazılmalı. |
| Kolay hücreler | **[D]** Eşik 500'de (ve eşik 200 + 5 drone ve üstünde) bağlantı kısıtı bu haritada neredeyse hiç devreye girmiyor. Izgaranın ~1/4'ü fiilen kolay. Sonuçlar "N × eşik / harita çapı" oranına göre de raporlanmalı. |
| Çoklu ziyaret, 20 hedef | **[D]** Süre yetiyor: basit sezgiseller %100 başarı alıyor. DQN'in ~%0'ı süre sınırından değil, öğrenme başarısızlığından. |

#### 2.11 Belge tutarsızlıkları (DÜŞÜK, dakikalık iş)

- `docs/YAYIN_YOL_HARITASI.md` 100 iterasyon diyor, gerçekte 25.
- `MIMARI_V2.md` D21 "dünyalar tohumdan bağımsız" diyor; D29 ile değişti.
- D25 ε'u 0,20 diyor; gerçekte 0,30.
- `train.py` yardım metni ve README `--iterations-per-run` için 10 diyor; gerçekte 25.

---

### 3. Fazlalıklar (konferans makalesi için)

| Fazlalık | Öneri |
|---|---|
| 1280 koşulun her biri için ayrı McNemar/Wilcoxon tablosu (~3800 test) | Ek CSV'ye taşı. Metinde marjinal tablolar ve 1–2 ısı haritası yeterli. |
| Eski adım bütçesi, kalibrasyon ve yeniden dengeleme kodu (`training.py:581-690`) | D26'dan beri kullanılmıyor. Kaldır ya da "eski mod" diye ayır. |
| Gözlemde aynı varlıkların üç kez kodlanması (en yakın K blok, kutupsal histogram, Deep Sets kümeleri) | Ablasyonla kanıtlanmadıkça sadece kümeler ve küçük bir öz/global blok yeterli. |
| Yerel öğrenici (her koşulda kopyalanıp sonra atılıyor) | Ya ablasyonla faydası gösterilmeli ya da kaldırılmalı. Dondurulmuş global modelle toplamak hem daha basit hem daha savunulabilir. |
| Çok sayıda türetilmiş metrik (risk oranı, bölge maruziyeti, ödül bileşenleri) | Makalede başarı, kopma, zaman aşımı ve kapsama yeter; gerisi ek materyal. |

---

### 4. Geliştirme önerileri (RL'in ruhunu bozmadan)

Hepsi ödül, aksiyon anlamı, gözlem veya veri düzeyinde. Hiçbiri "şu durumda şunu yap" diye elle politika yazmıyor.

| # | Öneri | Hangi sorunu çözer | Etki | Maliyet |
|---|---|---|---|---|
| 1 | **Boştaki drone'a anlamlı varsayılan hareket:** boşta kalan ve takipçisi olan drone ekibiyle birlikte ground'a ya da sürü merkezine doğru süzülsün. Seçimi yine politika yapar; bu sadece "boşta"nın fiziksel anlamı. | 2.1 kilitlenme | Çok yüksek | Düşük (~20 satır) |
| 2 | **Hareketsizliğe maliyet:** ilerleme olmayan adım için küçük, iskontoya ezilmeyen bir ceza; ya da zaman aşımı cezasını kalan işle orantılı ve daha erken hissedilir yapmak (potansiyel tabanlı şekillendirme). | 2.1, P1 | Yüksek | Çok düşük |
| 3 | **Anlamlı karar bağlılığı:** değişim cezasını 1/L ile ölçeklemeyi bırakıp sabit tutmak (örn. 0,02–0,05; "deliberation cost", Harb vd. 2018), ya da seçeneklere en az h adım tutma süresi vermek (options). | 2.2 çırpınma | Yüksek | Çok düşük |
| 4 | **Röle kuralını düzeltmek:** röle noktası ground'a bağlı bileşendeki en yakın düğüme göre seçilsin, ve her adım güncellensin (takipçisi olanlar dahil). | 2.3 | Orta (5–10 drone'da yüksek olabilir) | Düşük (~30 satır) |
| 5 | **Gözleme zincir bilgisi:** ground'a halka sayısı, "yol üzerindeyim" bayrağı, röle ve takipçi adayları için hedef nokta ve atama sonrası bağlantı riski. | 2.8 | Yüksek | Düşük–orta (gözlem sürümü artar) |
| 6 | **Sıralı (otoregresif) karar:** sıradaki drone, öncekilerin bu adımdaki seçimini görerek yeniden puanlansın. | 2.2 koordinasyon | Orta–yüksek | Orta |
| 7 | **Zorluk odaklı örnekleme:** başarısız koşullardan daha sık veri toplamak (Prioritized Level Replay, Jiang vd. 2021). | Çok drone + ground | Orta | Düşük |
| 8 | **İterasyon başına dünya çeşitliliği:** koşula göre farklı dünya (`t·1000 + hash(koşul) + j`) ya da 6 yerine 8–12 dünya. | 2.4 dalgalanma | Orta | Sadece yapılandırma |
| 9 | **Doğrulama seti ve öğrenme eğrisi:** `val` dünyaları; her 4 iterasyonda bir ε = 0 ile küçük bir ızgarada değerlendirme. Model seçimi önceden belirlenir (son model veya en iyi doğrulama). | 2.4 | Yüksek (makale için şart) | Düşük kod, birkaç saat işlemci |
| 10 | **Doğru istatistik birimi:** dünya ve tohuma göre kümelenmiş bootstrap güven aralığı birincil test olsun; McNemar ikincil kalsın; tohum SD'si yerine t-güven aralığı. | 2.6 | Yüksek (hakem için) | ~1 gün kod |
| 11 | **Ablasyonlar** (küçük ızgara, 2 tohum): değişim cezası, yerel öğrenici, öneri 1 ve 4 öncesi/sonrası. | 2.7 | Yüksek (makale için) | Ablasyon başına 1–2 gün işlemci |
| 12 | **Genelleme testi:** eğitimde olmayan drone, hedef ve eşik sayıları (örn. 4/7 drone, 7/15 hedef, eşik 75/300). Kod hazır, sadece komut. | Katkı | Orta | Birkaç saat işlemci |

---

### 5. Önerilen sıra

1. **Şimdi, eğitime dokunmadan:** belge tutarsızlıklarını düzelt (2.11). "Rüzgâr" adını "yavaş bölge", `wall_hits` adını "duvar kayma adımı" yap; bu yalnızca etiket, veri değişmez.
2. **Mevcut 3 tohum bitince:** doğrulama eğrisi (öneri 9) ve doğru istatistik (öneri 10) ile **v1 sonuçlarını** çıkar. Bu, makalenin "temel" satırı olur.
3. **Sonra tek bir yeni eğitim:** öneri 1 + 2 + 3 birlikte (kilitlenme ve çırpınma), mümkünse 4 ve 5 de eklenir. Öncesi/sonrası farkı makalede bir ablasyon olarak kullanılır.
4. **Zaman kalırsa:** genelleme testi (12) ve zorluk odaklı örnekleme (7).

---

### 6. Önceki mesajlarımda düzeltmem gerekenler

- Ortam tablolarında "rüzgâr" dedim. Doğrusu: **yavaş bölge**, hız × 0,5. Sayılar doğru, ad yanlıştı.
- Makale karşılaştırmasında 3 drone / 3 hedef için "~%70" dedim. Doğrusu: ground yokken **%98**, tek ziyarette **%100**. %72 ground dahil ortalamaydı.
- "Bölüm başına 84–118 duvar teması" dedim. Doğrusu: bu çarpışma değil, duvar boyunca kayma adımı.


---

## Ek D. Tablo koşusu (23 Aralık 2026, kullanıcı tanımı)

Eğitilmiş model ε = 0,05 ile, `bench` haritalarında (eğitimde ve doğrulamada görülmedi), süre dolana kadar koşturulur; her tur her koşuldan bir bölümdür. Raporlanan: deneme sayısı, kopmadan tamamlanan sayı ve yüzde, kopma %, zaman aşımı %, kapsama, başarılı bölümlerde süre kullanımı (adım / zaman sınırı), ortalama ödül; kırılımlar ortam / ziyaret / ground / eşik / drone / hedef ve ground × eşik × drone. Araç: `tools/tablo_kosusu.py --model ... --set kucuk --minutes 120 --out sonuclar/...`. Pilot 10 dakika, konferans tablosu 2 saat. **Kullanıcı şartı:** konferans koşusu ancak pilot her alanda en az %80–90 verirse koşulur.

**Pilot 1 (`sonuclar/tablo_pilot_v6f/tablo.md`, model `kucuk_v6f_odak/val_0045000.pt`, 432 koşul, 10,1 dk, 7.776 deneme):** başarı %75,1 (5.840), kopma %23,5, zaman aşımı %1,4, kapsama %84,6, süre kullanımı 0,39. Eşik 500 %97,5; 200 %72,7; 100 %55,1. Drone 2 %91,1; 3 %73,6; 5 %60,6. Ground var × eşik 100 × 5 drone %5,6; × 3 drone %35,6; eşik 200 × 5 drone %38,9. Koşul bazında: 205 koşul ≥ %90, 63 koşul %80–90, 78 koşul %50–80, 86 koşul < %50 (15'i %0). **Şart sağlanmadı; konferans koşusu yapılmadı.**

**Kullanıcının 23 Aralık 00:50 istekleri (açık işler):** (1) rol değiştirme israfı cezayla azaltılsın, kural olmadan (mevcut: `v3_switch_frac`; ölçülüp ayarlanacak); (2) gözlem şişirilmesin, yalnızca işe yarayan bilgi; (3) tekrarlı kod birleştirilsin (`pilot.py` / `mufredat.py` / `butceli.py` / `kademeli.py` eğitim döngüleri, `tools/teshis/`); (4) küçük dünyada eğitim serbest, ama eşikler ilk (özgün) dünya boyutundaki 50 / 100 / 200'ün oranı korunarak ölçeklenmeli; eşik 500 gibi "ancak köşeye gidince kopan" durumlar asıl ölçü olmamalı (K13 ile birlikte yeniden konuşulacak).

**K15 (kullanıcı, 23 Aralık 2026 01:20): eşikler 50 / 100 / 200 asıl ölçü, 500 kontrol.** Harita özgün boyutta kalır (960 × 760; "küçük ızgara" daha az koşul demektir, küçük harita değil). Eşik 500 ayrı satırda raporlanır: "neredeyse serbestken de kopuyor ya da zaman aşımı yiyor mu" kontrolü. Koşul kümesi `ana` (576 koşul: 4 ortam × tek/çoklu × ground var/yok × eşik 50/100/200/500 × drone 2/3/5 × hedef 3/5/10); `tools/tablo_kosusu.py` asıl ve kontrol satırlarını ayrı verir. Eşik 50 fizibilite yoklaması (elle ideal zincir, 20 `val` haritası, ground var): 3 drone / 3 hedef 18/20, 5 drone / 10 hedef 17/20, duvarlı çoklu 5 drone / 3 hedef 17/20 → yapılabilir. **Uyarı:** bugüne kadarki v6 koşularının hiçbirinde eşik 50 yoktu; pilot 1 tablosunda eşik 500 çıkarılınca başarı ~%64 (eşik 100: %55, 200: %73). Küçük harita + oranlı eşik fikri uygulanmadı: hız da oranlanmak zorunda olduğu için bölüm kısalmıyor; yerine mesafe müfredatı (D44/D46) kullanılıyor.

**23 Aralık 01:30 (kullanıcı: "sadece yeni yapıyı koşsak; iyi çıkan verileri tablolaştırmam lazım"):** `orta_*` karşılaştırma koşuları ~1.700 bölümde durduruldu (sonuç yok). Tek koşu: `runs/ana_v6g` (varyant `v6g` = D47 + D49 + D50, koşul kümesi `ana` 576 koşul, eşik 50 dahil, 9 işçi, odak 0,5, en çok 13 saat, her 15.000 bölümde doğrulama + model kaydı). 06:35'te en yeni `val_*.pt` ile 10 dakikalık tablo pilotu kendiliğinden koşar → `sonuclar/tablo_ana_v6g_pilot/tablo.md`. **Borç:** D49 / D50'nin tek tek katkısı ölçülmedi; ablasyon olarak ayrıca koşulmalı (`v6f`, `v6g_bilgi`, `v6g` aynı kümede).

**23 Aralık 01:55 (kullanıcı önerisi: eğitilmiş modelden başla, ε = 0,05):** sıfırdan `ana_v6g` ~10 dakikada durduruldu. Yerine `runs/ana_v6g_sicak`: `kucuk_v6f_odak/val_0045000.pt` (432 koşulda %76,2) ağırlıkları, aday girişine 6 sıfır ağırlıklı sütun eklenerek v6g'ye taşındı (işlev korunuyor: 3 bölümde eski ve yeni ağ adım adım aynı sonucu verdi); ε sabit 0,05, menzil 0,7'den, 576 koşul, 9 işçi. Sıcak başlangıç burada geçerli çünkü hareket kuralları aynı (D47 her ikisinde açık); değişen yalnızca yeni bilgi sütunları ve küçük toparlama ödülü. Risk: eski "çok liderli" alışkanlık kalıcı olabilir; o zaman sıfırdan eğitim gerekir. Tablo pilotu 06:35'te bu koşunun en yeni `val_*.pt` modeliyle.

**23 Aralık 21:00 — 576 koşulda (`ana`) dört koşunun özeti ve yeni adım (kullanıcı onayı: "tamam durdur başlat"):**
- `ana_v6g_sicak` (eğitilmiş modelden, ε 0,05): asıl ölçü (eşik 50/100/200) %62,3 → %58,8, 45 bin bölümde kıpırdamadı. Tablo pilotu (bench, ε 0,05, 11.520 deneme): asıl ölçü %55,9, kontrol (500) %94,8 → `sonuclar/tablo_ana_v6g_pilot/`.
- `ana_v6g_sifir` (D49+D50, sıfırdan): tepe %55,6 @75 bin, sonra %46,1 @120 bin.
- `ana_v6g_bilgi` (D49, toparlama ödülü yok, sıfırdan): tepe %59,7 @120 bin, sonra %47,8 @165 bin. D50'nin zararı kanıtlanmadı (tepeler oynaklık içinde); gerileme ödülsüz de var.
- Ortak: ground var + 5 drone, eşik 50/100 her koşuda %0–8. Eğitim kaydı: 5 drone'lu koşullar menzil 0,51–0,63'te takılı (0/72 koşul tam menzile çıktı), yarı menzilde eğitim başarısı %16–35; koşul başına ~310 bölüm (6 koşulluk pilotta ~3.200).
- Sınanıp elenen tahmin: risk olayını daha erken tetiklemek (event_risk_ratio 0,7 / 0,5, min_hold 1) mevcut modelde başarıyı artırmadı, düşürdü (eşik 50: %44 → %39/%34; eşik 100: %58 → %46).
- **D51:** `PilotConfig.lr_end` / `--lr-end` (öğrenme hızı doğrusal iner; 0 = eski davranış). Yeni koşul kümesi `zor35` (3 ve 5 drone, eşik 50/100/200; 288 koşul).
- Çalışan: `runs/zor35_devam` — `ana_v6g_bilgi/val_0120024.pt`'den, yalnız `zor35`, 80 bin bölüm, lr 3e-4 → 3e-5, ε 0,10 → 0,05. Başlangıç doğrulaması %44,3. Soru: bu hücreler pay artınca öğreniliyor mu? Evet → sorun bölüm payı; hayır → yapı (çok liderli çekişme) konuşulacak.
