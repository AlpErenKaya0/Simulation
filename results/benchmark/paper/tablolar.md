# Makale tabloları

Kaynak: `results/benchmark/episodes.csv.gz` — 1000 ortak dünya, drone [2, 3, 5, 10], hedef [1, 10, 100], 4 ortam, 4 algoritma.

## Tablo 1. %100 tamamlama oranı (tüm hedefler, ağ kopmadan ziyaret edildi)

| Ortam | Algoritma | 1 hedef: Başarı % | 10 hedef: Başarı % | 100 hedef: Başarı % | Kopma % | Zaman aşımı % |
|---|---|---|---|---|---|---|
| Serbest | DQN (ortama özel) | 99.9 ± 0.1 | 85.4 ± 1.2 | 0.1 ± 0.1 | 36.6 ± 0.3 | 1.6 ± 0.3 |
|  | Greedy | 28.6 ± 2.3 | 0.4 ± 0.2 | 0.0 | 90.3 ± 0.8 | 0.0 |
|  | Bağlantı-korumalı† | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 |
| Duvarlı | DQN (ortama özel) | 89.5 ± 1.6 | 57.7 ± 2.0 | 0.1 ± 0.1 | 34.5 ± 0.8 | 16.4 ± 0.8 |
|  | DQN (temel model) | 91.2 ± 1.6 | 53.9 ± 2.2 | 0.0 ± 0.0 | 41.5 ± 0.6 | 10.1 ± 0.8 |
|  | Greedy | 27.4 ± 2.3 | 0.2 ± 0.2 | 0.0 | 89.5 ± 0.8 | 1.3 ± 0.3 |
|  | Bağlantı-korumalı† | 92.0 ± 1.5 | 57.4 ± 2.4 | 17.1 ± 1.6 | 3.2 ± 0.3 | 41.3 ± 1.3 |
| Rüzgârlı | DQN (ortama özel) | 95.0 ± 0.9 | 56.7 ± 1.7 | 24.2 ± 1.3 | 30.1 ± 0.8 | 11.3 ± 0.4 |
|  | DQN (temel model) | 94.5 ± 1.1 | 66.8 ± 1.8 | 0.0 | 44.5 ± 0.7 | 1.7 ± 0.3 |
|  | Greedy | 28.6 ± 2.3 | 0.4 ± 0.2 | 0.0 | 90.3 ± 0.8 | 0.0 |
|  | Bağlantı-korumalı† | 100.0 | 100.0 | 100.0 | 0.0 | 0.0 |
| Duvar+Rüzgâr | DQN (ortama özel) | 90.8 ± 1.5 | 54.0 ± 2.1 | 0.1 ± 0.1 | 21.3 ± 0.8 | 30.4 ± 0.8 |
|  | DQN (temel model) | 86.4 ± 1.8 | 43.1 ± 2.1 | 0.0 | 47.4 ± 0.8 | 9.4 ± 0.8 |
|  | Greedy | 27.4 ± 2.3 | 0.2 ± 0.1 | 0.0 | 89.5 ± 0.8 | 1.3 ± 0.3 |
|  | Bağlantı-korumalı† | 92.0 ± 1.5 | 58.1 ± 2.4 | 16.4 ± 1.5 | 3.1 ± 0.3 | 41.4 ± 1.2 |

*Değerler, 1000 ortak dünya üzerinden ortalama ± %95 güven aralığı yarı genişliğidir. Her dünyada önce 4 drone konfigürasyonunun (2, 3, 5, 10) ortalaması alınmış, istatistik birimi olarak dünya kullanılmıştır. † Bağlantı-korumalı taban algoritma her adımda merkezi bir bağlantı kontrolüyle ağı koparacak hareketleri engeller (güvenlik kalkanı); DQN ajanlarında böyle bir kalkan yoktur. Kopma ve zaman aşımı tüm hedef sayılarının ortalamasıdır.*

## Tablo 2. 10 hedefli görevde sonuç dağılımı ve başarısızlık nedenleri

