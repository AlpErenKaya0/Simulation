# Yayın Yol Haritası — Çok-İHA Bağlantı-Korumalı DQN Çalışması

> **Bu belgenin amacı:** Çalışmanın yayın sürecini adım adım tanımlar. Elicit'e (ve sonraki araçlara) verilecek bağlam ve talimatları içerir.
>
> **Okuyucu:** Çalışmanın yazarı ve yazarın kullandığı yapay zekâ araçları (Elicit, Paper Orchestra, Deep Review).
>
> **Hazırlanma tarihi:** 8 Aralık 2026.
>
> **Teknik ayrıntılar:** [1_PROJE_VE_GECMIS.md](1_PROJE_VE_GECMIS.md) (kod ve tasarım kararları D1–D35) ve [2_DUZELTMELER_VE_YAPILACAKLAR.md](2_DUZELTMELER_VE_YAPILACAKLAR.md) (düzeltmeler ve plan). Bu belgedeki "MIMARI_V2" atıfları belge 1 Bölüm B'yi gösterir.
>
> **21 Aralık 2026 notu:** Aşağıdaki sayılar 8 Aralık planına aittir (2880 koşul, 100 iterasyon). Güncel durum: belge 1 §0; güncel plan: belge 2 §3–4.

---

## 1. Başlık önerileri

### 1.1 Bu çalışma (ICHORA 2027 için ana makale)

Mevcut kod tabanının (mimari v2.1) doğrudan anlattığı çalışma:

1. **Learning Role Selection for Connectivity-Preserving Multi-UAV Goal Visiting with a Single Global Deep Q-Network**
   *(Bağlantıyı koruyarak çok-İHA hedef ziyareti için tek bir global derin Q-ağı ile rol seçiminin öğrenilmesi)*
2. **One Network for 2880 Scenarios: Decomposed-Reward Deep Q-Learning for Communication-Constrained Multi-UAV Missions**
3. **Connectivity-Aware Multi-UAV Coordination via Decomposed Deep Q-Learning under Walls, Wind, Revisits and Ground-Station Constraints**
4. **A Fair and Reproducible Benchmark for Reinforcement-Learning-Based Multi-UAV Coordination under Communication Constraints**
   (Ağırlık benchmark ve tekrarlanabilirlik katkısında olursa.)

**Öneri:** 1 numara. Katkıyı (rol seçimi + bağlantı koruma + tek global model) en net anlatan başlık bu. Benchmark/adalet katkısı makalenin ikinci katkısı olarak verilebilir.

### 1.2 Sonraki konferanslar (sohbette belirlenen 5 araştırma başlığı)

| # | Konu (sohbetten) | Önerilen başlık |
|---|---|---|
| 1 | Stokastik inanç durumu / POMDP: drone'lar ortamı tam görmez, olasılıksal tahmin yapar | **Belief-State Deep Q-Learning for Multi-UAV Coordination under Partial Observability and Communication Constraints** |
| 2 | Ağın derinliği/genişliği ve RL hiperparametre ayarı (örn. 20 vs 196 gizli nöron; Q-tablosu ile karşılaştırma) | **How Deep Should a Multi-UAV Policy Be? A Systematic Study of Network Depth, Width and Hyperparameters in Deep Q-Learning versus Tabular Q-Learning** |
| 3 | Duruma bağlı, dinamik ödül: "Var mısın Yok musun" bankacısı benzetmesi (Hamdi Bey). Ödül katsayıları GA ve PSO ile optimize edilir | **State-Dependent Reward Shaping for Multi-UAV Reinforcement Learning Optimized by Genetic Algorithms and Particle Swarm Optimization** |
| 4 | Kâhin (ortamı tam bilen) ajan ile kör ajan karşılaştırması | **Oracle versus Blind Agents: Quantifying the Value of Environment Knowledge in Multi-UAV Deep Reinforcement Learning** |
| 5 | Drone başına kredi ataması ("çorbada kimin tuzu var") | **Per-Drone Credit Assignment in Cooperative Multi-UAV Deep Q-Learning: Who Contributed to Mission Success?** |

> Başlıklar taslaktır. Elicit literatür taramasından sonra, benzer başlıklı yayınlarla çakışmayı önleyecek şekilde güncellenebilir.

---

## 2. İş akışı (adım adım)

```
[0] Eğitim (ana_s0, ilk iterasyonlar)  ──►  tablolar (tablolar.py)
[1] Claude Code  ──►  ÇALIŞMA MARKDOWN'I (kodda yazılan her şey + seçilen başlık + tablolar)
[2] Elicit       ──►  güncellenmiş markdown + kabataslak konferans metni + DOI'li tüm kaynaklar
                       (Elicit'in kendi kütüphanesi de taranır)
[3] Paper Orchestra ──► (tablolar + çalışma markdown'ı + Elicit çıktıları + kaynakça
                          + ICHORA yazım kuralları) ──► makale taslağı
[4] Turnitin     ──►  benzerlik raporu (ICHORA sınırı: toplam ≤ %30, kaynaklar hariç ≤ %20)
[5] Deep Review  ──►  hakem gözüyle eleştiri ──► düzeltmeler ──► gönderim
```

