# 3 — Ödül analizi (24 Aralık 2026, gece)

Rol: ödül tasarımı analizcisi. Simülasyon koşturulmadı. Kaynaklar: kod okuması, `runs/` altındaki CSV dosyaları, kâğıt kalem hesabı ve önceki ölçümlerin ham çıktıları.

Hiçbir mevcut dosya değiştirilmedi. Yazılan dosyalar: bu rapor ve `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/` altındaki üç okuma betiği (Ek).

Her bulgunun yanında güven etiketi var:

- **[koddan]**: kod satırı okunarak doğrulandı.
- **[ölçüldü]**: CSV ya da önceki ölçüm dosyasından sayıldı.
- **[hesap]**: koddaki sabitlerle kâğıt kalem hesabı.
- **[tahmin]**: akıl yürütme; doğrulanmadı.

Not: `docs/3_YAPI_NASIL_ISLIYOR.md` diskte yok. Onun yerine kod, `docs/1`, `docs/2`, `sonuclar/hata_dokumu_24aralik.md` ve `sonuclar/yapi_kontrolu_24aralik.md` okundu.

---

## 1. Kısa sonuç

1. **Ödülün sıralaması doğru.** Başarı > gezinerek süre aşımı > durarak süre aşımı > kopma. Bu sıra her durumda, indirimle de korunuyor. [hesap]
2. **İndirim, n-adım ve parça birleştirme doğru uygulanmış.** Hata bulunmadı. [koddan]
3. **Ödül büyüklüğü darboğaz değil.** Kopma cezası (−2 ile −9,5) zaten bölümün en büyük kalemi. Zor dört hücrede doğrulamada kopma %63–97 (sekiz ölçümün altısında %80 ve üstü). Bu ödüle göre akılcı bir ağ, kopma olasılığı %50–63'ü geçince denemeyip süreyi doldurmalı; oysa süre aşımı `gerg`'de %0–3. Yani sorun teşvikte değil, ağın kopmayı öngörememesinde. [ölçüldü + hesap]
4. **Değişim maliyeti, 5 drone'lu bölümlerde ziyaret gelirinin tamamına yakın.** `gerg` eğitiminin son 10.000 bölümünde 5 drone'lu koşullarda bölüm başına 2,2–6,4; ziyaret geliri tabanı 5. Başarılı bölümlerde bile ziyaret başına yaklaşık 10 değişim var (2 drone'da 2). [ölçüldü]
5. **Değişim maliyeti, etkin yapıdaki tek "kişiye özel" kalem.** Yalnız değiştiren drone'un geçişine yazılıyor. Bu, "ödül ekibe ortak" ilkesiyle harfiyen çelişiyor. Kullanıcı kararı gerekli. [koddan]
6. **D62 germe cezası eşik 50'de bilgi taşımıyor.** 0,9'dan 1,0'a bir adımda geçiliyor; ceza kopmayla aynı adıma düşüyor ve 10 hedefli görevde kopma cezasının yaklaşık %3'ü kadar (0,25'e karşı ortalama 8). Ayrıca gevşe-ger döngüsünde tekrar tekrar ödeniyor ve "tam gergin" röle seçeneğini (D54) doğrudan vergilendiriyor. [koddan + hesap + ölçüldü]
7. **D62'nin faydası ya da zararı eldeki veriyle söylenemez.** Temiz kıyas yalnız 8.000 bölümlük (`sifir_s_tam` ile `gerg`, ikisi de öğrenme hızı 3e-4): 28.000. bölümde ana ölçüt %63'e karşı %70, tek tohum, belirsizlik payı içinde. [ölçüldü]
8. **Çoklu ziyarette iki küçük teşvik hatası var.** (a) Yaklaşma potansiyeli, hedef bekleme süresinden çıkarken sızdırıyor. (b) Durma cezası, bütün hedefler beklemedeyken de kesiliyor; ucuz bir rol değişimiyle "sahte hareket" yapmak durmaktan kârlı. [koddan + hesap]
9. **Kullanıcının "0,97 üstünde ödül alamazsa ceza" fikri, "depozito" biçiminde güvenli.** Germe bedeli kesilir, aynı gerilme sırasında ziyaret olursa geri verilir. "Vazgeçerse ceza" kısmı ise freni cezalandırır; yalnız "başka hedefe dönme" için ve ölçümden sonra denenmeli. [hesap + tahmin]
10. **"Cezayı kalan adıma göre başlat" fikri, eşik 50'de iadesiz cezayla çalışmaz.** Takipçi (0,80), güvenli röle (0,85) ve gergin röle (0,95) zaten kopmaya 2 / 1,5 / 0,5 adım uzakta duruyor. Bu fikir gözlem sütunu ve iadeli potansiyel olarak işe yarar. [hesap]

---

## 2. `s_tam_gerg` ödülünün tam dökümü

### 2.1 Formüller ve sabitler [koddan]

Kaynak: `algorithms/model.py` satır 610–685 (`_phi`, `_reward_v3`), 687–774 (`finish_step`); sabitler `runs/sifir_s_tam_gerg/config.json`.

Tanımlar: V = gereken toplam ziyaret (hedef × ziyaret sayısı). L = bölümün adım sınırı. `pv = 5 / V` = bir ziyaretin taban ödülü. kalan = (L − adım) / L.

| Kalem | Formül | Bileşen | Kime yazılır |
|---|---|---|---|
| Ziyaret | `pv × (1 + 0,5 × dmin / d_j)`; d_j = sürü merkezinden o hedefe uzaklık, dmin = merkezden en yakın ziyaret edilebilir hedefe uzaklık | ziyaret | herkese |
| Başarı | +3 | başarı | herkese |
| Adım | −1,5 / L her adım | adım | herkese |
| Durma (D37) | −6 / L, hiçbir drone hareket etmediyse ve kalan ziyaret varsa | adım | herkese |
| Süre aşımı | −1 | adım | herkese |
| Yaklaşma potansiyeli | `γΦ' − Φ`, Φ = −(en yakın drone-hedef uzaklığı) / 1224,4 | adım | herkese |
| Gerginlik potansiyeli (D34) | Φ'ye ek: −1,0 × max(0, oran − 0,9); oran = en gergin gerekli bağ / eşik | adım | herkese |
| Kopma (D41) | −(1 + 1 + 7,5 × kalan) = −2 ile −9,5 arası | kopma | herkese |
| Germe (D62) | −0,5 × pv × (uzama) / 0,1; yalnız oran 0,9–1,0 arasında yükselirken; iade yok | kopma | herkese |
| Değişim | −0,1 × pv, her rol/hedef değişiminde | değişim | **yalnız değiştiren drone'a** |
| Toparlama (D50), taşıma (D55), yatırım (D56) | kapalı (0) | — | — |

Terminalde Φ' = 0 alınır (kopma, başarı, süre aşımı). γ = 0,9995 (adım başına).

`lr3` kolu aynı ödülü kullanır, yalnız D62 germe satırı yoktur.

### 2.2 Tipik bölümlerde kalem büyüklükleri [hesap]

**Görev büyüklüğüne bağlı kalemler:**

| Görev | V | Bir ziyaret (taban–en çok) | Bir değişim | D62: 0,9 → 1,0 tam germe |
|---|---|---|---|---|
| 3 hedef, tek ziyaret | 3 | 1,67 – 2,50 | 0,167 | 0,833 |
| 5 hedef, tek | 5 | 1,00 – 1,50 | 0,100 | 0,500 |
| 3 hedef × 3 ziyaret | 9 | 0,56 – 0,83 | 0,056 | 0,278 |
| 10 hedef, tek | 10 | 0,50 – 0,75 | 0,050 | 0,250 |
| 5 hedef × 3 ziyaret | 15 | 0,33 – 0,50 | 0,033 | 0,167 |
| 10 hedef × 3 ziyaret | 30 | 0,17 – 0,25 | 0,017 | 0,083 |

Bölüm toplamı her görevde aynı: ziyaret 5 – 7,5, başarı +3.

**Eşiğe bağlı kalemler** (drone adımı 5 piksel):

| Eşik | Bir adımda oran değişimi | 0,9'dan kopmaya adım | D62'nin bir adımda kestiği pay | Gerginlik potansiyelinin en büyük değeri |
|---|---|---|---|---|
| 50 | 0,10 | 1 (iki drone zıt giderse 0,5) | tamamı (0,5 × pv) | 0,1 |
| 100 | 0,05 | 2 | yarısı | 0,1 |
| 200 | 0,025 | 4 | dörtte biri | 0,1 |

**Süreye bağlı kalemler** (L ölçülen ortalamalardan):

| L (örnek koşul) | Adım cezası / adım | Durma cezası / adım | Bir değişim kaç adımlık adım cezası | Bir değişim kaç adımlık durma cezası |
|---|---|---|---|---|
| 290 (50, 2 drone, 3 hedef, ground'lu) | 0,0052 | 0,0207 | 32 | 8 |
| 550 (50, 5 drone, 10 hedef, ground'lu) | 0,0027 | 0,0109 | 18 | 5 |
| 1000 (100, 5 drone, 10 hedef, ground'lu) | 0,0015 | 0,0060 | 33 | 8 |
| 3800 (10 hedef × 3 ziyaret) | 0,0004 | 0,0016 | 42 | 11 |

Yaklaşma potansiyeli adım başına en çok 5 / 1224 = 0,0041. 300 piksellik bir yaklaşmanın toplamı +0,245.

**Kopma cezası, kopma anına göre:**

| Kopma anı (adım / L) | 0,1 | 0,2 | 0,5 | 0,9 |
|---|---|---|---|---|
| Ceza | −8,75 | −8,00 | −5,75 | −2,75 |

**İndirimin etkisi** (γ = 0,9995): 100 adım sonrası 0,95; 500 adım 0,78; 1000 adım 0,61; 2000 adım 0,37. Yani 2000 adım sonra gelecek +3 başarı ödülü bugün 1,1 eder.

### 2.3 Gerçek bölümlerde defter [ölçüldü]

Kaynak: `runs/sifir_s_tam_gerg/bolumler.csv`, son 10.000 eğitim bölümü (45.543–55.543; keşif %5; ground'lu koşullarda müfredat menzili). Betik: `odul_defter.py`.

Sütunlar bölüm başına ortalama. "Değişim maliyeti" = değişim sayısı × 0,1 × pv. "Ziyaret tabanı" = 5 × kapsama (yakınlık eki hariç, en çok +%50). "Kopma cezası" yalnız kopan bölümlerin ortalaması. "Beklenen kopma" = kopma oranı × kopma cezası.

Değişim sayısı motorun ölçümüdür (rol, hedef ya da lider değişen drone). Ödülü kesen sayaçla çok yakın ama birebir aynı değil: güvenli röle ile gergin röle arası geçişi motor saymaz, ödül sayar.

| Koşul (ortam hariç) | V | Başarı | Kopma | Değişim | **Değişim maliyeti** | Ziyaret tabanı | Adım | Durma | Kopma cezası | Beklenen kopma |
|---|---|---|---|---|---|---|---|---|---|---|
| tek, var, 50, 2 drone, 3 hedef | 3 | %94 | %5 | 6 | 1,03 | 4,82 | 0,27 | 0,13 | 8,71 | 0,47 |
| tek, var, 200, 2 drone, 10 hedef | 10 | %92 | %6 | 19 | 0,95 | 4,88 | 0,80 | 0,04 | 5,22 | 0,30 |
| tek, yok, 500, 2 drone, 5 hedef | 5 | %100 | %0 | 9 | 0,90 | 4,99 | 0,50 | 0,00 | 7,89 | 0,04 |
| tek, yok, 200, 3 drone, 5 hedef | 5 | %99 | %1 | 11 | 1,13 | 4,99 | 0,55 | 0,00 | 7,57 | 0,07 |
| çoklu, var, 50, 3 drone, 5 hedef | 15 | %49 | %51 | 65 | 2,18 | 3,85 | 0,50 | 0,35 | 7,61 | 3,91 |
| tek, yok, 200, 5 drone, 5 hedef | 5 | %95 | %5 | 22 | 2,16 | 4,86 | 0,63 | 0,00 | 7,99 | 0,37 |
| tek, yok, 50, 5 drone, 10 hedef | 10 | %63 | %37 | 84 | 4,22 | 3,75 | 0,65 | 0,04 | 7,75 | 2,84 |
| tek, var, 200, 5 drone, 5 hedef | 5 | %78 | %22 | 45 | 4,49 | 4,44 | 0,60 | 0,03 | 7,23 | 1,56 |
| **tek, var, 50, 5 drone, 10 hedef** | 10 | %37 | %63 | 72 | **3,61** | 3,15 | 0,41 | 0,02 | 7,97 | **5,00** |
| **tek, var, 100, 5 drone, 10 hedef** | 10 | %35 | %63 | 128 | **6,40** | 3,17 | 0,67 | 0,03 | 6,73 | **4,23** |
| **çoklu, var, 50, 5 drone, 5 hedef** | 15 | %30 | %69 | 113 | **3,76** | 2,91 | 0,44 | 0,09 | 7,91 | **5,49** |
| **çoklu, var, 100, 5 drone, 3 hedef** | 9 | %45 | %54 | 86 | **4,76** | 3,09 | 0,45 | 0,11 | 8,03 | **4,34** |
| çoklu, yok, 200, 5 drone, 10 hedef | 30 | %74 | %26 | 168 | 2,80 | 4,24 | 0,62 | 0,06 | 8,09 | 2,11 |
| çoklu, var, 500, 5 drone, 10 hedef | 30 | %95 | %5 | 276 | 4,60 | 4,90 | 0,78 | 0,04 | 6,99 | 0,37 |

Aynı dört zor koşul, **doğrulamada** (keşifsiz, tam menzil; son 3 ölçüm; aynı 10 harita 3 kayıt noktasında = 30 bölüm, 30 bağımsız harita değil):

| Koşul | Kol (ölçüm bölümleri) | Başarı | Kopma | Süre aşımı | Değişim | Değişim maliyeti | Ziyaret tabanı | Beklenen kopma |
|---|---|---|---|---|---|---|---|---|
| tek, var, 50, 5, 10 | gerg (44.012 / 48.014 / 52.016) | %3 | %97 | %0 | 62 | 3,11 | 0,97 | 7,92 |
| tek, var, 50, 5, 10 | lr3 (52.000 / 56.000 / 60.000) | %3 | %97 | %0 | 58 | 2,89 | 1,52 | 7,42 |
| çoklu, var, 50, 5, 5 | gerg | %7 | %93 | %0 | 33 | 1,10 | 0,66 | 8,20 |
| çoklu, var, 50, 5, 5 | lr3 | %0 | %93 | %7 | 134 | 4,47 | 1,48 | 7,16 |
| çoklu, var, 100, 5, 3 | gerg | %10 | %87 | %3 | 113 | 6,26 | 1,19 | 7,16 |
| çoklu, var, 100, 5, 3 | lr3 | %10 | %63 | %27 | 221 | **12,25** | 2,26 | 4,31 |
| tek, var, 100, 5, 10 | gerg | %17 | %83 | %0 | 134 | 6,68 | 2,10 | 5,87 |
| tek, var, 100, 5, 10 | lr3 | %17 | %80 | %3 | 107 | 5,37 | 2,47 | 5,02 |

**Başarılı bölümlerde ziyaret başına değişim** (`gerg` eğitim, son 10.000 bölüm; başarılı bölümlerin ortalama değişimi / V):

| Drone | Ground'lu | Ground'suz |
|---|---|---|
| 2 | 1,8 – 2,1 | 1,8 – 2,9 |
| 3 | 3,8 – 5,1 | 2,2 – 2,9 |
| 5 | 9,2 – 12,0 | 4,4 – 12,4 |

5 drone'lu, ground'lu bir ekip her ziyaret için yaklaşık 10 değişim yapıyor. Maliyeti 10 × 0,1 × pv = **bir ziyaret ödülünün tamamı**. 2 drone'da beşte biri.

**Karar anlarının yarısı değişimle bitiyor** (`gerg` eğitim): karar anı başına değişim 2 drone'da 0,41, 3 drone'da 0,40, 5 drone'da 0,47. 100 adımda değişim sayısı: 2 drone 4, 3 drone 7, 5 drone 15; eşik 200'de 8, eşik 100'de 10, eşik 50'de 14; ground yok 7, ground var 15. `lr3` aynı tabloyu veriyor (3 / 6 / 16). Betik: `odul_karar.py`.

**Değişim sayısı ödüle değil eğitim dağılımına tepki veriyor.** Üç kolun ortak geçmişinde 5 drone'lu doğrulama bölümlerinde ortalama değişim 20.000. bölümde 57 idi. Zor koşullara ağırlık verilince (D61) ödül değişmediği halde 24.000'de 117–136'ya çıktı. Betik: `odul_d62_ab.py`.

### 2.4 Hangi kalem baskın, hangisi gürültüde kayboluyor

Büyükten küçüğe, bölüm başına:

| Sıra | Kalem | Büyüklük | Not |
|---|---|---|---|
| 1 | Kopma (terminal) | 0 ya da −5 ile −9,5 | Ya hep ya hiç. Zor hücrelerde beklenen değeri −4 ile −8. Öğrenme hedefinin oynaklığını bu belirliyor |
| 2 | Ziyaret | +5 ile +7,5 | V parçaya bölünmüş |
| 3 | Değişim | −0,7 ile −12 | 5 drone'da ziyaret gelirine denk. Ama tek karar başına yalnız 0,017–0,167 |
| 4 | Başarı | +3 (uzun bölümde bugünkü değeri ~1,1) | |
| 5 | Adım + süre aşımı | −0,3 ile −0,9; süre aşımı −1 (nadir) | |
| 6 | Durma | 0 – 0,4 (en çok 1,24) | Çoklu ziyaret koşullarında daha yüksek |
| 7 | D62 germe | Kopan bölümde en az 0,5 × pv; üst sınır 3,7 × pv | **Bölüm başına toplamı hiçbir yere kaydedilmiyor** |
| 8 | Yaklaşma potansiyeli | adım başına ≤ 0,004 | İadeli; net etkisi sabit |
| 9 | Gerginlik potansiyeli (D34) | ≤ 0,1, iadeli | Gürültü düzeyinde |

**Gürültüde kaybolanlar:**

- **D34 gerginlik potansiyeli.** En çok 0,1 ve gevşeyince, hatta kopunca geri veriliyor. Etkisiz ama zararsız.
- **D62, eşik 50'de.** Aşağıda (3d).
- **Tek bir değişimin maliyeti.** Toplam Q'nun ölçeği −9,5 ile +10,5 arası. Ağın "aynı kal" ile "değiş" arasında görmesi gereken fark 0,017–0,167. Bu fark, ağın kopma tahminindeki hatadan küçükse karar yazı turaya döner. `yapi_kontrolu_24aralik.md` ağın kopma Q'sunun güvenli adayı koparandan ayırma başarısını 0,70 ölçmüş (kusursuz 1,0, aynı girdilerle küçük ağ 0,89). Değişim kararlarındaki Q farkının kendisi **ölçülmedi** (öneri Ö2).

---

## 3. Tutarlılık ve teşvik denetimi

### (a) Kopmak, sona kadar durmak, süre aşımı: sıralama doğru mu? — **Evet** [hesap]

Kalan süre oranı k iken, indirimsiz:

| Seçenek | Bedel |
|---|---|
| Şimdi kop | −(2 + 7,5 k) |
| Sona kadar dur | −(1 + 7,5 k) |
| Sona kadar gezin (ilerlemeden hareket et) | −(1 + 1,5 k) |

Kopma, durmaktan her an tam 1 puan kötü. İndirimle fark büyüyor, çünkü kopma hemen, durma zamana yayılı ödeniyor:

| L, adım | Kop | Sona kadar dur (bugünkü değer) | Sona kadar gezin (bugünkü değer) |
|---|---|---|---|
| 550, 110. adım | −8,0 | −6,19 | −1,88 |
| 1000, 200. adım | −8,0 | −5,62 | −1,66 |
| 3800, 760. adım | −8,0 | −3,30 | −0,84 |

Sıralama hiçbir durumda bozulmuyor. D41'in amacı sağlanıyor.

**Üç yan etki:**

1. **"Riskli işi sona bırak" teşviki.** Kopma cezası zamanla 7,5 / L hızıyla azalıyor, adım cezası 1,5 / L hızıyla birikiyor. Ağ kopma olasılığını %20'den (1,5 / 7,5) yüksek görüyorsa riskli hamleyi ertelemek kârlı. Durmadan ertelemenin en ucuz yolu birilerini hareket ettirmek, yani rol değiştirmek. Bunun davranışı sürdüğü **ölçülmedi**; zor dört hücrede kopmalar erken geliyor (kopan bölümlerde adım / L, iki kolun eğitim ve doğrulama ortalamalarında 0,09–0,43), yani ağ ertelemeyi başaramıyor.
2. **Denemeye değer mi?** Başarının kalan getirisi G iken, denemek süreyi doldurmaktan şu olasılığın altında kârlı: `p < (G + 1,5k + 1) / (G + 2 + 7,5k)`. Bölüm başında (G ≈ 9,5, k = 1) eşik %63; son hedefte (G ≈ 3,5, k = 0,8) %50. Zor dört hücrede doğrulamada ölçülen kopma oranı %63–97 (sekiz ölçümün altısında %80 ve üstü). Yani bu ödüle göre akılcı bir ağ o hücrelerin çoğunda uzak hedefi **denememeli**, süreyi doldurmalı. Oysa süre aşımı `gerg`'de %0–3. Ağ, riski olduğundan küçük görüyor. **Sorun ödül sıralaması değil, kopma değerinin öğrenilememesi.**
3. **Durmak neredeyse kopmak kadar pahalı** (fark 1 puan, indirimsiz). Bu, kullanıcının K2/K4 kararının sonucu ve bilinçli. Kısa beklemeler ucuz (20 adım, L = 700: 0,17).

### (b) γ = 0,9995, 5 adımlı getiri, parça indirimi — **Doğru** [koddan]

- `finish_step` satır 726–730: her açık geçişte `R += disc × r`, sonra `disc *= γ`. Geçiş kapanınca ödül Σ γ^i r_i, indirim γ^k.
- `combine` satır 536–548: R = R₁ + g₁R₂ + g₁g₂R₃ …, indirim çarpım, sonraki durum sonuncununki.
- Hedef, `Learner.train_batch` satır 1519: `y = R + indirim × (1 − bitti) × Q_hedef(s', a*)`.
- Terminalde kuyruk bütün kısaltılmış getirilerle boşalıyor (`_flush_drone`).
- Değişim maliyeti, değişimi yapan yeni geçişin ilk adımına yazılıyor (doğru eylem).
- Sonraki durumdaki en iyi aday aranırken geçersiz aday sorunu yok: aday listesi geçersizleri baştan eliyor ve sıralı kararda (D42) adım başına tek drone seçiyor.

Hata değil, bilinen sınırlar: 5 adımlı getiri eski politikanın kararlarını düzeltmesiz kullanıyor (`yapi_kontrolu`: hafızanın ortanca yaşı 19.615 bölüm). Uzun görevlerde (L ≈ 3800) başarı ödülü indirimle üçte birine iniyor.

### (c) Potansiyel terimleri Ng ve ark. koşulunu sağlıyor mu? — **Tek ziyarette evet, çoklu ziyarette küçük bir sızıntı var** [koddan]

Sağlananlar:

- Biçim `γΦ(s') − Φ(s)`; kopma, başarı ve süre aşımında Φ' = 0 (satır 647–649).
- Süre aşımının terminal sayılması doğru: kalan süre gözlemde var.
- Parça ve n-adım toplamları teleskopik: Σ γ^i (γΦ_{i+1} − Φ_i) = γ^k Φ_k − Φ_0.

Sorunlar:

1. **Çoklu ziyarette sızıntı.** Motor her adımın başında bekleme süresi dolan hedefleri serbest bırakıyor (`engine.py` satır 346–352), sonra durumu kuruyor. Ödül ise bir önceki adımın sonundaki durumla hesaplanmıştı. Φ "ziyaret edilebilir" hedeflere baktığı için (`_visitable`) iki hesap arasında Φ değişiyor ve bu fark hiçbir geçişe yazılmıyor. Olay başına büyüklük (uzaklık farkı) / 1224; 200 piksel için 0,16. Bu, 5 hedef × 3 ziyaret görevinde yarım ziyaret ödülü, 10 hedef × 3 ziyarette bir ziyaret ödülü. Bölüm başına olay sayısı **ölçülmedi** (en çok 2 × hedef sayısı). Sonuç: çoklu ziyarette yaklaşma terimi tam potansiyel değil; bekleyen hedefin yanında durmak hafifçe cezalanıyor.
2. **D34 ve D62 aynı parametreyi paylaşıyor.** `v3_tension_from` hem gerginlik potansiyelinin, hem germe cezasının, hem de "geren drone'a tekrar sor" olayının eşiği. Biri değiştirilince üçü değişir; ayrı ablasyon yapılamaz.
3. **Potansiyel kopmada iade ediliyor.** Bu Ng koşulunun gereği ve doğru. Ama şu anlama geliyor: iadeli gerginlik terimi, ne kadar büyütülürse büyütülsün, "germek pahalıdır" bilgisini öğretemez; yalnızca adım adım yön ipucu verir.
4. **Yaklaşma potansiyeli yalnız en yakın drone-hedef çiftine bakıyor.** Uzak hedefe giden ikinci liderin ilerlemesi hiç ödül üretmiyor. Hata değil, tasarım; "uzak hedef" sorununa yardım etmiyor.

### (d) D62 germe cezası (iadesiz): ağ bunu nasıl sömürür ya da yanlış öğrenir?

1. **Eşik 50'de uyarı değil, ek fatura.** [hesap + ölçüldü] 0,9 → 1,0 tek adım. `uyari.json` (`gerg` 48.014 modeli, keşifsiz, 5 drone'lu 7 koşul × 8 harita): eşik 50'deki 16 kopmanın 9'unda bağ kopmadan önce en çok 1 adım 0,9'un üstündeydi (3'ünde hiç). Ceza kopmayla aynı ya da komşu adıma düşüyor: 0,25 (10 hedef) karşı ortalama −8. Ağ için ayırt edilemez.
2. **Gevşe-ger döngüsünde tekrar tekrar ödeme.** [koddan] 0,90 → 0,95 → 0,90 → 0,95 her turda 0,25 × pv keser. Eşik 50'de hareket kurallarının kendisi oranı adım başına 0,1–0,2 oynatıyor: adım 5 piksel (eşiğin %10'u), röle güncelleme bandı 10 piksel (%20). Bu titremenin kestiği ceza karardan bağımsız gürültü. Aynı ölçümde bölüm başına 0,9 üstünde geçen adım ortalaması: eşik 50'de 7,4, eşik 100'de 13,0, eşik 200'de 3,9. Bunların kaçının yeni germe olduğu **ölçülmedi**.
3. **"Tam gergin" röleyi (D54) vergilendiriyor.** [hesap] Gergin röle 0,95'te durur. Darboğaz 0,9'un altından 0,95'e her çıktığında ekip 0,25 × pv öder. Bir yandan seçenek sunulup öbür yandan cezalandırılıyor.
4. **Gerekli uzanmayı vergilendiriyor.** [hesap] Ground'lu, 5 drone'lu koşullarda en uzak hedef 4 × eşik uzakta olabilir. Dört röle kusursuz hizada 0,85'te dursa liderin bağı 0,60 kalır; hizasızlıkta 0,9'u aşmak gerekir. Ceza, gerekli hamleyle gereksiz olanı ayırmıyor.
5. **"0,9 altında kalıp hiç uzanmama" görülmedi.** [ölçüldü] `gerg` doğrulamasında süre aşımı %0–10; `lr3`'te daha yüksek (%0–27). Çekingenlik belirtisi yok.
6. **Kopma bileşenine yazıldığı için ayrı izlenemiyor.** [koddan] Bölüm başına toplam germe cezası kaydedilmiyor. Ödül payı tablosuna giremez.
7. **Fayda kanıtı yok.** [ölçüldü] Temiz kıyas (öğrenme hızı ikisinde 3e-4): `sifir_s_tam` ile `gerg`, ana ölçüt 24.000'de %59 / %62, 28.000'de %63 / %70. 240 bölümde iki oran farkının belirsizliği yaklaşık ±9 puan; tek tohum; işçi sayısı 4 / 3. `gerg` sonra 32.006'da %75'e çıkıp 52.016'da %62'ye indi. `gerg` ile `lr3` kıyası öğrenme hızı farkı yüzünden zaten geçersiz. Ayrıca `s_tam_gerg` iki değişikliği birlikte açıyor (ceza + olay); hangisinin etkisi olduğu ayrılamaz.

### (e) Değişim maliyeti yalnız değiştiren drone'a yazılıyor: ilkeyle çelişir mi? 100 değişimi neden caydırmıyor?

**Çelişiyor.** [koddan] `finish_step` satır 728–729: `if d in self.changed_now` ise yalnız o drone'un geçişine. Dosyanın başındaki açıklama da bunu söylüyor: "Takım bileşenleri herkese, değişim maliyeti yalnızca değiştiren drone'a yazılır." D55 ve D56 tam bu mekanizmanın üstüne kurulmuştu ve "kişiye özel" diye rafa kaldırıldı. Aynı ölçüt uygulanırsa değişim maliyeti de kişiye özel bir cezadır. Ya ortak yazılmalı ya da "eylem maliyeti" olarak açık bir istisna sayılmalı. **Karar kullanıcının.**

**Neden caydırmıyor?**

1. **Her drone toplamın beşte birini görüyor.** [koddan + ölçüldü] 5 drone'lu, ground'lu, eşik 50, 10 hedefli koşulda (`gerg` eğitim) 72 değişim = 3,61. Drone başına 14 değişim = 0,72. Bütün 5 drone'lu koşullarda drone başına 0,43–1,28; 2 drone'lu koşullarda 0,45–0,67. Yani tek bir drone'un gördüğü fatura, ekip 5 kişiyken de 2 kişiyken de yaklaşık aynı; ekibin toplam faturası ise 2–6 kat.
2. **Zincirleme etki fiyatlanmıyor.** [koddan] Bir drone değişince diğerlerine karar anı doğuyor ("başka drone değişti" olayı). `yapi_kontrolu`: değişimlerin %44'ünü yalnızca bu olay başlatıyor, %22'si 10 adım içinde eski göreve dönüyor (`lr3` 56.000). Tetiklenen değişimlerin maliyeti başkasının geçişine yazıldığı için tetikleyen drone bunu hiç görmüyor.
3. **Karar başına maliyet, Q hatasının altında.** [tahmin] 5 drone ve 10 hedefte bir drone'un yaklaşık 25 adayı var. "Aynı kal" tek aday; kalan 24 adayın Q'larında küçük bir hata olsa en yükseği "aynı kal"ı 0,05'lik marjla kolayca geçer. Karar anlarının %47'sinin değişimle bitmesi bununla uyumlu. Q farkı dağılımı **ölçülmedi**.
4. **Yapı zaten her ziyarette herkese soruyor.** [koddan + ölçüldü] Ziyaret olayı bütün drone'lara karar anı açıyor. Ziyaret başına değişim drone sayısıyla orantılı (2 drone'da 2, 5 drone'da 10). Ziyaret geliri ekip büyüklüğünden bağımsız (5), değişim gideri ekip büyüklüğüyle doğrusal artıyor.
5. **Durma cezasıyla ters teşvik.** [hesap] Bir değişim, 5–20 adımlık durma cezasından ucuz. Ekip beklemek zorundaysa ya da kilitlendiyse, birkaç adımda bir rol değiştirip hareket üretmek durmaktan kârlı.

### (f) Beş bileşenli Q'nun ölçeği öğrenmeyi bozuyor mu? — **Ölçülemedi; risk var** [koddan + tahmin]

- Hedef aralıkları: kopma 0 ile −9,5 (ya hep ya hiç); ziyaret 0 ile 7,5; başarı 0 ile 3; adım yaklaşık −2,5 ile +0,3 (durmayla −8,5'e kadar); değişim drone başına 0 ile yaklaşık −3.
- Kayıp: bileşen başına Huber (eşik 1,0), bileşenler eşit ağırlıkla toplanıyor; gradyan kırpma 10.
- Kopma olasılığı %50 civarındaki durumlarda kopma hedefinin doğal oynaklığı ±4. Hata 1'i aştığında Huber doğrusal bölgede çalışır; örnek başına gradyan ±1. Küçük bileşenler (değişim, adım) karesel bölgede, gradyanları hatalarıyla orantılı ve küçük. Ortak gövdeyi kopma ve ziyaret başlıkları sürükler.
- Eylem toplam Q'ya göre seçiliyor. Toplamın hatasını en oynak bileşen belirler; 0,05'lik değişim farkı bunun içinde kaybolur.
- Bileşen başına kayıp hesaplanıyor (`Learner.last_loss_comp`) ama pilot eğitici kaydetmiyor. Bu yüzden "bozuyor" denemez, "ölçülmedi" denir.
- Kopma cezasının 7,5'lik kısmının 6'sı durma cezasından (D37, `v3_stall_total = 6`) geliyor. Durma cezası küçülürse D41 formülü sıralamayı kendiliğinden korur ve kopma aralığı daralır. Karşılığında durma geri gelebilir (`pilot_v6b`'de görüldü).

### (g) Ortak ödül, karar vermeyen drone'un geçişine de yazılıyor mu? — **Evet** [koddan]

`finish_step` satır 726–727, açık olan bütün geçişlere yazar. Her drone'un tek bir açık geçişi vardır; son kararından bir sonraki kararına kadar ekibin bütün ödülünü biriktirir.

Sonuçları:

1. **Kuramsal olarak doğru.** Ortak ödüllü bağımsız öğrenicide her geçiş "bu durumda bu kararı verdim, sonra ekip şunu kazandı" örneğidir.
2. **Seyirci örnekleri çoğunlukta.** [hesap] 5 drone'lu bir kopmada kopma cezası 5 terminal geçişe yazılır; en çok biri ya da ikisi kopmaya yol açan karardır. n-adım kuyruğuyla bir kopma 25'e kadar terminal örnek üretir. Kopma başlığının eğitim verisinin kabaca %80'i "ben bir şey yapmadım, ekip koptu" örneği.
3. **Uzun parçalar.** Olaysız drone 50 adıma kadar (`event_max_wait`) karar vermez. Geçişi eski bir durumdan başlar ve o durumda kopmayı öngörecek bilgi olmayabilir.
4. **Beklenen etki.** [tahmin] Kopma başlığı "bu durum ne kadar tehlikeli"yi öğrenir, "hangi aday tehlikeli"yi zayıf öğrenir. `yapi_kontrolu`'nun ölçtüğü zayıf ayırma (0,70'e karşı 0,89) bununla uyumlu; nedensellik kanıtlanmadı.

Kısıtlar içinde çare ödülde değil, geçişin kuruluşunda: seyirci drone'un geçişini her ekip kararında kapatıp "aynı kal" eylemiyle yeniden açmak. Parçalar kısalır, hedef taze durumdan kurulur. Hafızada daha çok geçiş demek (kullanıcı izin verdi). Bu öneri öğrenme yapısı analizcisinin alanında; burada yalnız not edildi.

---

## 4. Kullanıcının iki fikri (ikisi de ORTAK ceza olarak)

### 4.1 Fikir (i): ceza bölgesini kopmaya kalan adıma göre başlatmak

Kalan adım `s = (eşik − bağ) / 5`. "k adım kala başlat" demek, bölgeyi `1 − 5k / eşik` oranında başlatmak demek:

| k | Eşik 50 | Eşik 100 | Eşik 200 |
|---|---|---|---|
| 2 adım | 0,80 | 0,90 | 0,95 |
| 3 adım | 0,70 | 0,85 | 0,925 |
| 4 adım | 0,60 | 0,80 | 0,90 |

Hareket kurallarının drone'ları tuttuğu yerler:

| Kural | Oran | Eşik 50'de kalan adım | Eşik 100 | Eşik 200 |
|---|---|---|---|---|
| Takipçi (Slave) | 0,80 | 2 | 4 | 8 |
| Güvenli röle (D52) | 0,85 | 1,5 | 3 | 6 |
| Gergin röle (D54) | 0,95 | 0,5 | 1 | 2 |

**Ana bulgu:** eşik 50'de normal dizilim zaten kopmaya 0,5–2 adım uzakta. k ≥ 2 seçilirse ekip normal çalışırken sürekli ceza bölgesinde olur. İadesiz ceza burada her titremeyi keser. Eşik 50'de "erken uyarı"yı ödül veremez; fiziksel pay 1–2 adım.

| Seçenek | Formül | Beklenen davranış değişikliği | Risk | Gereken gözlem | Ablasyonda ayrı ölçüm |
|---|---|---|---|---|---|
| **A. Bugünkü (oran 0,9)** | −0,5 pv × uzama / 0,1 | Eşik 100/200'de 2–4 adım uyarı; eşik 50'de yok | Tekrar ödeme; D54'ü vergilendirme | Var (oran, 0,9 alarmı) | `s_tam` ile `s_tam_gerg` |
| **B. Kalan adım, iadesiz** | Bölge başı `1 − 5k/eşik`; aynı ceza | Eşik 50'de sürekli ceza | **Yüksek**: normal dizilimi cezalandırır, gürültü | "Kalan adım" sütunu | Önerilmez |
| **C. Dar pencere (son 1 adım)** | Bölge başı `1 − 5/eşik` | Eşik 50'de bugünküyle aynı; eşik 200'de uyarı kısalır | Fayda yok | — | Önerilmez |
| **D. Yalnız yeni rekor** | Bölgeye girişte tepe = 0,9. Ceza = 0,5 pv × (yeni tepe − eski tepe) / 0,1. Oran 0,85'in altına inince tepe sıfırlanır | Titreme ve gevşe-ger bedava olur; gerilme başına toplam en çok 0,5 pv | Düşük. Eşik 50'de kopmayı önlemez | Tepeyi gösteren 1 genel sütun (ceza geçmişe bağlı; ağ görmezse ödül tutarsız görünür) | Üç kol: kapalı / A / D |
| **E. Kalan adım, iadeli (potansiyel)** | Φ ek = −λ × max(0, 1 − s/k) | Sabit dizilimde akış sıfır; yaklaşırken eksi, uzaklaşırken artı ipucu. Optimal politika değişmez | Düşük. Kopmada iade eder, "germek pahalı" öğretmez | "Kalan adım" sütunu | D34'ün yerine; λ ∈ {0, 1, 5} |

**Öneri:** B ve C yapılmasın. D62 kalacaksa D biçimine çevrilsin. "Kalan adım" fikri gözleme sütun olarak (karar ağı bunu görsün) ve istenirse E biçiminde girsin.

### 4.2 Fikir (ii): "en gergin bağ 0,97'yi geçmişken lider ödül almazsa / almaya çalışmazsa / hedefinden vazgeçerse ceza"

Üç ayrı şart, üç ayrı tanım. "Kırmızı bölge" = en gergin gerekli bağ / eşik > 0,97.

**(ii-1) "Ödül almazsa" → Depozito.** Önerilen biçim.

- Tanım: gerilme sırasında germe bedeli kesilir (4.1 D ile aynı) ve "emanet" hesabında tutulur. Aynı gerilme bitmeden bir ziyaret olursa emanet ekibe geri verilir. Ziyaret olmadan gevşenirse emanet yanar; ek ceza yok.
- Formül: kesinti `c_t = 0,5 pv × (tepe artışı) / 0,1`; emanet `E += c_t`; ziyaret adımında ödül `+E`, `E = 0`; oran 0,85'in altına inince `E = 0`.
- Büyüklük: gerilme başına en çok 0,5 pv (10 hedefte 0,25).
- Yazıldığı yer: kopma bileşeni, herkese. İzlenebilsin diye ayrıca kaydedilir.
- Beklenen davranış: işe yarayan germe bedava, boşa germe 0,5 pv. Uzak hedefe uzanmanın vergisi kalkar; hedefe varamayacak zincirle yola çıkmak cezalanır.
- Sömürü: net kazanç en çok sıfır, sağılamaz. Zayıf nokta: iade ortak olduğu için başka bir liderin ilgisiz ziyareti de emaneti geri verir.
- Risk: düşük. Gevşemek ek ceza getirmiyor, fren cezalanmıyor.
- Gereken gözlem: 1 genel sütun "bekleyen emanet" (E / (0,5 pv), 0–1).
- Ablasyon: `s_tam` / D / D + depozito, aynı tohumlar. Ölçülecek: gerilme sayısı, ziyaretle biten gerilme payı, kırmızı bölgede kopma oranı, süre aşımı.

**(ii-2) "Almaya çalışmazsa" → Kırmızı bölge kirası.** İsteğe bağlı.

- Tanım: oran > 0,97 iken ziyaret olmayan her adım için küçük ortak kesinti.
- Formül: −0,05 pv / adım (10 adım = yarım ziyaret ödülü).
- Beklenen davranış: kırmızı bölgede oyalanmamak; ya ziyareti bitir ya gevşe.
- Sömürü: kazanç üretmez.
- Risk: orta. Lider, zincirin geri kalanı yetişsin diye beklerken de keser. Sıralı kararda (adım başına tek drone) yetişme birkaç adım sürer; lider geri çekilmeyi öğrenebilir, çırpınma artabilir.
- Gereken gözlem: 0,97 bayrağı ya da ince ölçekli oran. Bugünkü oran sütunu 3'e bölünmüş; 0,9 → 1,0 arası 0,300 → 0,333 görünüyor.
- Ablasyon: depozitonun üstüne tek bayrak. Depozito tek başına ölçülmeden açılmasın.

**(ii-3) "Fikrini değiştirirse" → Ortak vazgeçme cezası.** Dikkatle.

- Tanım: oran > 0,97 iken bir lider, ziyaret edilmemiş hedefini bırakan bir karar verirse ekibe ortak ceza.
- Formül: −0,3 pv × yatırım; yatırım D56'daki gibi (kat edilen yolun payı, 0–1). Bütün açık geçişlere.
- İki alt biçim:
  - **3a, her bırakma**: lider → takipçi / röle / çapaya dön / serbest dahil.
  - **3b, yalnız başka hedefe dönme**: lider → başka hedefin lideri.
- Değerlendirme: 0,97'de eşik 50'de pay 1,5 piksel. Hedef o payla alınamıyorsa kopmamanın tek yolu bırakmaktır. **3a freni cezalandırır.** Gerçek değerlerde kopma hâlâ çok daha pahalı (−2 ile −9,5'e karşı en çok 0,5), ama ağın kopma tahmini zaten gürültülü; frenin üstüne 0,15–0,5 koymak en tehlikeli durumda yanlış seçimi kolaylaştırır. D55/D56'da 0,97 üstüne muafiyet tam bu yüzden konmuştu.
- 3b veriyle uyumlu: `gergin2.txt` (25 kopma): kopmadan önceki son kararların 10'u "gergin drone, bağın ters ya da yan yönünde lider oldu"; aynı yönde lider olan 2. Yani zararlı karar geri çekilmek değil, gerginken yana dönmek.
- Risk: 3a yüksek, 3b orta. Küçük örnek (25 kopma).
- Gereken gözlem: aday başına 1 sütun "bu aday ortak vazgeçme cezası doğurur" ve 0,97 bayrağı.
- Ablasyon: önce ölçüm (yeniden eğitim gerekmez): 0,97 üstünde verilen lider kararlarından sonra 10 adım içinde kopma oranı, "aynı kal" / "başka hedef" / "geri çekil" ayrımıyla. 3b ancak "başka hedef" belirgin kötüyse eğitilsin.

**D56 ile fark:**

| | D56 (rafta) | (ii-3) |
|---|---|---|
| Kime yazılır | Yalnız bırakan lidere | Herkese |
| Ne zaman | Oran ≤ 0,97 iken | Oran > 0,97 iken |
| 0,97 üstü | Muaf (geri çekilmek fren) | Tam burada kesilir |
| Büyüklük | 0,3 pv × yatırım | Aynı |
| Kısıtla uyum | Kişiye özel, uymuyor | Ortak, uyuyor |

İkisi birbirinin tersi bölgede çalışıyor. (ii-3) D56'nın "ortak hâli" değil; yeni bir kural.

---

## 5. Kısıtlar içinde alternatif ortak-ödül mekanizmaları

| Mekanizma | Değerlendirme | Karar |
|---|---|---|
| **İadeli gerginlik potansiyeli** (D34 biçimi) | Optimal politikayı değiştirmez, sömürülemez. Kopmada iade ettiği için "germek pahalı"yı öğretemez; yön ipucudur. λ = 1 ile etkisiz (en çok 0,1) | Kalabilir. Kol harcanacaksa kalan adım tabanlı ve λ = 5 (4.1 E) |
| **İadesiz germe cezası** (D62) | Politikayı değiştirir; tekrar ödeme, D54 vergisi, eşik 50'de bilgi yok | "Yeni rekor" + depozito biçimine çevrilsin |
| **Kopma cezasını "işin ne kadarı bitti"ye bağlamak** | Gereksiz. Kopan ekip kalan ziyaretleri (5 × kalan / V) ve başarıyı (+3) zaten kaybediyor. Erken kopmayla başarı arasındaki fark bugün 16–18 puan | Dokunma |
| **Uzak hedefe daha çok ziyaret ödülü** | Bugün tersi var: en yakın hedef +%50 alıyor (`v3_near`). Ama veri "uzağa gitmeye isteksizlik" göstermiyor: zor hücrelerde hata kopma (%87–97), süre aşımı değil. Uzak hedefi değerlendirmek denemeyi artırır, beceri artmadan kopmayı artırır | Şimdi yapma. Kopma düşüp süre aşımı öne çıkarsa yeniden bak |
| **Başarı ödülünü büyütmek** | Aynı gerekçe: riskli denemeyi artırır. Deneme eşiği bugün %50–69, yeterli | Dokunma |
| **Kapsayıcı yaklaşma potansiyeli** | Φ = −(kalan hedeflerin her biri için en yakın drone uzaklığının ortalaması) / 1224. Uzak hedefe giden ikinci liderin ilerlemesi de sinyal üretir. İadeli, ortak, kural değil | Düşük öncelikli ablasyon adayı |
| **Durma cezasını küçültmek** (6 → 3) | Kopma aralığı −2…−9,5'ten −2…−6,5'e daralır, sıralama korunur. Durmanın geri gelme riski var | Önce bileşen kaybı kaydedilsin; kopma başlığı baskın çıkarsa denensin |
| **Hızlı geri dönüşe ek değişim maliyeti** | Son değişimden 10 adım geçmeden yeniden değişim 3 kat maliyet. "Son değişimden beri geçen adım" gözlemde zaten var. Ölçülen %22'lik "10 adımda geri dönme" payını hedefler | Ö5 içinde ayrı kol |
| **Toparlama ödülü** (D50) | Germe cezasıyla birlikte "ger, öde; gevşe, kazan" döngüsü kurar | Kapalı kalsın |
| **Fark ödülü, kişiye özel kredi** | Kısıt | Önerilmiyor |

---

## 6. Öncelik sıralı, tek tek sınanabilir değişiklik listesi

Koşu süresi tahmini: `gerg` günlüğüne göre 3 işçiyle saatte yaklaşık 5.100 bölüm. 30.000 bölümlük bir kol yaklaşık 6 saat, sıfırdan 50.000 bölüm yaklaşık 10 saat. Bellek yüzünden aynı anda en çok iki kol.

| # | Değişiklik | Neden | Beklenen etki | Risk | Maliyet |
|---|---|---|---|---|---|
| **Ö1** | **Ödül defteri ve bileşen kaybı kaydı.** Bölüm sonu kaydına v3 ödülünün her kalemi ayrı ayrı (ziyaret tabanı, yakınlık eki, adım, durma, süre aşımı, yaklaşma, gerginlik potansiyeli, kopma terminali, germe, değişim), 0,9 ve 0,97 üstü adım sayısı, gerilme sayısı. Eğitim günlüğüne bileşen başına kayıp. Test tablosundaki "ortalama ödül" v3 olsun (bugün eski v2) | D62'nin toplamı, potansiyel sızıntısı ve ölçek sorusu bugün ölçülemiyor. Ödül payı tablosu ve ablasyon bunsuz yazılamaz | Davranış değişmez; diğer bütün maddelerin ölçümü | Yok | ~60 satır; eğitim gerekmez. Koşan eğitimler bitince |
| **Ö2** | **Karar marjı ölçümü** (eğitim yok). Mevcut bir modelde değişim kararlarında seçilen adayın Q'su ile "aynı kal"ın Q'su arasındaki farkın dağılımı; koşul ve drone sayısına göre | Değişim maliyetinin Q hatasının altında kalıp kalmadığını söyler; Ö5'in büyüklüğünü belirler | Bilgi | Yok | Kayıt altyapısı hazır (`recorder`); ~150 bölüm, yarım saat |
| **Ö3** | **Çoklu ziyaret düzeltmeleri.** (a) Durma cezası yalnız "ziyaret edilebilir hedef varken" kesilsin. (b) Yaklaşma potansiyelinin adım başındaki farkı açık geçişlere yazılsın, ya da Φ bekleme durumundan bağımsız kurulsun | Zorunlu bekleme cezalanıyor ve sahte hareket kârlı; potansiyel tam değil. 26 koşulun 13'ü çoklu ziyaret | Çoklu koşullarda değişim ve durma azalır; büyüklüğü bilinmiyor | Düşük | ~15 satır + 2 test; bir sonraki sıfırdan koşuya girer, ayrı kol istenirse 6 saat |
| **Ö4** | **D62'yi "yeni rekor" biçimine çevir, sonra depozito ekle.** Parametreler ayrılsın: germe eşiği, potansiyel eşiği ve "geren drone'a sor" olayı ayrı alanlar. Gözleme 2 genel sütun: tepe ve bekleyen emanet | 3(d)'deki tekrar ödeme, D54 vergisi; kullanıcının (ii) fikrinin güvenli hâli | Kopma bileşenindeki gürültü azalır; uzak hedefe uzanma vergisi kalkar. Eşik 50 kopmalarını tek başına düzeltmesi beklenmez | Düşük | ~40 satır + 3 test. Dört kol: kapalı / bugünkü / rekor / rekor + depozito; her biri 6–10 saat, en az 2 tohum |
| **Ö5** | **Değişim maliyeti.** İki ayrı kol: (a) ortak yazım (her değişim bütün açık geçişlere); (b) hızlı geri dönüşe 3 kat maliyet | (a) ilkeye uyum ve zincirleme etkinin fiyatlanması; (b) %22'lik geri dönme | (a) 5 drone'da değişim baskısı fiilen 5 katına çıkar; değişim azalır. (b) kısa döngüler azalır | (a) orta: kilitlenme ve süre aşımı artabilir; değişim başlığının hedefi 5 kat oynaklaşır. (b) düşük | Her biri ~10 satır; kol başına 6–10 saat. (a) kullanıcı onayından sonra |
| **Ö6** | **Vazgeçme ölçümü, sonra belki (ii-3b).** Önce 4.2'deki ölçüm | Kullanıcının fikrinin üçüncü şartı | Belirsiz | 3a yüksek, 3b orta | Ölçüm yarım saat; eğitim kolu yalnız ölçüm desteklerse |
| **Ö7** | **Kalan adım tabanlı iadeli potansiyel** (4.1 E), D34'ün yerine | Kullanıcının (i) fikrinin güvenli hâli | Küçük; yön ipucu | Düşük | ~10 satır; düşük öncelikli kol |
| **Ö8** | **Durma cezası 6 → 3** | Kopma aralığını daraltmak | Belirsiz | Orta: durma geri gelebilir | Tek parametre; yalnız Ö1 kopma başlığının baskın olduğunu gösterirse |

**Sıra gerekçesi:** Ö1 ve Ö2 eğitim istemez ve diğerlerinin kanıtını üretir. Ö3 hata düzeltmesi. Ö4 kullanıcının iki fikrini güvenli biçimde karşılar. Ö5 en büyük kalemi hedefler ama kullanıcı kararı ve Ö2'nin sonucu gerekir.

**Beklenti konusunda dürüst not:** Bu değişikliklerin hiçbiri tek başına zor dört hücreyi %80'e taşıyacak diye öngörülmüyor. Ödülün sıralaması zaten doğru ve kopma cezası zaten en büyük kalem. Ödül tarafının katkısı teşvik hatalarını temizlemek ve ablasyonu ölçülebilir kılmak. Ana kaldıraçlar ödül dışında: hafıza dağılımı ve tam menzil deneyimi (`yapi_kontrolu` §1, §3), kopma değerinin öğrenilmesi (3g) ve eşik 50'de karar gecikmesi.

---

## 7. Dokunma listesi

| Kalem | Neden dokunulmamalı |
|---|---|
| D41 kopma formülü (kalan süreyle ölçek) | Sıralamayı her durumda koruyor. Değiştirmek "erken kopmaya kaçış"ı geri getirir (`pilot_v6`) |
| Ziyaret toplamı 5 ve V'ye bölme | Koşullar arası ölçek eşitliği buna dayanıyor |
| Başarı +3, süre aşımı −1 | Deneme eşiği makul (%50–69) |
| γ = 0,9995, n-adım 5, parça indirimi | Doğru uygulanmış |
| Terminal tanımı (süre aşımı terminal, Φ' = 0) | Ng koşulu için gerekli |
| Yaklaşma potansiyeli (tek ziyarette) | Tam potansiyel; yalnız çoklu ziyaret sızıntısı düzeltilsin (Ö3) |
| D34 gerginlik potansiyeli | Etkisiz ama zararsız; kapatmak için kol harcamaya değmez |
| Kopma cezasına "kalan iş" eklemek | Kaybedilen gelecek zaten kayıp |
| Uzak hedefe ek ödül, başarıyı büyütmek | Kopmayı artırır |
| Düz değişim maliyetini körlemesine büyütmek | Geçmişte kilitlenme ve oyalanma üretti (P1, D37). Önce Ö2 |
| Kalan adıma göre **iadesiz** ceza bölgesi (4.1 B) | Eşik 50'de normal dizilimi cezalandırır |
| 0,97 üstünde her bırakmaya ceza (ii-3a) | Freni cezalandırır |
| D50 toparlama ödülü | Germe cezasıyla döngü kurar |
| D55 / D56 ve her kişiye özel ceza, fark ödülü | Kullanıcı kısıtı |

---

## 8. Açık sorular

1. **Değişim maliyeti ortak mı yazılsın, yoksa "eylem maliyeti" olarak tek istisna mı kalsın?** Bugün kişiye özel. Ortak yazım 5 drone'lu ekipte baskıyı fiilen 5 katına çıkarır.
2. **D62 bölüm başına gerçekte ne kadar kesiyor?** Kayıt yok. Ö1 olmadan ne "işe yaradı" ne "zarar verdi" denebilir.
3. **Değişim kararlarında Q farkı ne kadar?** Ö2.
4. **Çoklu ziyarette "bütün hedefler beklemede" adımları ne sıklıkta?** Ö3(a)'nın büyüklüğünü belirler.
5. **0,97 üstünde bırakılan hedeflerden sonra kopma oranı nedir?** (ii-3)'ün kaderini belirler.
6. **Bileşen başına kayıp ne gösteriyor?** Kopma başlığı baskınsa Ö8 gündeme gelir.
7. **Değer ayrıştırma** (ortak ödülle eğitilen, drone Q'larının toplamı) kullanıcının "kişiye özel kredi yok" kısıtına girer mi? Ödül ortak kalır ama kredi örtük olarak öğrenilir. Bu raporda önerilmedi; sınır sorusu olarak hakeme ve kullanıcıya bırakıldı.
8. **`s_tam_gerg` iki değişikliği birlikte açıyor** (germe cezası + "geren drone'a sor" olayı). Makalede hangisi raporlanacak? Ayrılmaları gerekir.

---

## Ek. Betikler ve kaynak dosyalar

Yalnız okuma yapan betikler (proje kökünden `.venv/bin/python` ile, her biri birkaç saniye):

- `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/odul_defter.py` — koşul başına ödül defteri (2.3). Çıktı: `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/odul_defter.json`
- `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/odul_karar.py` — karar ve değişim oranları
- `/private/tmp/claude-501/s/922264864103/scratchpad/ekip/odul_d62_ab.py` — üç kolun doğrulama eğrisi, `sifir_s_tam` ile `gerg` kıyası

Kullanılan önceki ölçümler:

- `/private/tmp/claude-501/s/922264864103/scratchpad/uyari.json` — kopmadan önce 0,9 üstünde geçen adım (`gerg` 48.014, 56 bölüm)
- `/private/tmp/claude-501/s/922264864103/scratchpad/gergin2.txt` — kopmadan önceki son karar (25 kopma)
- `/Users/alperen/simulation/Simulation/sonuclar/yapi_kontrolu_24aralik.md` — hafıza, ayırma başarısı, olay payları

Kod yerleri:

- Ödül: `/Users/alperen/simulation/Simulation/algorithms/model.py` satır 603–685
- Yazım ve indirim: aynı dosya satır 687–774, birleştirme 536–576
- Sabitler: `/Users/alperen/simulation/Simulation/algorithms/reinforcementagent.py` satır 82–239
- Kayıp: aynı dosya satır 1506–1532
- Hedef durumlarının adım başında güncellenmesi: `/Users/alperen/simulation/Simulation/simulation_core/engine.py` satır 346–358