| Ortam | Algoritma | Başarı % | Kopma % | Zaman aşımı % | Kapsama % | Riskli adım % |
|---|---|---|---|---|---|---|
| Serbest | DQN (ortama özel) | 85.4 ± 1.2 | 9.8 ± 0.9 | 4.9 ± 0.8 | 93.3 ± 0.6 | 1.1 ± 0.1 |
|  | Greedy | 0.4 ± 0.2 | 99.6 ± 0.2 | 0.0 | 14.0 ± 0.7 | 7.6 ± 0.3 |
|  | Bağlantı-korumalı† | 100.0 | 0.0 | 0.0 | 100.0 | 15.6 ± 0.2 |
| Duvarlı | DQN (ortama özel) | 57.7 ± 2.0 | 30.6 ± 1.6 | 11.8 ± 1.4 | 83.8 ± 0.9 | 1.2 ± 0.1 |
|  | DQN (temel model) | 53.9 ± 2.2 | 22.9 ± 1.5 | 23.3 ± 1.9 | 82.6 ± 1.0 | 1.5 ± 0.1 |
|  | Greedy | 0.2 ± 0.2 | 99.4 ± 0.3 | 0.4 ± 0.2 | 13.6 ± 0.7 | 7.6 ± 0.3 |
|  | Bağlantı-korumalı† | 57.4 ± 2.4 | 3.4 ± 0.6 | 39.2 ± 2.3 | 86.7 ± 1.0 | 14.9 ± 0.3 |
| Rüzgârlı | DQN (ortama özel) | 56.7 ± 1.7 | 32.0 ± 1.5 | 11.3 ± 0.8 | 82.3 ± 0.9 | 0.9 ± 0.1 |
|  | DQN (temel model) | 66.8 ± 1.8 | 28.0 ± 1.6 | 5.2 ± 0.8 | 86.0 ± 0.9 | 1.5 ± 0.1 |
|  | Greedy | 0.4 ± 0.2 | 99.6 ± 0.2 | 0.0 | 13.7 ± 0.8 | 7.6 ± 0.3 |
|  | Bağlantı-korumalı† | 100.0 | 0.0 | 0.0 | 100.0 | 15.8 ± 0.2 |
| Duvar+Rüzgâr | DQN (ortama özel) | 54.0 ± 2.1 | 28.6 ± 1.6 | 17.4 ± 1.5 | 82.0 ± 1.0 | 1.3 ± 0.1 |
|  | DQN (temel model) | 43.1 ± 2.1 | 35.4 ± 1.7 | 21.4 ± 1.7 | 77.2 ± 1.1 | 1.8 ± 0.1 |
|  | Greedy | 0.2 ± 0.1 | 99.5 ± 0.2 | 0.4 ± 0.2 | 13.3 ± 0.7 | 7.6 ± 0.3 |
|  | Bağlantı-korumalı† | 58.1 ± 2.4 | 2.9 ± 0.6 | 39.0 ± 2.3 | 86.8 ± 1.0 | 15.2 ± 0.3 |

*Değerler, 1000 ortak dünya üzerinden ortalama ± %95 güven aralığı yarı genişliğidir. Her dünyada önce 4 drone konfigürasyonunun (2, 3, 5, 10) ortalaması alınmış, istatistik birimi olarak dünya kullanılmıştır. † Bağlantı-korumalı taban algoritma her adımda merkezi bir bağlantı kontrolüyle ağı koparacak hareketleri engeller (güvenlik kalkanı); DQN ajanlarında böyle bir kalkan yoktur. Başarı + Kopma + Zaman aşımı = %100. Riskli adım: ağın kritik (köprü) bağlantısının eşiğe yakın olduğu drone-adımı oranı.*

## Tablo 3. Eşleştirilmiş verimlilik: DQN (ortama özel) ve Bağlantı-korumalı'nın ikisinin de tamamladığı dünyalar

| Ortam | Hedef | Ortak dünya | Süre DQN (adım) | Süre B-K† (adım) | ΔSüre % | p | Yol/hedef DQN (px) | Yol/hedef B-K† (px) | ΔYol % | p |
|---|---|---|---|---|---|---|---|---|---|---|
| Serbest | 1 | 1000 | 68 | 55 | +22.3 | <0.001 | 1119 | 502 | +122.9 | <0.001 |
|  | 10 | 996 | 511 | 277 | +84.5 | <0.001 | 778 | 426 | +82.5 | <0.001 |
|  | 100 | 6 | – | – | – | – | – | – | – | – |
| Duvarlı | 1 | 938 | 90 | 57 | +57.4 | <0.001 | 1121 | 488 | +129.8 | <0.001 |
|  | 10 | 668 | 492 | 284 | +73.1 | <0.001 | 865 | 430 | +101.1 | <0.001 |
|  | 100 | 1 | – | – | – | – | – | – | – | – |
| Rüzgârlı | 1 | 998 | 108 | 66 | +63.9 | <0.001 | 1099 | 499 | +120.2 | <0.001 |
|  | 10 | 934 | 675 | 314 | +114.9 | <0.001 | 943 | 439 | +115.0 | <0.001 |
|  | 100 | 677 | 2163 | 773 | +179.8 | <0.001 | 361 | 151 | +138.7 | <0.001 |
| Duvar+Rüzgâr | 1 | 938 | 110 | 68 | +60.9 | <0.001 | 1242 | 489 | +154.2 | <0.001 |
|  | 10 | 645 | 712 | 319 | +123.1 | <0.001 | 960 | 440 | +118.2 | <0.001 |
|  | 100 | 0 | – | – | – | – | – | – | – | – |