### Adım 0 — Veri

- Eğitim komutu: `python train.py --name ana_s0 --seed 0`.
- Her iterasyonun özeti: `runs/ana_s0/iter_XXXX/ozet.md`.
- Bilimsel karşılaştırma tabloları:
  - üretim: `python benchmark.py --run runs/ana_s0 --out results/bench_ana`,
  - yeniden derleme: `python tablolar.py results/bench_ana`.
- **Önemli:** İlk iterasyonun verisi yalnızca **altyapının çalıştığını** gösterir. İlk iterasyondaki model henüz öğrenmemiştir; keşif oranı ε = 1, yani davranışı neredeyse rastgeledir. Makalenin sonuç tablosu **eğitilmiş modelin benchmark'ından** gelmelidir. İlk iterasyon tabloları markdown'da "pilot/ön veri" olarak işaretlenecektir (bkz. §5).

### Adım 1 — Çalışma markdown'ı (Claude Code hazırlar)

İçeriği:
1. Problem tanımı.
2. Ortam: duvar, rüzgâr, tek/çoklu ziyaret, ground.
3. Roller ve kurallar.
4. Ajan: gözlem, Deep Sets, ayrıştırılmış Q, aday seçimi.
5. Ödül ve adil zaman sınırı.
6. İterasyonlu eğitim (yerel + global).
7. Benchmark protokolü ve istatistik.
8. Tekrarlanabilirlik.
9. Sınırlılıklar.
10. Tablolar.
11. Atıf yapılacak iki çalışmanın bu çalışmayla ilişkisi.

### Adım 2 — Elicit (bkz. §3'teki talimat metni)

### Adım 3 — Paper Orchestra

**Girdiler:**
- tablolar,
- çalışma markdown'ı,
- Elicit'in güncellediği markdown ve taslak metin,
- DOI'li kaynakça,
- §4'teki ICHORA kuralları.

**Çıktı:** IEEE şablonunda, 4–10 sayfalık (kaynaklar dahil) makale taslağı.

### Adım 4 — Turnitin

**Benzerlik sınırları (ICHORA):**
- toplam **%30**,
- kaynaklar hariç **%20**.

Sınır aşılırsa ilgili bölümler kendi cümlelerimizle yeniden yazılır.

### Adım 5 — Deep Review

Taslak hakem gözüyle eleştirilir. Örnek sorular:
- "Kaç tohum?"
- "Taban algoritmayı geçti mi?"
- "İstatistik doğru mu?"
- "Adalet nasıl sağlandı?"

Düzeltmelerden sonra çift-kör kurallarına göre anonimleştirilir ve gönderilir.

---

## 3. Elicit'e verilecek talimat (kopyala-yapıştır)

> Aşağıdaki metin Elicit'e, çalışma markdown'ı ile birlikte verilir.

