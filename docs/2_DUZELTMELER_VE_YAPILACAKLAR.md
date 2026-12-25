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

**23 Aralık 23:20 — `zor35_devam` sonucu ve `ground5_devam` (kullanıcı onayı: "3. koşu bitsin, yap"):**
- `zor35_devam` (288 koşul, val, tam menzil) 0 → 10 bin → 20 bin → 30 bin: toplam %44,3 → 49,5 → 43,6 → 44,4. Ground yok %59 → 79 → 73 → 74 (bölüm payıyla düzeliyor). Ground var %29 → 20 → 14 → 15 (düşüşün bir kısmı menzil müfredatını 0,5'ten yeniden başlatmamdan; ground var + 5 drone eşik 50/100 yine %0–8).
- Sabah tablosunda ground var + 5 drone: eşik 50'de 4/480 (2 haritadan), eşik 100'de 20/480 (3 haritadan), 10 hedefte 0/160; denemelerin ~%30'u tek hedefe varamadan kopuyor.
- Hata payı (benim): `zor35` koşul başına ~280 bölüm veriyordu; ground'lu 5 drone için "pay artınca öğreniyor mu" sorusu aslında sorulmadı.
- Yeni küme `ground5` (ground var, 5 drone, eşik 50/100/200; 72 koşul). Çalışan: `runs/ground5_devam` — `zor35_devam/val_0030024.pt`'den, menzil 0,2'den başlar, adım 0,05, 60 bin bölüm, lr 3e-4 → 3e-5. Duman testi: menzil 0,2'de eğitim başarısı 80/80. Bakılacak: menzil 0,2'den nereye kadar tırmanıyor, doğrulama (tam menzil) %0'dan kalkıyor mu.

**24 Aralık — `ground5_devam` sonucu, kilit teşhisi, D52 + D53 (kullanıcı onayı: "tamm kodla ve başlat"):**
- `ground5_devam` (72 koşul: ground var + 5 drone, eşik 50/100/200; menzil 0,2'den; 60 bin bölüm) bitti. Doğrulama (tam menzil, 288 deneme): %6,9 → tepe %17,0 @18 bin → son %12,2. Eşik 200 %12 → %28–40; eşik 50/100 %0–4; 10 hedef %0 → %3–5. Eğitim menzili 0,65–0,70'te tıkandı (o menzilde başarı %41–44); tam menzile çıkan 4/72. **Sonuç: bu hücrede sorun bölüm payı değil, yapı.** (Ground'suz 3–5 drone ise payla düzeliyor: `zor35_devam` %59 → %74.)
- İz (en iyi model, ground var/100/10 hedef, 12 val dünyası): 2 drone 12/12 başarı, ~0,9 lider, 11 rol değişimi/100 adım; 5 drone 12/12 kopma, 2,2 lider, 31 rol değişimi/100 adım, 1,6 hedef, kopmada en uzak drone 1,6 eşik (en uzak hedef 3,7 eşik); kopan bağ çoğunlukla Lider–Relay.
- Kilit teşhisi (yalnız teşhis; lider hedefe varana kadar karar veremez): başarı düştü (eşik 100 %40 → %25/%30; eşik 200 %67 → %35/%42). Rol değişimi hastalık değil belirti: lider gerilince liderliği bırakarak fren yapıyor. `event_min_hold` 20/60 de değiştirmedi.
- Kullanıcı gözlemi (GUI videosu): zincir kuruluyor ama bağı tutan drone uzayıp duracağına lider olmaya çalışıyor; uzak iki hedef arasında gidip geliyor. Öneriler: (1) bağı tutan gidebildiği kadar gidip dursun, (2) ground da hedef olarak seçilebilsin (ödülsüz kaçış), (3) zincir bir hedefe kurulmuşken uzak hedefe dönülmesin → (3) (1)'in sonucu görülünce ölçülecek.
- **D52 `relay_hold` (0 = kapalı; v6h'de 0,85):** relay, taban düğüme bağını relay_hold × eşikten fazla germez; aynı liderin relay'leri tabandan itibaren en çok bu aralıkla dizilir, zincir gevşekse D47 eşit bölmesi aynen. **D53 `home_action`:** yeni aday türü "çapaya dön" (KHOME): ground'a, yoksa o anki ağ merkezine gider ve kalır; ödül/ceza yok; motorda lidersiz Relay (`leader_id = -1`, yalnız algoritma `home_action` açıksa). Aday vektörü +1 sütun (tür, en sonda). Yeni varyant `v6h` = v6g_bilgi + D52 + D53. Testler 72 → 79, hepsi geçiyor. GUI "Modeli İzle" artık `runs/<ad>/model/latest.pt` ve doğrudan `.pt` yolunu da kabul ediyor.
- Çalışan: `runs/ground5_v6h` — `ground5_devam` ile aynı başlangıç modeli (`zor35_devam/val_0030024.pt`, aday girişine 1 sıfır sütun; ortak adaylarda Q farkı 0) ve aynı ayar. Karşılaştırma: tam menzil doğrulama (%12–17) ve eğitim menzili tavanı (0,65–0,70).
- Açık: D50'nin etkisi kanıtlanmadı; ablasyonlar (v6f / v6g_bilgi / v6h) aynı kümede yapılmadı; `zor35` sonucu ground'suz çok drone'lu hücrelere daha çok pay vermeyi destekliyor.

**24 Aralık 09:15 — kullanıcının yeni vakaları (KODLANMADI; v6h sonucu görülünce aynı 72 koşulda TEK TEK eklenecek).** İlke (kullanıcı): bunlar ağ kendiliğinden öğrenmediği için ekleniyor; kural tabanlı deterministik davranış yazılmaz, ağın öğrenebileceği yapı (eylem seçeneği + gözlem + ödül) kurulur. Çok lider yasak ya da sorun değildir; ortam uygunsa birden çok lider olabilir. Hedef fizibilitesi üretimde ayarlanıyor.
- **Vaka A — relay iki bağını da sonuna kadar gerebilsin.** D52'nin %85 sınırı 5 drone'luk zincirde ~0,6 eşik menzil kaybettirir. Öneri: sınırı kaldırmak yerine iki relay seçeneği: "güvenli" (0,85) ve "tam gergin" (~0,95–1,0); hangisinin ne zaman uygun olduğunu ağ öğrenir. Dikkat: relay aday sayısı iki katına çıkar; tam 1,0'da en küçük gecikme (yavaş bölge) kopma demektir.
- **Vaka B — lider taşıyan relay zinciri bırakırsa ceza.** Şartlar: (1) ağ "şu an zincirimin ucunda bir lider var / bana bağlı" bilgisini gözlemde görmeli, yoksa cezanın nedenini öğrenemez; (2) ceza yalnızca zinciri gerçekten bırakınca (relay olmaktan çıkınca ya da başka lidere geçince); yeniden aynı relay'i seçmek cezasız; (3) hedef alındıysa ya da bağ kopmak üzereyse (risk olayı) ceza yok. Gerekçe: kilit teşhisinde zorla tutmak başarıyı düşürdü, geri çekilmek bazen fren.
- **Vaka C — zincir kurulmuşken hedeften dönmek pahalı olsun.** Sabit ceza yerine ilerlemeye bağlı ödül önerildi (yaklaşınca küçük ödül, uzaklaşınca aynısı geri). Not: v3 ödülünde potansiyel şekillendirme (en yakın drone–hedef mesafesi) bunu zaten yapıyor; eksik olan, hedef değiştirince potansiyelin yeni hedefe göre sıfırlanması ve kurulu zincirin "yatırım" olarak sayılmaması. Seçenek: değiştirme cezasını (`v3_switch_frac`) bırakılan hedefe kat edilmiş yol oranıyla ölçeklemek. Önce ölçülecek: bölüm başına kaç kez "yaklaşılan hedef bırakılıp uzak hedefe dönülüyor".
- **Vaka D — hedef alındı / bağ çok gerildi / ters yöndeki hedefe gidilecek durumunda geri toplanma.** Beklenen davranış (kullanıcı): en uçtaki lider ya doğrudan yeni hedefe ya da ground'a doğru yol alır; arkadakiler bağ esnedikçe aynısını yapar ya da bağı gevşetmek için biraz ground'a yaklaşıp sonra kararını verir. D53 ("çapaya dön") bunun eylemini veriyor; kural yazılmayacak. İzlenecek: `ground5_v6h` izlerinde çapaya dön eylemi ne zaman seçiliyor, hedef alındıktan sonra zincir toplanıyor mu.
- `ground5_v6h` ara durum (09:07, ilk doğrulama 6 bin bölüm, tam menzil, 288 deneme): %5,6 (aynı noktada `ground5_devam` %9,0; ikisi de oynaklık içinde). Eğitim menzili 0,40 (devam: 0,39). Hız yarı yarıya (≈7 bin bölüm/sa; devam 13,5 bin) → 6 saatlik sınırda ~42 bin bölüme varır. Henüz hüküm yok.

**24 Aralık 09:30 — D54 / D55 / D56 kodlandı (kullanıcı: "0,9 veya 0,95'te tut", "yap", "dene bakalım"); testler 79 → 85, hepsi geçiyor.**
- Soru: ağ "bana bağlı bir lider var" bilgisini görüyor muydu? Kısmen: komşu bloğunda "takip ettiğim drone + rolü" var, ama zincirin ucundaki lider (relay'in relay'i) ve "bu karar onu bırakır" bilgisi yoktu → D55 iki aday sütunu ekledi.
- Ölçüm (D55/D56 kapalıyken sayaç; `ground5_devam/val_0018009.pt`, 72 koşul × 3 val dünyası = 216 bölüm, ε = 0): bölüm başına ortalama 88,8 karar değişimi; **lider taşırken zinciri bırakma 13,7 / bölüm** (bölümlerin %92'sinde en az bir kez); **yolun yarısından fazlası gidilmiş hedefi bırakma 4,1 / bölüm** (bölümlerin %80'inde). Eşik 50 / 100 / 200: bırakma 16,9 / 6,8 / 17,2; hedef bırakma 3,7 / 2,2 / 6,3. Kullanıcının videodaki gözlemi sayıyla doğrulandı. Sayaçlar artık `val.csv` / `bolumler.csv`'de: `carry_leaves`, `goal_drops` (gerginlik muafiyeti sayılmadan).
- `widen_learner` artık aday sütunlarını da sona sıfır ağırlıkla ekliyor (test: ortak adaylarda Q aynı).
- Sıradaki koşular (`ground5_v6h` bitince kendiliğinden, 14:15 civarı; her biri 3 işçi, en çok 10 saat, `ground5_v6h` ile aynı başlangıç modeli ve ayar, TEK fark): `runs/ground5_gergin` (D54), `runs/ground5_tasima` (D55), `runs/ground5_yatirim` (D56). Karşılaştırma aynı bölüm sayısında `ground5_v6h` ile: tam menzil doğrulama, eğitim menzili, `carry_leaves`, `goal_drops`, karar sayısı.
- Açık: ceza büyüklükleri (0,3) ve muafiyet eşiği (0,97) seçimdir, ölçülmedi. Eşik 50'de bir adım 0,1 eşik olduğundan muafiyet bir adım geç kalabilir. "Tam gergin" zincirde ağ gerginliği zaten ≥ 0,95'tir; D54 ile D55 birlikte kullanılırsa muafiyet eşiği yeniden düşünülmeli.

**24 Aralık 09:50 — `ground5_v6h` 6 bin bölümdeki zaman aşımı dalgası (55/288) teşhisi.** 12 bin bölümde dalga geçti (zaman aşımı 6, başarı %14,6; `ground5_devam` aynı noktada %5,6). Süre dolan bölümlerin yeniden oynatılması: ortalama lider 0,1–0,2, relay/slave arasında yüzlerce değişim; "çapaya dön" seçimlerin %7'si (suçlu değil). Aynı 143 durumda üç modelin Q'su (tür başına en iyi aday, toplam): başlangıç lider −1,34 / relay −1,41 (lider kazanır %61); 6 bin lider −1,53 / relay −0,31, liderin kopma bileşeni −2,79, relay'in −1,83 (lider kazanır %5; fark gürültü değil, medyan 0,20); 12 bin lider +1,92 / relay +1,70, kopma bileşeni −0,6 (lider kazanır %60; ama aynı bölümler ~120 adımda kopuyor). **Okuma:** (1) ağ "lider olmak tehlikeli"yi öğreniyor, sonra unutuyor: durum değeri iki doğrulama arasında −1,5'ten +1,8'e kayıyor; (2) türler arası fark (0,05–0,3) bu kaymadan çok küçük → sıralama kırılgan; (3) 12 bin modeli tam mesafede iyimser (kopma −0,6 diyor, gerçekte kopuyor): yakın menzilde eğitilen değer tam menzile taşınmıyor. Açık: tam menzilli durumları eğitimde küçük bir payla tutmak (müfredat karışımı) ve öğrenme hızı / hedef ağ ayarı sınanmadı. İkinci görüş (yardımcı ajan): "salınım" üç noktayla kanıt değil; Q ölçümü önerisi buydu.

**24 Aralık 10:00 — D57 tez testi (kullanıcı: "önce tezini 2 saatlik küçük 2 kıyaslanabilir koşuyla test et; doğruysa düzeltmeleri yap; ablasyon olarak da kullanılır").** Tez: eğitim yakın menzilde, ölçüm tam menzilde → ağ tam menzilde iyimser, lider değeri iki doğrulama arasında savruluyor. `PilotConfig.reach_full_share` (D57): eğitim bölümlerinin bu payı tam menzilde koşar, müfredat ilerlemesine sayılmaz. `ground5_v6h` 17.001. bölümde durduruldu (devam ettirilebilir); sıradaki üç koşu (`ground5_gergin/tasima/yatirim`) iptal edildi, klasörleri hazır. İki kol aynı noktadan (17.001. bölüm modeli + optimizer + müfredat durumu), 4'er işçi, 2 saat, 2.500 bölümde bir doğrulama: `runs/tez_kontrol` (pay 0) ve `runs/tez_tam15` (pay 0,15). Bakılacak: tam menzil doğrulama başarısı ve oynaklığı, zaman aşımı dalgası, aynı 143 durumda lider/relay Q'su ve kopma bileşeni (iyimserlik).

**24 Aralık 10:30 — Vaka E (kullanıcı): bağ gerginken farklı yöne lider olmak.** Kullanıcı: bağ gerginken iki drone aynı yöne gidiyorsa slave/relay/kısa süre free sorun değil; sorun gergin drone'un "yeni seçeneklerim var" deyip bağın tersine giden bir hedefe lider olması. Kural yazılmayacak; öğrenmeleri gerek. Ölçüm (`ana_v6g_bilgi/val_0120024.pt`, ground yok, eşik 50/100, 3–5 drone, 8 koşul × 4 val dünyası = 32 bölüm, ε = 0; scratchpad `gergin_lider.py`): 1.965 kararın 204'ü gerginken (en gergin bağı > 0,85 eşik) verildi; bunların 47'si lider olmak, 47'nin 22'si bağın ters yönüne, 5'i yana, 20'si aynı yöne. 25 kopmada, kopan bağdaki drone'un son 30 adımdaki son kararı: lider 9 (7'si ters/yan yöne; 3'ü gergin, 4'ü gevşekken), relay 6, slave 5, free 2, karar yok 3. **Okuma:** davranış gerçek (gergin lider kararlarının %57'si bağdan uzaklaşıyor), kopmaların ~%28'ini açıklıyor, tamamını değil; örnek küçük. Ağın bugün gördüğü: adayın varış noktasının ekip dışı en yakın düğüme uzaklığı (D43); "bu aday en gergin bağımı uzatır mı kısaltır mı" bilgisi yok. Öneri (onay bekliyor): aday başına bir sütun — en gergin bağın gerginliği × adayın hareket yönünün o bağa göre kosinüsü (uzaklaştırıyor / yaklaştırıyor). Bilgi, kural değil.

**24 Aralık 11:10 — DÜZELTME (Vaka E ölçümü) ve Vaka F (kullanıcı gözlemi: Free kalan drone Free olarak kopuyor).**
- Hata (benim): `gergin_lider.py` kopan bağın drone numaralarını ground'suz koşulda bir kaydırarak okuyordu (`disc_drone_a/b` her zaman 1..N, ground = 0). Düzeltilmiş sonuç (aynı 32 bölüm, 25 kopma), kopan bağdaki drone'un son 30 adımdaki son kararı: **gerginken ters/yan yöne lider 10**, gerginken aynı yöne lider 2, gevşekken lider 2, relay 7, slave 3, karar yok 1. Yani Vaka E kopmaların ~%40'ının hemen öncesinde var (önce yazılan %28 yanlıştı).
- Vaka F: kullanıcı arayüzde (`ana_v6g_sicak/val_0045009.pt`, 10 drone / 20 hedef) genel davranışı mantıklı buldu; bir drone Free kalıp Free olarak koptu, slave olsa kurtulurdu. Ölçüm (aynı model, bench, 6 koşul × 5 harita = 30 bölüm, 10 drone/20 hedef ve 5 drone/10 hedef, ε = 0; scratchpad `free_olum.py`): 27 kopmanın 8'inde kopan bağın bir ucu Free (Free–Lider 4, Free–Relay 3, Free–Slave 1). Bu 8 Free drone'un 5'ine son 10 adımda karar anı hiç gelmemiş, 3'ü karar verip Free kalmış. Diğer kopan bağlar: Lider–Relay 10, Lider–Lider 5, Lider–Slave 3.
- Olası neden (sınanmadı): risk olayı bağ/eşik > 0,9'da bir kez tetiklenir, 10 adımda bir yinelenir; karşı uç 5 px/adım uzaklaşırken 0,9 → 1,0 eşik 200'de 4, eşik 100'de 2, eşik 50'de 1 adımdır. Ayrıca sıralı karar (D42) aynı adımda tek drone'a söz verir. 23 Aralık'ta risk oranını düşürmek mevcut modelde sınandı ve kötüleştirdi, ama YENİDEN EĞİTİM OLMADAN; eğitimle birlikte sınanmadı. Seçenek: olayı orana değil kalan adıma bağlamak ((eşik − bağ) / hız ≤ k adım), eşikten bağımsız olur.

**24 Aralık 10:40 — D58 + D59 kodlandı (kullanıcı: "kodla, eski eğitimleri etkilemeden 2 saat dene, ε = 0,05"); testler 85 → 87.** Yeni koşul kümesi `yok35` (ground yok, 3 ve 5 drone, eşik 50/100/200; 144 koşul: Vaka E/F'nin ölçüldüğü hücre, mesafe müfredatı devrede değil). İki kol, aynı başlangıç (`ana_v6g_bilgi/val_0120024.pt`), ε sabit 0,05, 4'er işçi, 2 saat, 2.500 bölümde bir doğrulama (432 deneme): `runs/bag_kontrol` (v6g_bilgi) ve `runs/bag_yeni` (v6g_bag = + D58 + D59). Tez testi bitince (≈12:00) kendiliğinden başlar. Sınır: D58 ile D59 birlikte giriyor (tek kol); olumlu çıkarsa ayrıştırılacak. Eski koşu klasörlerine dokunulmadı.
- Tez testi ara durum (10:39): başlangıç %15,6 (ikisi aynı); 19.501. bölümde kontrol %14,2, tam menzil paylı %17,0. Henüz hüküm yok.
- Borç: aday sütunları için "sıfırlama testi" (kullanılmayan bilgi ayıklansın; kullanıcı kaygısı: boş veri yığını).

**24 Aralık 11:10 — Yapı önerileri (kullanıcı: "tüm kodu analiz ederek çözebileceğimiz yapılar öner"). KODLANMADI, onay bekliyor.** Koddan okunan kök yapı: her drone kendi geçişini bağımsız öğrenir (bağımsız Q; hedef = kendi sonraki durumunun en iyi adayı), ödül ise TAKIM ödülüdür ve her açık geçişe aynen yazılır (`finish_step`: `cur["R"] += r`). Kopma cezası kimin kararı kopardıysa ona değil herkese eşit gider. Drone sayısı arttıkça (i) başkasının hatasından gelen ceza payı büyür, (ii) bölüm başına keşif kararı çoğalır (ε her karar anında drone başına; 5 drone'da bölümde 90–300 karar → 5–30 rastgele eylem), (iii) öğrenilen durum değeri savrulur (ölçüm: −1,5 ↔ +1,8), eylem farkı (0,05–0,3) bunun altında kalır. Bu, 2 drone %83 → 5 drone %50 düşüşüyle ve tepe-sonra-gerileme ile uyumlu; kanıtlanmış değil.
- **Ö1 — Kopma cezasında sorumluluk payı:** ceza herkese eşit yerine kopan bağın iki ucuna (ve son N adımda karar değiştirenlere) tam, diğerlerine küçük pay. Kural değil; ödülün kime yazıldığı.
- **Ö2 — Durum değeri / seçenek farkı ayrımı (dueling):** Q = V(durum) + A(durum, aday) − ort(A). Durum değeri savrulsa da adaylar arası sıralama korunur. Ağ başlığında küçük değişiklik.
- **Ö3 — Keşfi drone sayısına göre ölçekle:** bölüm başına rastgele eylem sayısı drone sayısından bağımsız olsun (ε / N ya da bölümde tek kâşif).
- **Ö4 — "Temkinli lider" seçeneği:** normal liderin yanında ikinci lider adayı: hedefe gider ama en gergin bağı relay_hold'u geçince bekler (D52'nin lider karşılığı). Seçim ağın; kullanıcının "kural tabanlı bağlantı koruma yok" çizgisine en yakın öneri, karar kullanıcıda.
- **Ö5 — Kararlılık:** doğrulama/tablo için ağırlıkların hareketli ortalaması (EMA) ve en iyi doğrulama modelinin seçimi; tepe-sonra-gerilemeyi tedavi etmez, etkisini azaltır.
- **Ö6 (kapsam dışı öneri) — takım değeri (VDN benzeri):** doğru çözüm ailesi ama olay bazlı eşzamansız kararla büyük iş; 31 Ocak'a sığmayabilir.
- Tez testi (D57) ara durum 11:05: kontrol %15,6 → 14,2 → 14,2; tam menzil paylı %15,6 → 17,0 → 9,7. Tez desteklenmiyor.

**24 Aralık 11:35 — TEŞHİS DÜZELTMESİ: "ground var + 5 drone = yapı sorunu" sonucu (24 Ara 08:15) YANLIŞ ya da en azından kanıtsızdı.**
- `pilot_v6f` (D47, D49–D59 YOK; 6 koşul, hepsi ground var, SIFIRDAN, 70 bin bölüm = koşul başına 11.667) son modeli (tepesi değil, tepe modeli saklanmamış) ile sonraki modeller, hiçbir koşuda kullanılmamış val haritaları 100–114, ε = 0, duvarsız/yavaş bölgesiz, ground var + 5 drone, 18 koşul × 15 harita = 270 bölüm: **pilot %44 (118/270)**; `ground5_devam` en iyi %20 (54); `ground5_v6h` 12 bin %20 (54); `ana_v6g_bilgi` en iyi %16 (42). Harita bazlı eşli fark +23,7 ± 5,4 puan, 15/15 haritada pilot önde. Eşik 50/100/200: pilot 18/30/83, ground5_devam 1/9/50. Pilot eşik 50'yi eğitimde hiç görmedi.
- Aynı iki model, 5 hedef, harita 100–109: ground var 2–3 drone pilot 112/120, ana_bilgi 79/120; ground yok 5 drone pilot 42/60, ana_bilgi 32/60 (pilot ground'suz hiç eğitilmedi). Pilotun kötü olduğu yer: ground yok 2 drone 14/60 ve 3 drone 31/60 (zaman aşımı ağırlıklı: 37 ve 22), ana_bilgi 51 ve 45. → Küçük ama TEMSİLİ eğitim kümesi genelleşiyor; eğitimde hiç olmayan durum tipi (ground yok, az drone) genelleşmiyor.
- Sıcak başlangıç: `pilot_v6f_sicak` (aynı 6 koşul, `gece_v6e` ağırlıklarından) 5|10|eşik 100 hücresinde 40 bin bölüm %0–5; sıfırdan olan 12 binde %65, 19 binde %95. Karıştırıcı: kaynak model eski relay kuralıyla eğitilmişti. `ana_v6g_sicak`, `zor35_devam`, `ground5_devam`, `ground5_v6h`, `tez_*`, `bag_*` hepsi sıcak başlangıçlı. Sıcak başlangıç / koşul başına bölüm / koşul sayısı etkileri AYRIŞTIRILMADI.
- `pilot_v6f` zor hücrede sonra %95 → %20–50 geriledi: gerileme ayrı ve gerçek bir sorun.
- Ölçüm gücü: `ground5` doğrulamasında 288 denemenin yalnızca %36'sı farklı sonuç (duvar/yavaş bölge kopyaları). Kopyalar tek küme sayılınca %95 aralık ±5–8 puan. Dolayısıyla `ground5_v6h` %14,6 / `ground5_devam` %5,6, `tez_*` 9,7 / 14,2 / 17,0 farklarının hiçbiri anlamlı değil; "D52/D53 umut verici" ve "D57 tutmuyor" hükümleri geri çekildi (belirsiz).
- ε etkisi (`ana_v6g_bilgi`, ground yok, 5 hedef, eşik 100/200, 120 bölüm/hücre): ε 0 / 0,05 / 0,1: 2 drone 91/89/91, 3 drone 91/87/86, 5 drone 72/69/68. Rastgele hamle asıl sebep değil → Ö3 düştü. Ö1 (sorumluluk payı) kullanıcının "ödül herkes için ortak" kararıyla çelişiyor → geri çekildi.
- Kullanıcı ilkesi (24 Ara): neredeyse hiç kural yok; tek ortak model; ödül bir noktaya kadar herkes için ortak, ground'lu ve ground'suz için ayrı ödül/kural yok, aynı mekanizmadan öğrenilsin. Kod: v3 ödülünde ground'a özel dal yok, ground yalnızca bir ağ düğümü (uyuyor). D55/D56 cezaları kişiye yazılır (ortak kurala uyar, ortak ödüle uymaz) → kullanıcıya soruldu.
- Öneri (onay bekliyor): sıfırdan, ~24 temsili koşul (ground var/yok, 2/3/5 drone, eşik 50/100/200), v6f, koşul başına ≥ 3.000 bölüm; D49–D59 sonra tek tek. Bench/val'de ortam kopyası yerine farklı harita.

**24 Aralık 11:40 — D60 başladı.** `tez_kontrol`, `tez_tam15` durduruldu; `bag_*` testi iptal (hepsi sıcak başlangıçlı). Koşan: `runs/sifir_s_sade`, `runs/sifir_s_tam` (sıfırdan, `temsil` 26 koşul, 90 bin bölüm = koşul başına ~3.460, 4'er işçi, en çok 16 saat, lr 3e-4 → 3e-5, ε 0,30 → 0,05, menzil 0,35'ten). Bitince `tools/egitim_sonrasi.py`: kol başına en iyi 3 model → `ana` 576 koşulda seçim haritaları → tek model → 2 saat test, ε = 0,05, çıktı `sonuclar/tablo_sifir/test/tablo.md`. Kullanıcı hedefi: tüm durumlar ≥ %80, cumaya kadar. Sınırlar: tek tohum; `s_tam` beş özelliği birlikte taşır (tek tek katkı için ablasyon gerekir). Eşik 50 / 5 drone / 10 hedef için elle ideal zincir ölçümü 17/20.

**24 Aralık 14:15 — D61: menzil ölçümü ve pay kaydırma.** `sifir_s_tam` 12.000. bölüm modeli, ground var'da zayıf 5 koşul (eşik 50: 3d/5h çoklu, 5d/5h çoklu, 5d/10h tek; eşik 100: 5d/3h çoklu, 5d/10h tek), 24 ortak harita (ana tohum 71901, eğitim/seçim/testte kullanılmaz), ε = 0. Hedef menzili 0,50 / 0,70 / 0,85 / 1,00 için başarı: 101/120, 62/120, 27/120, 18/120. En uzak hedef uzaklığı ÷ (drone × eşik) ortalaması: 0,37 / 0,52 / 0,62 / 0,72. O sırada bu koşullar eğitimde 0,55–0,80 menzildeydi. Zorluk artışı ile görülmemiş menzilin payları bu ölçümle ayrılamaz.
Uygulama: `s_sade` 20.000'de durur; `s_tam` 20.000 ölçümünden sonra yedeklenir (`runs/sifir_s_tam/yedek_20000`), `focus = 0.5`, 8 işçiyle sürer. Sürdürmede tekrar hafızası boş başlar. Seçim ve test yalnız `s_tam` adaylarıyla yapılır. İzlenecek risk: iyi koşulların gerilemesi.

**24 Aralık 14:56 — D61 güncellendi.** (1) Ölçüm: ground yok, 5 drone, 10 hedef iki koşulu, 24 yeni harita (tohum 71901), ε 0: 8.000 → 36/48, 16.000 → 44/48, 20.000 → 31/48 (16.000–20.000 farkı −27 ± 14 puan). Hepsi kopma, süre aşımı yok. Yorum: tek ortak model; bir koşul için güncelleme başka koşulun oturmuş davranışını bozuyor olabilir (kanıtlanmadı). (2) Hata bulundu: `with_reach_scale` yalnız `goal_layout(ground=True)`'u etkiler; ground yok hedefleri baştan beri tam menzilde. Focus ağırlığı buna göre düzeltildi (`experiments/pilot.py`). Daha önce "ground yok 50/5/3 hâlâ 0,35 menzilde" denmişti; yanlıştı. (3) 14:44–14:54 arası ilk focus denemesi (eski ağırlık) atıldı, `runs/sifir_s_tam/focus_ilk_deneme_14_44/`. (4) 14:56: iki kol 20.108'den sürüyor (`runs/zincir_d61b.log`); bitince `tools/egitim_sonrasi.py` iki kolun en iyi 3'er kaydını seçim haritalarında karşılaştırır, teki test edilir. 87 test geçti.

**24 Aralık 15:54 — D62 başladı.** Kullanıcı gerekçesi: mevcut gerginlik terimi potansiyel tabanlı (%90→%100 toplam 0,10, gevşeyince iade) → ağ "germek bedava, kopmak pahalı" görüyor; kopma nadir ve geç geldiği için hangi hareketin yol açtığı ayıklanamıyor. Çözüm: bedel germe sırasında adım adım, iadesiz, herkese (ortak ödül ilkesi; kişiye yazılan D55/D56 yolu kullanılmadı). Üç kol aynı 20.108. bölüm yedeğinden: `sifir_s_tam` (focus), `sifir_s_tam_lr3` (focus + lr 1e-4), `sifir_s_tam_gerg` (focus + D62); 4/4/3 işçi. 28.000'de karşılaştır, en zayıfı kapat. Zincir: `runs/zincir_d62.log` (biten kolların en iyi 3'er kaydı → seçim → test). 90 test geçti. Not: D62 sıfırdan değil, sıfırdan eğitilmiş modelin 20.000. bölümünden sürdürülüyor; teze yazılacak.
**24 Aralık 16:50 — `sifir_s_tam` (yalnız ağırlık, lr 3e-4) 28.000 ölçümünden sonra kullanıcı onayıyla durduruldu.** 28.000: toplam %63; `sifir_s_tam_lr3` %72 (+9,6 ± 4,7, 9/10 harita). Kayıt, `gerg` için aynı adımlı karşılaştırma noktası olarak kalır. Devam eden: `lr3` (4 işçi), `gerg` (3 işçi).
- 24 Ara 21:35: docs/3_YAPI_NASIL_ISLIYOR.md yazildi (yapinin duz dille anlatimi: gozlem, adaylar, olaylar, odul, olculen karar sikligi). Olcum: son 4000 egitim bolumunde 5 drone'lu gorevde bir drone ~14 adimda bir sorulur, ~30 adimda bir gorev degistirir, bolum basina ~90-100 degisim. Duzeltme: onceki mesajda 's_tam sure asimi %15' denmisti, dogrusu dogrulamada %4-6 (gerg %0-2).
- 24 Ara 22:10: tools/sorun_izle.py eklendi (normal GUI'den bagimsiz izleme penceresi; yalnizca okur). 4 senaryo: sorun 1 (esik 50, 5 drone, Test no 6), sorun 2 (sahipsiz bag, no 0), sorun 5 (uzak hedef, esik 100, no 3) + karsilastirma (no 0, basari). Model: sifir_s_tam_lr3/model/val_0032000.pt. Penceresiz kontrol (--kontrol) sonuclari tarama ile ayni; 90 test gecti.
- 24 Ara 23:35: kullanici istegiyle 5 rollu ekip calismasi baslatildi (kod sadelestirme, olcek analizi, odul analizi, kosu plani, akademik gereklilik + hakem, ayrica bagimsiz dogrulayici). Bu turda ekip mevcut hicbir dosyayi degistirmez (kosan egitimler ve sabahki test zinciri diskteki kodu kullaniyor); raporlar docs/ekip/ altina yazilir.
- **25 Ara 00:45 — DUZELTME: D62 hic calismadi.** sifir_s_tam_gerg kolunda config.json D62'yi acik gosteriyor ama egitici devamda ajan ayarini kayit dosyasindan kuruyor (pilot.py:282, reinforcementagent.py:1578); kayitta v3_stretch_frac 0.0, stretch_event False. gerg = sifir_s_tam'in (lr 3e-4) 3 iscili tekrari. 24 Aralik 15:54 sonrasi 'D62 ise yaradi / kopmayi erkene cekti' yorumlari GECERSIZ. Hata benim: kolu config.json'i elle degistirip kayittan devam ettirerek actim, ayarin iscilere ulastigini denetlemedim. Diskteki kod ile kosan lr3 sureci ayni davraniyor (64.000 kaydi, 14/14 dogrulama bolumu birebir). Ekip raporlari: docs/ekip/ (0_OZET_VE_KARARLAR.md ile basla).
- **25 Ara 01:00 — KULLANICI KARARI (S2):** karar degistirme maliyeti artik yalniz degistiren drone'a degil TUM EKIBE yazilacak; cezanin nedeni belli olmali (degisim bileseni ayri kalir, odul defterinde ayri satir). Uygulama: kosan egitimler ve sabahki test bittikten sonra, sifirdan kolda. Not: 5 drone'da degisim baskisi fiilen ~5 katina cikar; kilitlenme ve sure asimi izlenecek.
- **25 Ara 00:50 — v7 pilot basladi (kullanici talimati: bilimsel duzen, eskileri arsivle, 12 saat kostur).**
  - Durdurulanlar: sifir_s_tam_lr3 (67.160 bolum), sifir_s_tam_gerg (61.283 bolum), test zinciri (zincir_d62.sh). Eski kollar test haritalarinda (71004) olculmedi.
  - Arsiv: butun eski kosular `runs/arsiv_2026-12-24/` (kod kopyasi + OKU.md), eski tablolar `sonuclar/arsiv_2026-12-24/`.
  - Yeni kod: D63 degisim bedeli ekibe (`switch_shared`), D64 kopma bileseninde Huber esigi (`disc_huber_delta`), D65 oranli hafiza (`replay_mode="oranli"`), ayar korumasi + kod korumasi + kosu defteri (`runs/defter.csv`), varyantlar `v7_ref`, `v7_pkt`. 95 test gecti. Eski davranis varsayilanlarda degismedi.
  - Kollar: `v7_ref_s1` (bugunku duzen) ve `v7_pkt_s1` (D63 + D64 + D65 + D57 %30 tam menzil); ikisi sifirdan, tohum 1, 4 isci, 62.400 bolum ya da 12 saat, sabit lr 1e-4. On kayit: `docs/ON_KAYIT_v7_pilot.md` (kosudan once yazildi).
  - Haritalar: egitim 72001, izleme 72002; nihai secim 72003 ve nihai test 72004 MUHURLU. 71002-71004 artik gelistirme.
  - Bekleyen (egitim kodu disinda, kosu sirasinda yapilabilir): test tablosunda v3 odulu, kol basina secim, 8 saatlik test betigi.
- **25 Ara 01:00 — v7 pilot yeniden baslatildi.** Kullanici: degisim bedelinin kisiye yazilmasi iyi sonuc veriyorsa oyle kalabilir. D63 paketten cikarildi (olcum yok; ayri tek degisiklikli kolda sinanacak). Kollar: v7_ref_s1 ve v7_egt_s1 (D64 + D65 + D57 %30); odul iki kolda ayni. Ilk baslatma (5 dk) runs/arsiv_2026-12-24/iptal_v7_ilk_0050/ altinda. On kayda tarihli not dusuldu.

**25 Aralık 09:30 — kullanıcı kararları ve araç düzeltmeleri (eğitim koduna dokunulmadı; iki v7 kolu koşuyor).**
- **Sık karar değiştirme** (5 drone'da bölüm başına 90–104 değişim): kullanıcı "bu okey" dedi; sorun listesinden çıkarıldı, yalnız izlenir.
- **Başarı tanımı (kullanıcı):** bölüm başına 0/1 — bütün hedefler kopmadan ve süre dolmadan ziyaret edildiyse 1, kopma ya da zaman aşımı 0. Yüzdeler bu 0/1'lerin ortalamasıdır; tanıma dokunulmayacak.
- **6 günlük koşu:** sıfırdan, yeni tohumla başlayacak (kullanıcı onayı; başlatma emri ayrıca beklenir). ε konusu açık: kullanıcı "0,1–0,2'den hızla 0,05'e ya da baştan 0,05" önerdi; pilotta 0,30 → 0,05, ilk ~9.000 bölümde.
- **Gerilme cezası (D62) kuralı (kullanıcı):** denendiğinde sıkıntı çıkarır ya da katkı vermezse bu belgede yazılacak VE kullanıcıya BÜYÜK HARFLERLE bildirilecek.
- **Kod sadeleştirmenin tanımı (kullanıcı):** (1) eski denemelere ait kod ve sonuçlar arşiv klasörüne; (2) birleşebilen yardımcılar birleştirilir; (3) hiç kullanılmayan / işlevsiz kod silinir; (4) kalan kod kısa, okunaklı, anlaşılır. Koşular bitince yapılır.
- **Relay yerleşimi (kullanıcı):** relay'ler uç uca eklendiğinde gidilebilecek menzilin içinde durmalı; 0,99 gibi sınırda aralıkla yerleştirilmemeli (ground'lu durumlar için). Bugünkü durum: hedefler ground çevresinde 0,8 × drone × eşik yarıçapına atılıyor, "güvenli" relay 0,85, "gergin" relay 0,95 aralıkta duruyor; gerginlik payı 0,9'dan başlıyor → **gergin relay (0,95) ceza bölgesinin içinde kalıyor.** Koşulardan sonra ele alınacak (tek değişiklikli kol).
- **Test tablosu düzeltildi** (`tools/tablo_kosusu.py`): "Ödül ort." artık modelin eğitildiği ödül (eski v2 değil); bileşenler `tablo.csv`'de (`odul_ziyaret/basari/kopma/adim/degisim`). Eski tablolardaki ödül sütunu alıntılanmaz.
- **Nihai test betiği yazıldı** (`tools/nihai_test.py`): toplam süre bütçesi (varsayılan 8 saat); kol başına ön eleme → seçim haritaları → tek model → test haritaları. Mühürlü tohumlar (72003 / 72004) yalnız `--nihai` ile açılır, `runs/muhur_defteri.csv`'ye yazılır, test tohumu ikinci kez `--tekrar-onay` olmadan açılmaz. Prova (geliştirme tohumları, `kucuk` küme, 1 tur, 4 dk) çalıştı; prova sayıları sonuç değildir.

**25 Aralık 11:45 — v7 pilotu bitti (12 saat, iki kol 62.400 bölüm, tek tohum).** Ön kayıtlı karşılaştırma (`tools/v7_karsilastir.py --ref v7_ref_s1 --pkt v7_egt_s1`; son 3 ortak doğrulama: 56.000 / 60.000 / 62.400; görülmemiş 10 harita, ε = 0):
- **Asıl ölçü (eşik 50/100/200, 720 deneme): referans %69,6 → eğitim düzeni kolu %83,5; fark +13,9 puan, harita kümeli %95 aralık +10,8 .. +17,5.** Ön kayıttaki eşik (+7) aşıldı → eğitim düzeni paketi (D64 kopma kaybı + D65 oranlı hafıza + D57 tam menzil payı 0,3) **kabul**.
- Ground yok %85,6 → %95,3; ground var %53,6 → %71,7; 5 drone %52,8 → %72,5; kopma %30 → %15; zaman aşımı %0 → %1.
- Ground var + 5 drone: eşik 200 %65 → %93; eşik 100 %23 → %55; **eşik 50 %5 → %12 (çözülmedi; kopma %80, zaman aşımı %8).**
- Referans kol 16.000'de %88,8 ile zirve yaptı, sonra 60.000'de %64,6'ya kadar geriledi; paket kolu 40.000'den sonra %80–86 bandında kaldı. Farkın bir kısmı referansın bozulmasından gelir; 12.000–24.000 arasında referans öndeydi.
- Sınırlar: tek tohum; paket üç değişikliği birlikte taşır (tek tek katkı için ablasyon gerekir); izleme haritaları, test değil. Ayrıntılı kırılım: `sonuclar/KIYAS.md`.