*Yalnızca iki algoritmanın da aynı dünyada ve aynı drone sayısında %100 tamamladığı bölümler karşılaştırılmıştır; böylece süre ve yol farkı, başarı oranı farkından etkilenmez. Süre: tamamlama adımı. Yol/hedef: tüm drone'ların toplam yolu / hedef sayısı. Δ negatif → DQN daha verimli. p: dünya düzeyinde Wilcoxon işaretli sıra testi, Holm–Bonferroni düzeltmeli. –: ortak başarılı dünya sayısı 10'dan az.*

## Tablo 4. Ödül fonksiyonuna göre ceza ve ödül ayrışımı

| Ortam | Algoritma | Ceza/adım ×10³ (1H) | Ceza/adım ×10³ (10H) | Ceza/adım ×10³ (100H) | Adım cezası/bölüm (10H) | Kopma cezası/bölüm (10H) | Toplam ödül/bölüm (10H) |
|---|---|---|---|---|---|---|---|
| Serbest | DQN (ortama özel) | -2.12 | -3.83 | -508.77 | -1.28 ± 0.06 | -1.17 ± 0.12 | 11.14 ± 0.24 |
|  | Greedy | -142.62 | -497.04 | -3051.63 | -0.06 ± 0.00 | -15.57 ± 0.08 | -14.21 ± 0.16 |
|  | Bağlantı-korumalı† | -2.00 | -2.00 | -2.00 | -0.55 ± 0.01 | 0.00 | 14.45 ± 0.01 |
| Duvarlı | DQN (ortama özel) | -3.06 | -6.07 | -30.19 | -1.74 ± 0.10 | -3.55 ± 0.19 | 5.96 ± 0.38 |
|  | DQN (temel model) | -2.52 | -4.01 | -452.80 | -2.63 ± 0.13 | -2.64 ± 0.19 | 5.69 ± 0.41 |
|  | Greedy | -32.95 | -324.81 | -2697.90 | -0.10 ± 0.02 | -15.57 ± 0.08 | -14.30 ± 0.15 |
|  | Bağlantı-korumalı† | -2.03 | -2.21 | -2.68 | -3.48 ± 0.17 | -0.36 ± 0.06 | 7.70 ± 0.38 |
| Rüzgârlı | DQN (ortama özel) | -5.18 | -5.56 | -18.50 | -1.90 ± 0.06 | -3.38 ± 0.17 | 5.79 ± 0.33 |
|  | DQN (temel model) | -7.68 | -6.66 | -526.76 | -1.35 ± 0.06 | -3.16 ± 0.19 | 7.43 ± 0.36 |
|  | Greedy | -124.74 | -458.26 | -2836.32 | -0.07 ± 0.00 | -15.60 ± 0.08 | -14.28 ± 0.16 |
|  | Bağlantı-korumalı† | -2.00 | -2.00 | -2.00 | -0.63 ± 0.01 | 0.00 | 14.37 ± 0.01 |
| Duvar+Rüzgâr | DQN (ortama özel) | -2.64 | -4.84 | -10.32 | -2.42 ± 0.10 | -3.44 ± 0.20 | 5.04 ± 0.41 |
|  | DQN (temel model) | -3.72 | -5.24 | -461.26 | -2.52 ± 0.12 | -4.09 ± 0.21 | 3.26 ± 0.41 |
|  | Greedy | -31.95 | -326.74 | -2590.01 | -0.10 ± 0.02 | -15.62 ± 0.08 | -14.38 ± 0.15 |
|  | Bağlantı-korumalı† | -2.03 | -2.18 | -2.72 | -3.51 ± 0.17 | -0.31 ± 0.06 | 7.77 ± 0.38 |

*Tüm algoritmalar ajanın ödül fonksiyonuyla aynı biçimde puanlanmıştır: adım başına −0.002, hedef başına +1, başarı +5, kopma −(2 + kalan hedef + 5). Ceza/adım = (tüm bölümlerin toplam cezası) / (toplam adım); yalnız adım maliyeti varsa −2.00 olur, daha negatif değerler kopma cezasından gelir. Sağdaki üç sütun bölüm başına ortalama ± %95 GA.*