```
Rolün: Bu çalışmanın literatür asistanı ve taslak yazarısın. Ekteki markdown, kodu
yazılmış ve çalışan bir simülasyon çalışmasının eksiksiz teknik tanımıdır. Kodda
OLMAYAN hiçbir yöntem, sonuç ya da sayı ekleme; markdown'daki sayıları değiştirme.

Görev 1 — Kaynaklar:
 a) Şu iki çalışmayı bul, tam künyesini ve DOI'sini ver; bu çalışmayla ilişkisini
    (benzerlik / fark) 3-4 cümleyle yaz:
    - Haoyu Wu, Chaofeng Li, Huiyu Guo, Yiran Wei, Zhenhua Pan,
      "Multi-UAVs Cooperative Path Planning Based on DQN under Communication Constraints".
    - Ercan Erkalkan'ın 3 drone ve pekiştirmeli öğrenme (RL) üzerine çalışması
      (başlığı ve künyesi senin tarafından bulunacak; birden fazla aday varsa hepsini listele).
 b) Şu konularda bu çalışmada kullanılabilecek TÜM ilgili makaleleri DOI'leriyle topla:
    çok-İHA koordinasyonu; haberleşme/bağlantı korumalı (connectivity-preserving) sürü
    kontrolü; relay/röle İHA yerleşimi; DQN, Double DQN, ayrıştırılmış ödül (reward
    decomposition / HRA); Deep Sets ve permütasyondan bağımsız ağlar; parametre paylaşımlı
    çok-ajanlı RL; SMDP / seçenek (options) tabanlı karar; zaman sınırı ve kesmenin RL'de
    ele alınışı (time limits in RL); RL'de tekrarlanabilirlik ve tohum sayısı; benchmark
    istatistiği (McNemar, Wilcoxon, Holm, Wilson güven aralığı); devriye / tekrar ziyaret
    (persistent surveillance, revisit); yer istasyonuna bağlı İHA ağları.
 c) Kendi kütüphanemdeki kaynakları da tara ve ilgili olanları ekle.
 d) Her kaynak için: künye, DOI, 1 cümle özet, bu çalışmanın hangi bölümünde kullanılacağı.
    DOI'si doğrulanamayan kaynağı "DOĞRULANMADI" diye işaretle; uydurma kaynak verme.

Görev 2 — Markdown'ı güncelle:
 - Literatürle bağlantı kuran kısa paragraflar ekle (kaynak numaralarıyla).
 - Teknik içeriği değiştirme; yalnızca bağlam ve kaynak ekle. Eklediğin her şeyi
   "[ELICIT]" etiketiyle işaretle.

Görev 3 — Kabataslak konferans metni (İngilizce):
 - Hedef: ICHORA 2027 (IEEE), IEEE çift sütun şablonu, kaynaklar dahil 4–10 sayfa,
   çift-kör hakemlik (yazar adı, kurum, kendine atıfta "bizim önceki çalışmamız" ifadesi YOK;
   kendi önceki çalışmalarımız üçüncü şahıs olarak atıflanır).
 - Bölümler: Abstract, Index Terms, Introduction (katkılar madde madde), Related Work,
   Problem Formulation, Method, Experimental Setup, Results, Discussion & Limitations,
   Conclusion, References (IEEE stili).
 - Sonuç sayıları SADECE ekteki tablolardan alınır. Tablo "pilot/ön veri" diye işaretliyse
   sonuç cümlelerini "ön bulgular" olarak yaz; genelleme yapma.

Bağlam — bu çalışma bir yol haritasının parçası:
 Senin çıktın Paper Orchestra'ya (makale yazımı), sonra Turnitin'e (benzerlik ≤ %30,
 kaynaklar hariç ≤ %20), sonra Deep Review'a (hakem eleştirisi) gidecek. Bu yüzden:
 kaynakları doğru ve DOI'li ver; metni kendi cümlelerinle yaz (alıntı yaparsan tırnak ve
 kaynak ver); iddiaları veriyle sınırlı tut.
```

---

## 4. Hedef konferans: ICHORA 2027 (8 Aralık 2026'da sitesinden okundu)

| Konu | Bilgi |
|---|---|
| Ad | International Congress on Human-Computer Interaction, Optimization and Robotic Applications (ICHORA 2027) |
| Tarih / yer | 20–22 Mayıs 2027, Ankara; yüz yüze ve çevrim içi. IEEE ve IEEE Türkiye Section ortak destekli |
| Uygun oturumlar | "Robotics and Autonomous Systems", "Artificial Intelligence and Machine Learning", "Optimization and Computational Intelligence" (başlık 3 için) |
| **Bildiri son tarihi** | **31 Ocak 2027**. Saat dilimi belirtilmemiş; bir gün önce gönderilmeli |
| Karar / son sürüm | 30 Mart 2027 / 15 Nisan 2027 |
| Uzunluk | **4–10 sayfa, kaynaklar ve şekiller dahil** |
| Şablon | IEEE konferans şablonu: https://www.ieee.org/conferences/publishing/templates.html |
| Dil | İngilizce ya da Türkçe. Türkçe bildiride İngilizce başlık ve özet zorunlu. Öneri: IEEE Xplore görünürlüğü için İngilizce |
| Hakemlik | **Çift-kör**. Değerlendirme ölçütleri: özgünlük, araştırma içeriği, doğruluk, ilgi ve okunabilirlik |
| Benzerlik | **≤ %30 toplam, ≤ %20 kaynaklar hariç** |
| Gönderim | Microsoft CMT (https://cmt3.research.microsoft.com/ICHORA2027) **ya da** SETCMS. İkisinden yalnızca biri kullanılır |
| Yayın | IEEE Xplore'a gönderilir (son karar IEEE'nin). Alternatif yol: IJMSIT dergisi |
| Sınırlar | Kişi başı en fazla 3 sunum; yazar başı en fazla 5 bildiri; yalnızca özet gönderimi kabul edilmez |
| Ücret (erken, 30 Nisan'a kadar) | IEEE üyesi €300, üye olmayan €400, IEEE öğrenci üyesi €250, öğrenci €350. Her bildiri ayrı kayıt ister |
| Yapay zekâ politikası | Konferans sitesinde yazılı değil. **IEEE'nin genel kuralı geçerli:** yapay zekâyla üretilen içerik makalenin teşekkür (Acknowledgment) bölümünde belirtilmelidir. Hangi bölümde hangi aracın kullanıldığı yazılır |

> Okunmayan sayfalar: ayrıntılı konu kapsamı (`?go=scope`), son sürüm talimatı (`?go=crs`), değerlendirme formu (`review_form.pdf`). Paper Orchestra adımından önce bunlar da indirilip eklenmelidir.

---

## 5. Sohbette belirlenen akademik ilkeler (tüm araçlar için bağlayıcı)

1. **Sistematik ilerleme.** Konular tek tek ve planlı ele alınır. Bir çalışma birden çok konferansa bölünür; her biri ayrı ve özgün bir katkı taşır.
2. **Dürüst sonuç.**
   - Önceki sürümde (v1) DQN, bağlantı-korumalı kural tabanlı algoritmayı istatistiksel olarak geçememişti: başarıda 0 kazanç, 31 kayıp.
   - Yeni sonuç da neyse o yazılır. "Biz böyle yaptık, bu sonucu aldık" yaklaşımıyla rapor edilir; sonuç süslenmez.
3. **Adalet.**
   - Bütün algoritmalar aynı dünyalarda değerlendirilir; bu, SHA-256 parmak izleriyle doğrulanır.
   - Aynı bölümde zaman sınırı herkes için aynıdır.
   - Sınır görev büyüklüğüyle orantılıdır.
   - Eğitim bütçesi her koşula kendi görev süresinin aynı katı kadar verilir (MIMARI_V2 §5).
4. **Kanıtlanabilirlik ve tekrarlanabilirlik.**
   - Eğitim ve test dünyaları ayrıdır.
   - Her bölüm kayıttan birebir yeniden oynatılabilir.
   - Eğitim aynı ortamda bitler düzeyinde tekrarlanır.
   - **En az 3 eğitim tohumu** kullanılır; sonuç "ortalama ± standart sapma" olarak verilir (MIMARI_V2 §4).
5. **Yeterli eğitim.** Yetersiz eğitilmiş modelle sonuç iddia edilmez. Hedef tohum başına 100 iterasyondur, her iterasyon yaklaşık 3 saat sürer.
6. **İstatistik.**
   - Oranlar için %95 Wilson güven aralığı verilir.
   - Eşleştirilmiş karşılaştırmalar aynı dünyalar üzerinde yapılır: başarı için McNemar, kapsama ve ödül için Wilcoxon.
   - Çoklu karşılaştırmada Holm düzeltmesi uygulanır.
7. **Kurallar sabit, RL yalnızca seçer.**
   - Hareket kuralları değişmez: relay orta noktası ve Slave'in 0,8 × eşik mesafeden takibi.
   - RL yalnızca kurallar arasından uygun olanı seçmeyi ve kararını değiştirmeyi öğrenir.
   - Karar değiştirmenin bir maliyeti vardır.
8. **Ödül açıklanabilir.**
   - Ödül beş bileşene ayrılır: ziyaret, başarı, kopma, adım, değişim.
   - Her kararın hangi bileşen yüzünden verildiği kayıtlıdır.
9. **Attention yok (şimdilik).**
   - Ağ MLP'dir.
   - Tüm hedefler Deep Sets ile görülür. Deep Sets attention değildir; ortak MLP ve havuzlamadan oluşur.
10. **Atıflar.**
    - Wu ve ark. (DQN ve haberleşme kısıtı altında çok-İHA yol planlama) ile Ercan Erkalkan'ın 3 drone ve RL çalışması atıflanır.
    - Her kaynak DOI'li ve doğrulanmış olmalıdır.
11. **Sınırlılıklar açıkça yazılır.**
    - 2B ortam; batarya ve iletişim gecikmesi yok.
    - Bağlantı yalnızca mesafeyle belirlenir.
    - Duvarlarda yol bulma yok.
    - Rüzgâr basit hız düşüşüyle modellenir.
    - Kalibrasyon donanıma bağlıdır.

---

## 6. Takvim

| Adım | Önerilen tarih |
|---|---|
| `ana_s0` eğitimi (100 iterasyon × ~3 sa) | ~12,5 gün |
| `ana_s1` ve `ana_s2` | Ardından; ayrı bilgisayar varsa paralel |
| Benchmark + tablolar | Tohumlar bittikten sonra, 1–2 gün |
| Elicit → Paper Orchestra → Turnitin → Deep Review | 2–3 hafta |
| **Son gönderim** | **en geç 30 Ocak 2027** |

> 3 tohumun tek makinede sırayla bitmesi ~37 gün sürer: 8 Aralık'tan başlanırsa ~15 Ocak'ta biter. Yazım için kalan süre ~2 haftadır. Bu süre dardır. Seçenekler:
> - tohumları paralel makinelerde koşmak,
> - tohum başına iterasyon sayısını azaltmak (`--iterations-total 50`),
> - yazımı tohumlar sürerken ilk tohumun ara sonuçlarıyla başlatmak.