## Tablo 5. Drone sayısına göre %100 tamamlama oranı (10 hedef)

| Ortam | Algoritma | 2 drone | 3 drone | 5 drone | 10 drone |
|---|---|---|---|---|---|
| Serbest | DQN (ortama özel) | 89.5 [87.4, 91.3] | 83.2 [80.8, 85.4] | 86.1 [83.8, 88.1] | 82.8 [80.3, 85.0] |
|  | Bağlantı-korumalı† | 100.0 [99.6, 100.0] | 100.0 [99.6, 100.0] | 100.0 [99.6, 100.0] | 100.0 [99.6, 100.0] |
| Duvarlı | DQN (ortama özel) | 50.0 [46.9, 53.1] | 58.4 [55.3, 61.4] | 62.1 [59.1, 65.1] | 60.2 [57.1, 63.2] |
|  | Bağlantı-korumalı† | 57.2 [54.1, 60.2] | 55.0 [51.9, 58.1] | 58.7 [55.6, 61.7] | 58.6 [55.5, 61.6] |
| Rüzgârlı | DQN (ortama özel) | 46.6 [43.5, 49.7] | 65.5 [62.5, 68.4] | 64.9 [61.9, 67.8] | 49.9 [46.8, 53.0] |
|  | Bağlantı-korumalı† | 100.0 [99.6, 100.0] | 100.0 [99.6, 100.0] | 100.0 [99.6, 100.0] | 100.0 [99.6, 100.0] |
| Duvar+Rüzgâr | DQN (ortama özel) | 45.2 [42.1, 48.3] | 56.8 [53.7, 59.8] | 55.6 [52.5, 58.7] | 58.6 [55.5, 61.6] |
|  | Bağlantı-korumalı† | 56.7 [53.6, 59.7] | 54.7 [51.6, 57.8] | 60.0 [56.9, 63.0] | 61.0 [57.9, 64.0] |

*Her hücre N=1000 bağımsız dünya; köşeli parantez %95 Wilson güven aralığı. Drone kümeleri iç içedir (3 drone = 5 drone'un ilk 3'ü), bu yüzden sütunlar aynı dünyaları paylaşır. Eğitimde en fazla 6 drone görüldüğünden 10 drone sütunu genelleme testidir.*

## Tablo 6. Ablasyon: ortama özel ince ayarın etkisi (DQN ortama özel − DQN temel model)

| Ortam | Hedef | Ortama özel % | Temel model % | ΔBaşarı (pp) | p (Holm) | ΔKopma (pp) | ΔZaman aşımı (pp) |
|---|---|---|---|---|---|---|---|
| Duvarlı | 1 | 89.5 | 91.2 | -1.8 ± 0.8 | <0.001 | +2.2 | -0.4 |
|  | 10 | 57.7 | 53.9 | +3.8 ± 2.0 | 0.001 | +7.7 | -11.5 |
|  | 100 | 0.1 | 0.0 | +0.0 ± 0.1 | 0.564 | -30.9 | +30.9 |
| Rüzgârlı | 1 | 95.0 | 94.5 | +0.5 ± 0.8 | 0.440 | -0.9 | +0.3 |
|  | 10 | 56.7 | 66.8 | -10.1 ± 2.1 | <0.001 | +4.0 | +6.1 |
|  | 100 | 24.2 | 0.0 | +24.2 ± 1.3 | <0.001 | -46.4 | +22.2 |
| Duvar+Rüzgâr | 1 | 90.8 | 86.4 | +4.3 ± 1.2 | <0.001 | -4.3 | -0.1 |
|  | 10 | 54.0 | 43.1 | +10.9 ± 2.1 | <0.001 | -6.9 | -4.0 |
|  | 100 | 0.1 | 0.0 | +0.1 ± 0.1 | 0.136 | -67.0 | +66.9 |

*Değerler, 1000 ortak dünya üzerinden ortalama ± %95 güven aralığı yarı genişliğidir. Her dünyada önce 4 drone konfigürasyonunun (2, 3, 5, 10) ortalaması alınmış, istatistik birimi olarak dünya kullanılmıştır. p: dünya düzeyinde eşleştirilmiş t-testi, Holm–Bonferroni düzeltmeli. Pozitif ΔBaşarı → ince ayar faydalı; negatif ΔKopma → ince ayar kopmayı azaltmış.*
