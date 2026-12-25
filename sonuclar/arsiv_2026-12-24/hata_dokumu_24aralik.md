# Hata dökümü: hangi durumda ne kadar hata var (24 Aralık 2026, 22:40)

Sütunlar: **Erken kopma** = kopan bölümlerden işin üçte biri bitmeden kopanların payı. **Geç kopma** = işin üçte ikisi bittikten sonra kopanların payı. **Kopma anı** = kopmanın, bölümün süre sınırının yüzde kaçında geldiği (ortanca). **Karar değişimi** = bölüm başına ortalama görev değişikliği.

**Okurken dikkat:** 24 ana koşulda drone sayısı ile ortam iç içe: 2 drone'lu koşulların hepsi duvarlı+rüzgârlı, 3 drone'luların hepsi duvarsız+rüzgârsız, 5 drone'lular diğer iki ortamda. Bu yüzden "Ortam" satırları ortamın değil drone sayısının etkisini gösterir; ikisi bu veriden ayrılamaz. Ground × eşik × drone tablosunda her hücre 1–2 koşuldur.

## A. Doğrulama (keşifsiz, tam mesafe, eğitimde görülmemiş 10 harita; son 3 ölçüm birleşik = koşul başına 30 bölüm)


### Kol `lr3` (ölçümler: [48000, 52000, 56000])

**Özet**

| Grup | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| Hepsi (kontrol dahil) | 780 | 73 | 24 | 3 | 35 | 56 | 17 | 23 | 61 | 63 |
| Ana ölçüt (eşik 50/100/200) | 720 | 71 | 26 | 3 | 35 | 56 | 17 | 23 | 61 | 61 |
| Kontrol (eşik 500) | 60 | 100 | 0 | 0 | – | – | – | – | – | 90 |
| Ground: yok | 360 | 87 | 12 | 1 | 25 | 71 | 10 | 21 | 63 | 48 |
| Ground: var | 360 | 54 | 40 | 6 | 38 | 52 | 19 | 24 | 61 | 74 |
| Eşik: 50 | 240 | 52 | 45 | 2 | 30 | 69 | 16 | 20 | 62 | 66 |
| Eşik: 100 | 240 | 70 | 24 | 6 | 42 | 40 | 18 | 29 | 56 | 64 |
| Eşik: 200 | 240 | 89 | 9 | 2 | 46 | 36 | 18 | 34 | 76 | 53 |
| Drone: 2 | 180 | 94 | 3 | 3 | 54 | 20 | 40 | 39 | 83 | 17 |
| Drone: 3 | 180 | 82 | 17 | 1 | 50 | 43 | 37 | 22 | 65 | 24 |
| Drone: 5 | 360 | 53 | 42 | 5 | 32 | 60 | 12 | 22 | 53 | 101 |
| Hedef: 3 | 240 | 78 | 18 | 4 | 31 | 59 | 11 | 25 | 44 | 74 |
| Hedef: 5 | 240 | 69 | 27 | 4 | 41 | 48 | 22 | 23 | 71 | 49 |
| Hedef: 10 | 240 | 65 | 32 | 2 | 34 | 62 | 15 | 22 | 75 | 59 |
| Ziyaret: tek | 360 | 72 | 25 | 2 | 37 | 54 | 15 | 23 | 74 | 43 |
| Ziyaret: coklu | 360 | 69 | 27 | 5 | 34 | 58 | 18 | 22 | 56 | 78 |
| Ortam: duvarsiz_ruzgarsiz | 180 | 82 | 17 | 1 | 50 | 43 | 37 | 22 | 65 | 24 |
| Ortam: duvarli_ruzgarsiz | 180 | 51 | 44 | 6 | 32 | 59 | 10 | 22 | 46 | 112 |
| Ortam: duvarsiz_ruzgarli | 180 | 56 | 41 | 4 | 32 | 60 | 14 | 23 | 63 | 90 |
| Ortam: duvarli_ruzgarli | 180 | 94 | 3 | 3 | 54 | 20 | 40 | 39 | 83 | 17 |

**Ground × eşik × drone (ana ölçüt)**

| Ground / eşik / drone | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| yok / 50 / 2 | 30 | 87 | 7 | 7 | 37 | 50 | 50 | 28 | 80 | 24 |
| yok / 50 / 3 | 30 | 93 | 7 | 0 | 0 | 100 | 0 | 2 | – | 18 |
| yok / 50 / 5 | 60 | 50 | 48 | 2 | 22 | 79 | 7 | 21 | 33 | 124 |
| yok / 100 / 2 | 30 | 97 | 3 | 0 | 70 | 0 | 100 | 39 | – | 16 |
| yok / 100 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 17 |
| yok / 100 / 5 | 60 | 90 | 8 | 2 | 48 | 20 | 0 | 25 | 60 | 44 |
| yok / 200 / 2 | 30 | 100 | 0 | 0 | – | – | – | – | – | 15 |
| yok / 200 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 11 |
| yok / 200 / 5 | 60 | 95 | 5 | 0 | 14 | 100 | 0 | 5 | – | 69 |
| var / 50 / 2 | 30 | 100 | 0 | 0 | – | – | – | – | – | 4 |
| var / 50 / 3 | 30 | 33 | 67 | 0 | 52 | 40 | 35 | 22 | – | 44 |
| var / 50 / 5 | 60 | 3 | 92 | 5 | 26 | 73 | 13 | 17 | 60 | 96 |
| var / 100 / 2 | 30 | 90 | 3 | 7 | 67 | 0 | 0 | 71 | 80 | 26 |
| var / 100 / 3 | 30 | 70 | 23 | 7 | 60 | 29 | 57 | 27 | 65 | 32 |
| var / 100 / 5 | 60 | 13 | 72 | 15 | 37 | 47 | 12 | 29 | 48 | 166 |
| var / 200 / 2 | 30 | 90 | 3 | 7 | 60 | 0 | 0 | 35 | 90 | 17 |
| var / 200 / 3 | 30 | 97 | 3 | 0 | 22 | 100 | 0 | 9 | – | 22 |
| var / 200 / 5 | 60 | 67 | 28 | 5 | 53 | 24 | 24 | 45 | 67 | 109 |

**Koşul koşul (başarıya göre sıralı, en kötü üstte)**

| Koşul | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| duvarsiz_ruzgarli / coklu / var / 50 / 5 / 5 | 30 | 0 | 90 | 10 | 25 | 70 | 15 | 15 | 60 | 136 |
| duvarli_ruzgarsiz / tek / var / 50 / 5 / 10 | 30 | 7 | 93 | 0 | 27 | 75 | 11 | 18 | – | 55 |
| duvarli_ruzgarsiz / coklu / var / 100 / 5 / 3 | 30 | 10 | 67 | 23 | 38 | 40 | 10 | 29 | 41 | 234 |
| duvarsiz_ruzgarli / tek / var / 100 / 5 / 10 | 30 | 17 | 77 | 7 | 37 | 52 | 13 | 27 | 70 | 98 |
| duvarsiz_ruzgarsiz / coklu / var / 50 / 3 / 5 | 30 | 33 | 67 | 0 | 52 | 40 | 35 | 22 | – | 44 |
| duvarli_ruzgarsiz / coklu / yok / 50 / 5 / 3 | 30 | 47 | 50 | 3 | 15 | 93 | 7 | 15 | 33 | 129 |
| duvarsiz_ruzgarli / tek / yok / 50 / 5 / 10 | 30 | 53 | 47 | 0 | 30 | 64 | 7 | 23 | – | 118 |
| duvarli_ruzgarsiz / tek / var / 200 / 5 / 5 | 30 | 67 | 30 | 3 | 60 | 11 | 22 | 45 | 80 | 85 |
| duvarsiz_ruzgarli / coklu / var / 200 / 5 / 3 | 30 | 67 | 27 | 7 | 44 | 38 | 25 | 46 | 61 | 134 |
| duvarsiz_ruzgarsiz / tek / var / 100 / 3 / 10 | 30 | 70 | 23 | 7 | 60 | 29 | 57 | 27 | 65 | 32 |
| duvarli_ruzgarsiz / tek / yok / 100 / 5 / 5 | 30 | 80 | 17 | 3 | 48 | 20 | 0 | 25 | 60 | 50 |
| duvarli_ruzgarli / coklu / yok / 50 / 2 / 5 | 30 | 87 | 7 | 7 | 37 | 50 | 50 | 28 | 80 | 24 |
| duvarli_ruzgarli / coklu / var / 100 / 2 / 5 | 30 | 90 | 3 | 7 | 67 | 0 | 0 | 71 | 80 | 26 |
| duvarli_ruzgarli / tek / var / 200 / 2 / 10 | 30 | 90 | 3 | 7 | 60 | 0 | 0 | 35 | 90 | 17 |
| duvarsiz_ruzgarsiz / tek / yok / 50 / 3 / 10 | 30 | 93 | 7 | 0 | 0 | 100 | 0 | 2 | – | 18 |
| duvarli_ruzgarsiz / coklu / yok / 200 / 5 / 10 | 30 | 93 | 7 | 0 | 22 | 100 | 0 | 8 | – | 121 |
| duvarsiz_ruzgarsiz / coklu / var / 200 / 3 / 3 | 30 | 97 | 3 | 0 | 22 | 100 | 0 | 9 | – | 22 |
| duvarli_ruzgarli / tek / yok / 100 / 2 / 10 | 30 | 97 | 3 | 0 | 70 | 0 | 100 | 39 | – | 16 |
| duvarsiz_ruzgarli / tek / yok / 200 / 5 / 5 | 30 | 97 | 3 | 0 | 0 | 100 | 0 | 1 | – | 18 |
| duvarli_ruzgarli / tek / var / 50 / 2 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 4 |
| duvarsiz_ruzgarsiz / coklu / yok / 100 / 3 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 17 |
| duvarsiz_ruzgarli / coklu / yok / 100 / 5 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 39 |
| duvarli_ruzgarli / coklu / yok / 200 / 2 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 15 |
| duvarsiz_ruzgarsiz / tek / yok / 200 / 3 / 5 | 30 | 100 | 0 | 0 | – | – | – | – | – | 11 |
| duvarli_ruzgarli / coklu / var / 500 / 5 / 10 | 30 | 100 | 0 | 0 | – | – | – | – | – | 173 |
| duvarsiz_ruzgarsiz / tek / yok / 500 / 2 / 5 | 30 | 100 | 0 | 0 | – | – | – | – | – | 7 |

### Kol `gerg` (ölçümler: [40010, 44012, 48014])

**Özet**

| Grup | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| Hepsi (kontrol dahil) | 780 | 71 | 28 | 2 | 25 | 68 | 14 | 13 | 61 | 62 |
| Ana ölçüt (eşik 50/100/200) | 720 | 68 | 30 | 2 | 25 | 68 | 14 | 13 | 61 | 55 |
| Kontrol (eşik 500) | 60 | 98 | 2 | 0 | 43 | 0 | 0 | 16 | – | 148 |
| Ground: yok | 360 | 85 | 14 | 1 | 20 | 75 | 14 | 7 | 37 | 51 |
| Ground: var | 360 | 52 | 46 | 2 | 27 | 66 | 14 | 14 | 69 | 59 |
| Eşik: 50 | 240 | 57 | 42 | 0 | 15 | 86 | 7 | 7 | 22 | 60 |
| Eşik: 100 | 240 | 65 | 32 | 3 | 37 | 46 | 22 | 31 | 62 | 59 |
| Eşik: 200 | 240 | 83 | 15 | 2 | 29 | 62 | 16 | 11 | 70 | 46 |
| Drone: 2 | 180 | 84 | 13 | 3 | 50 | 35 | 43 | 42 | 82 | 20 |
| Drone: 3 | 180 | 81 | 18 | 1 | 34 | 53 | 16 | 16 | 85 | 27 |
| Drone: 5 | 360 | 54 | 44 | 1 | 20 | 76 | 9 | 12 | 31 | 86 |
| Hedef: 3 | 240 | 75 | 25 | 1 | 17 | 83 | 8 | 7 | 17 | 63 |
| Hedef: 5 | 240 | 67 | 32 | 1 | 26 | 65 | 14 | 8 | 40 | 32 |
| Hedef: 10 | 240 | 64 | 33 | 3 | 30 | 59 | 18 | 21 | 83 | 69 |
| Ziyaret: tek | 360 | 72 | 26 | 2 | 32 | 52 | 20 | 23 | 69 | 45 |
| Ziyaret: coklu | 360 | 65 | 34 | 1 | 20 | 80 | 10 | 7 | 38 | 65 |
| Ortam: duvarsiz_ruzgarsiz | 180 | 81 | 18 | 1 | 34 | 53 | 16 | 16 | 85 | 27 |
| Ortam: duvarli_ruzgarsiz | 180 | 46 | 52 | 2 | 20 | 78 | 11 | 12 | 18 | 101 |
| Ortam: duvarsiz_ruzgarli | 180 | 63 | 37 | 1 | 20 | 73 | 8 | 11 | 80 | 70 |
| Ortam: duvarli_ruzgarli | 180 | 84 | 13 | 3 | 50 | 35 | 43 | 42 | 82 | 20 |

**Ground × eşik × drone (ana ölçüt)**

| Ground / eşik / drone | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| yok / 50 / 2 | 30 | 80 | 20 | 0 | 30 | 67 | 33 | 7 | – | 31 |
| yok / 50 / 3 | 30 | 93 | 7 | 0 | 0 | 100 | 0 | 0 | – | 20 |
| yok / 50 / 5 | 60 | 65 | 33 | 2 | 4 | 100 | 0 | 4 | 22 | 137 |
| yok / 100 / 2 | 30 | 83 | 13 | 3 | 55 | 25 | 50 | 32 | 90 | 18 |
| yok / 100 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 16 |
| yok / 100 / 5 | 60 | 82 | 17 | 2 | 46 | 20 | 30 | 27 | 0 | 35 |
| yok / 200 / 2 | 30 | 97 | 3 | 0 | 0 | 100 | 0 | 2 | – | 16 |
| yok / 200 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 9 |
| yok / 200 / 5 | 60 | 87 | 13 | 0 | 10 | 100 | 0 | 5 | – | 78 |
| var / 50 / 2 | 30 | 97 | 3 | 0 | 0 | 100 | 0 | 4 | – | 5 |
| var / 50 / 3 | 30 | 43 | 57 | 0 | 29 | 65 | 12 | 10 | – | 48 |
| var / 50 / 5 | 60 | 7 | 93 | 0 | 13 | 89 | 5 | 9 | – | 50 |
| var / 100 / 2 | 30 | 73 | 23 | 3 | 63 | 14 | 43 | 59 | 80 | 31 |
| var / 100 / 3 | 30 | 73 | 20 | 7 | 52 | 17 | 33 | 31 | 85 | 41 |
| var / 100 / 5 | 60 | 15 | 82 | 3 | 28 | 61 | 14 | 25 | 46 | 147 |
| var / 200 / 2 | 30 | 77 | 13 | 10 | 75 | 0 | 75 | 67 | 80 | 20 |
| var / 200 / 3 | 30 | 77 | 23 | 0 | 41 | 43 | 14 | 28 | – | 29 |
| var / 200 / 5 | 60 | 70 | 28 | 2 | 23 | 65 | 12 | 11 | 40 | 69 |

**Koşul koşul (başarıya göre sıralı, en kötü üstte)**

| Koşul | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| duvarli_ruzgarsiz / tek / var / 50 / 5 / 10 | 30 | 7 | 93 | 0 | 19 | 82 | 11 | 13 | – | 69 |
| duvarsiz_ruzgarli / coklu / var / 50 / 5 / 5 | 30 | 7 | 93 | 0 | 8 | 96 | 0 | 4 | – | 31 |
| duvarli_ruzgarsiz / coklu / var / 100 / 5 / 3 | 30 | 13 | 83 | 3 | 19 | 84 | 12 | 12 | 11 | 133 |
| duvarsiz_ruzgarli / tek / var / 100 / 5 / 10 | 30 | 17 | 80 | 3 | 38 | 38 | 17 | 37 | 80 | 160 |
| duvarsiz_ruzgarsiz / coklu / var / 50 / 3 / 5 | 30 | 43 | 57 | 0 | 29 | 65 | 12 | 10 | – | 48 |
| duvarli_ruzgarsiz / coklu / yok / 50 / 5 / 3 | 30 | 43 | 53 | 3 | 5 | 100 | 0 | 4 | 22 | 184 |
| duvarli_ruzgarsiz / tek / var / 200 / 5 / 5 | 30 | 67 | 30 | 3 | 24 | 56 | 11 | 12 | 40 | 54 |
| duvarli_ruzgarsiz / tek / yok / 100 / 5 / 5 | 30 | 67 | 30 | 3 | 51 | 11 | 33 | 27 | 0 | 32 |
| duvarli_ruzgarli / coklu / var / 100 / 2 / 5 | 30 | 73 | 23 | 3 | 63 | 14 | 43 | 59 | 80 | 31 |
| duvarsiz_ruzgarsiz / tek / var / 100 / 3 / 10 | 30 | 73 | 20 | 7 | 52 | 17 | 33 | 31 | 85 | 41 |
| duvarsiz_ruzgarli / coklu / var / 200 / 5 / 3 | 30 | 73 | 27 | 0 | 22 | 75 | 12 | 10 | – | 83 |
| duvarli_ruzgarli / tek / var / 200 / 2 / 10 | 30 | 77 | 13 | 10 | 75 | 0 | 75 | 67 | 80 | 20 |
| duvarsiz_ruzgarsiz / coklu / var / 200 / 3 / 3 | 30 | 77 | 23 | 0 | 41 | 43 | 14 | 28 | – | 29 |
| duvarli_ruzgarsiz / coklu / yok / 200 / 5 / 10 | 30 | 77 | 23 | 0 | 11 | 100 | 0 | 7 | – | 136 |
| duvarli_ruzgarli / coklu / yok / 50 / 2 / 5 | 30 | 80 | 20 | 0 | 30 | 67 | 33 | 7 | – | 31 |
| duvarli_ruzgarli / tek / yok / 100 / 2 / 10 | 30 | 83 | 13 | 3 | 55 | 25 | 50 | 32 | 90 | 18 |
| duvarsiz_ruzgarli / tek / yok / 50 / 5 / 10 | 30 | 87 | 13 | 0 | 2 | 100 | 0 | 4 | – | 91 |
| duvarsiz_ruzgarsiz / tek / yok / 50 / 3 / 10 | 30 | 93 | 7 | 0 | 0 | 100 | 0 | 0 | – | 20 |
| duvarli_ruzgarli / tek / var / 50 / 2 / 3 | 30 | 97 | 3 | 0 | 0 | 100 | 0 | 4 | – | 5 |
| duvarsiz_ruzgarli / coklu / yok / 100 / 5 / 3 | 30 | 97 | 3 | 0 | 0 | 100 | 0 | 2 | – | 39 |
| duvarli_ruzgarli / coklu / yok / 200 / 2 / 3 | 30 | 97 | 3 | 0 | 0 | 100 | 0 | 2 | – | 16 |
| duvarsiz_ruzgarli / tek / yok / 200 / 5 / 5 | 30 | 97 | 3 | 0 | 0 | 100 | 0 | 1 | – | 19 |
| duvarli_ruzgarli / coklu / var / 500 / 5 / 10 | 30 | 97 | 3 | 0 | 43 | 0 | 0 | 16 | – | 287 |
| duvarsiz_ruzgarsiz / coklu / yok / 100 / 3 / 3 | 30 | 100 | 0 | 0 | – | – | – | – | – | 16 |
| duvarsiz_ruzgarsiz / tek / yok / 200 / 3 / 5 | 30 | 100 | 0 | 0 | – | – | – | – | – | 9 |
| duvarsiz_ruzgarsiz / tek / yok / 500 / 2 / 5 | 30 | 100 | 0 | 0 | – | – | – | – | – | 8 |

## B. Eğitim bölümleri (keşif %5, ground'lu koşullarda müfredat mesafesi ~0,91, zor koşullar daha sık örneklenir; son 10.000 bölüm)


### Kol `lr3` (bölüm 46728–56727)

**Özet**

| Grup | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| Hepsi (kontrol dahil) | 10000 | 64 | 35 | 2 | 42 | 45 | 22 | 25 | 64 | 78 |
| Ana ölçüt (eşik 50/100/200) | 9545 | 62 | 36 | 2 | 42 | 45 | 22 | 25 | 64 | 77 |
| Kontrol (eşik 500) | 455 | 98 | 2 | 0 | 36 | 38 | 12 | 21 | – | 93 |
| Ground: yok | 3884 | 74 | 25 | 1 | 30 | 62 | 13 | 21 | 60 | 68 |
| Ground: var | 5661 | 54 | 44 | 2 | 47 | 38 | 26 | 26 | 66 | 84 |
| Eşik: 50 | 4255 | 45 | 54 | 2 | 39 | 52 | 18 | 22 | 62 | 92 |
| Eşik: 100 | 3016 | 68 | 30 | 2 | 50 | 32 | 30 | 29 | 68 | 72 |
| Eşik: 200 | 2274 | 87 | 12 | 1 | 49 | 34 | 28 | 31 | 61 | 56 |
| Drone: 2 | 1627 | 91 | 8 | 1 | 47 | 38 | 29 | 24 | 72 | 21 |
| Drone: 3 | 1875 | 78 | 22 | 0 | 50 | 40 | 31 | 21 | 64 | 34 |
| Drone: 5 | 6043 | 49 | 48 | 2 | 41 | 46 | 21 | 25 | 64 | 106 |
| Hedef: 3 | 2752 | 71 | 28 | 1 | 39 | 52 | 17 | 23 | 50 | 74 |
| Hedef: 5 | 3070 | 69 | 30 | 1 | 46 | 44 | 25 | 21 | 74 | 64 |
| Hedef: 10 | 3723 | 50 | 47 | 3 | 42 | 42 | 23 | 28 | 67 | 91 |
| Ziyaret: tek | 4832 | 59 | 39 | 2 | 43 | 41 | 24 | 29 | 67 | 73 |
| Ziyaret: coklu | 4713 | 65 | 34 | 1 | 42 | 50 | 20 | 21 | 58 | 82 |
| Ortam: duvarsiz_ruzgarsiz | 1875 | 78 | 22 | 0 | 50 | 40 | 31 | 21 | 64 | 34 |
| Ortam: duvarli_ruzgarsiz | 3027 | 49 | 50 | 2 | 41 | 46 | 19 | 26 | 60 | 105 |
| Ortam: duvarsiz_ruzgarli | 3016 | 50 | 47 | 3 | 42 | 46 | 23 | 25 | 66 | 107 |
| Ortam: duvarli_ruzgarli | 1627 | 91 | 8 | 1 | 47 | 38 | 29 | 24 | 72 | 21 |

**Ground × eşik × drone (ana ölçüt)**

| Ground / eşik / drone | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| yok / 50 / 2 | 352 | 82 | 16 | 1 | 44 | 38 | 28 | 27 | 78 | 32 |
| yok / 50 / 3 | 243 | 95 | 5 | 0 | 51 | 33 | 50 | 24 | – | 24 |
| yok / 50 / 5 | 1185 | 34 | 63 | 3 | 28 | 66 | 10 | 21 | 56 | 127 |
| yok / 100 / 2 | 266 | 94 | 6 | 0 | 40 | 35 | 18 | 16 | – | 19 |
| yok / 100 / 3 | 234 | 97 | 3 | 0 | 28 | 67 | 17 | 10 | – | 24 |
| yok / 100 / 5 | 602 | 85 | 13 | 1 | 36 | 54 | 21 | 22 | 65 | 57 |
| yok / 200 / 2 | 231 | 96 | 4 | 0 | 38 | 56 | 22 | 21 | – | 18 |
| yok / 200 / 3 | 231 | 100 | 0 | 0 | 0 | 100 | 0 | 3 | – | 12 |
| yok / 200 / 5 | 540 | 92 | 8 | 0 | 38 | 51 | 15 | 14 | 80 | 85 |
| var / 50 / 2 | 243 | 96 | 4 | 0 | 57 | 40 | 20 | 13 | – | 6 |
| var / 50 / 3 | 556 | 46 | 54 | 0 | 50 | 42 | 29 | 20 | – | 56 |
| var / 50 / 5 | 1676 | 30 | 69 | 2 | 42 | 46 | 20 | 24 | 68 | 115 |
| var / 100 / 2 | 243 | 93 | 6 | 1 | 45 | 50 | 29 | 22 | 80 | 31 |
| var / 100 / 3 | 374 | 79 | 20 | 1 | 54 | 26 | 39 | 27 | 64 | 33 |
| var / 100 / 5 | 1297 | 40 | 56 | 4 | 51 | 29 | 31 | 31 | 68 | 118 |
| var / 200 / 2 | 292 | 89 | 9 | 3 | 58 | 28 | 44 | 35 | 68 | 16 |
| var / 200 / 3 | 237 | 93 | 7 | 0 | 41 | 59 | 24 | 11 | – | 30 |
| var / 200 / 5 | 743 | 74 | 23 | 2 | 52 | 27 | 30 | 35 | 57 | 86 |

**Koşul koşul (başarıya göre sıralı, en kötü üstte)**

| Koşul | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| duvarli_ruzgarsiz / tek / var / 50 / 5 / 10 | 915 | 17 | 81 | 3 | 42 | 43 | 20 | 27 | 65 | 109 |
| duvarsiz_ruzgarli / tek / yok / 50 / 5 / 10 | 650 | 30 | 65 | 5 | 27 | 66 | 12 | 25 | 58 | 145 |
| duvarsiz_ruzgarli / tek / var / 100 / 5 / 10 | 691 | 31 | 64 | 5 | 53 | 23 | 36 | 33 | 75 | 112 |
| duvarli_ruzgarsiz / coklu / yok / 50 / 5 / 3 | 535 | 38 | 61 | 1 | 28 | 67 | 7 | 17 | 42 | 106 |
| duvarsiz_ruzgarli / coklu / var / 50 / 5 / 5 | 761 | 45 | 54 | 1 | 42 | 51 | 21 | 18 | 80 | 122 |
| duvarsiz_ruzgarsiz / coklu / var / 50 / 3 / 5 | 556 | 46 | 54 | 0 | 50 | 42 | 29 | 20 | – | 56 |
| duvarli_ruzgarsiz / coklu / var / 100 / 5 / 3 | 606 | 52 | 46 | 2 | 48 | 39 | 23 | 27 | 50 | 125 |
| duvarsiz_ruzgarli / coklu / var / 200 / 5 / 3 | 389 | 73 | 24 | 3 | 49 | 37 | 27 | 28 | 48 | 97 |
| duvarli_ruzgarsiz / tek / var / 200 / 5 / 5 | 354 | 76 | 22 | 2 | 56 | 14 | 34 | 43 | 73 | 74 |
| duvarsiz_ruzgarsiz / tek / var / 100 / 3 / 10 | 374 | 79 | 20 | 1 | 54 | 26 | 39 | 27 | 64 | 33 |
| duvarli_ruzgarli / coklu / yok / 50 / 2 / 5 | 352 | 82 | 16 | 1 | 44 | 38 | 28 | 27 | 78 | 32 |
| duvarli_ruzgarsiz / tek / yok / 100 / 5 / 5 | 325 | 84 | 14 | 2 | 34 | 52 | 22 | 22 | 63 | 56 |
| duvarsiz_ruzgarli / coklu / yok / 100 / 5 / 3 | 277 | 87 | 12 | 1 | 39 | 56 | 21 | 21 | 72 | 57 |
| duvarli_ruzgarsiz / coklu / yok / 200 / 5 / 10 | 292 | 88 | 12 | 0 | 37 | 53 | 15 | 13 | – | 138 |
| duvarli_ruzgarli / tek / var / 200 / 2 / 10 | 292 | 89 | 9 | 3 | 58 | 28 | 44 | 35 | 68 | 16 |
| duvarsiz_ruzgarsiz / coklu / var / 200 / 3 / 3 | 237 | 93 | 7 | 0 | 41 | 59 | 24 | 11 | – | 30 |
| duvarli_ruzgarli / coklu / var / 100 / 2 / 5 | 243 | 93 | 6 | 1 | 45 | 50 | 29 | 22 | 80 | 31 |
| duvarli_ruzgarli / tek / yok / 100 / 2 / 10 | 266 | 94 | 6 | 0 | 40 | 35 | 18 | 16 | – | 19 |
| duvarsiz_ruzgarsiz / tek / yok / 50 / 3 / 10 | 243 | 95 | 5 | 0 | 51 | 33 | 50 | 24 | – | 24 |
| duvarli_ruzgarli / tek / var / 50 / 2 / 3 | 243 | 96 | 4 | 0 | 57 | 40 | 20 | 13 | – | 6 |
| duvarli_ruzgarli / coklu / yok / 200 / 2 / 3 | 231 | 96 | 4 | 0 | 38 | 56 | 22 | 21 | – | 18 |
| duvarsiz_ruzgarli / tek / yok / 200 / 5 / 5 | 248 | 97 | 3 | 0 | 40 | 43 | 14 | 45 | 80 | 22 |
| duvarli_ruzgarli / coklu / var / 500 / 5 / 10 | 230 | 97 | 3 | 0 | 42 | 33 | 17 | 25 | – | 175 |
| duvarsiz_ruzgarsiz / coklu / yok / 100 / 3 / 3 | 234 | 97 | 3 | 0 | 28 | 67 | 17 | 10 | – | 24 |
| duvarsiz_ruzgarsiz / tek / yok / 500 / 2 / 5 | 225 | 99 | 1 | 0 | 20 | 50 | 0 | 15 | – | 9 |
| duvarsiz_ruzgarsiz / tek / yok / 200 / 3 / 5 | 231 | 100 | 0 | 0 | 0 | 100 | 0 | 3 | – | 12 |

### Kol `gerg` (bölüm 39982–49981)

**Özet**

| Grup | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| Hepsi (kontrol dahil) | 10000 | 66 | 33 | 0 | 39 | 52 | 20 | 18 | 65 | 69 |
| Ana ölçüt (eşik 50/100/200) | 9539 | 65 | 35 | 1 | 39 | 52 | 20 | 18 | 65 | 65 |
| Kontrol (eşik 500) | 461 | 98 | 2 | 0 | 52 | 44 | 44 | 21 | – | 135 |
| Ground: yok | 3919 | 76 | 23 | 0 | 31 | 63 | 16 | 13 | 71 | 60 |
| Ground: var | 5620 | 56 | 43 | 1 | 42 | 48 | 22 | 20 | 64 | 69 |
| Eşik: 50 | 3985 | 52 | 48 | 0 | 39 | 53 | 21 | 16 | 64 | 72 |
| Eşik: 100 | 3085 | 67 | 32 | 1 | 37 | 52 | 17 | 21 | 67 | 61 |
| Eşik: 200 | 2469 | 82 | 17 | 1 | 42 | 46 | 26 | 20 | 64 | 60 |
| Drone: 2 | 1600 | 89 | 10 | 1 | 40 | 48 | 23 | 18 | 67 | 24 |
| Drone: 3 | 2029 | 77 | 23 | 0 | 47 | 43 | 27 | 20 | 50 | 37 |
| Drone: 5 | 5910 | 54 | 46 | 1 | 37 | 54 | 19 | 18 | 65 | 86 |
| Hedef: 3 | 2968 | 67 | 32 | 0 | 30 | 66 | 13 | 14 | 62 | 61 |
| Hedef: 5 | 3161 | 66 | 34 | 0 | 44 | 46 | 23 | 19 | 57 | 58 |
| Hedef: 10 | 3410 | 61 | 38 | 1 | 41 | 46 | 24 | 20 | 72 | 76 |
| Ziyaret: tek | 4393 | 69 | 30 | 1 | 41 | 45 | 23 | 21 | 70 | 52 |
| Ziyaret: coklu | 5146 | 61 | 39 | 0 | 38 | 57 | 19 | 16 | 61 | 77 |
| Ortam: duvarsiz_ruzgarsiz | 2029 | 77 | 23 | 0 | 47 | 43 | 27 | 20 | 50 | 37 |
| Ortam: duvarli_ruzgarsiz | 3015 | 54 | 46 | 0 | 35 | 56 | 17 | 16 | 55 | 82 |
| Ortam: duvarsiz_ruzgarli | 2895 | 53 | 46 | 1 | 40 | 51 | 21 | 20 | 68 | 91 |
| Ortam: duvarli_ruzgarli | 1600 | 89 | 10 | 1 | 40 | 48 | 23 | 18 | 67 | 24 |

**Ground × eşik × drone (ana ölçüt)**

| Ground / eşik / drone | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| yok / 50 / 2 | 324 | 77 | 22 | 0 | 33 | 61 | 19 | 13 | 67 | 39 |
| yok / 50 / 3 | 279 | 89 | 10 | 0 | 20 | 76 | 10 | 2 | 50 | 27 |
| yok / 50 / 5 | 1003 | 51 | 49 | 0 | 26 | 71 | 13 | 11 | 70 | 89 |
| yok / 100 / 2 | 255 | 93 | 7 | 0 | 36 | 53 | 18 | 15 | 60 | 21 |
| yok / 100 / 3 | 254 | 92 | 8 | 0 | 33 | 60 | 25 | 10 | – | 25 |
| yok / 100 / 5 | 671 | 78 | 21 | 0 | 36 | 52 | 14 | 19 | 89 | 47 |
| yok / 200 / 2 | 243 | 97 | 3 | 0 | 32 | 57 | 14 | 21 | – | 19 |
| yok / 200 / 3 | 233 | 99 | 1 | 0 | 50 | 50 | 50 | 19 | – | 11 |
| yok / 200 / 5 | 657 | 79 | 21 | 0 | 43 | 48 | 28 | 14 | – | 112 |
| var / 50 / 2 | 242 | 92 | 8 | 0 | 44 | 53 | 11 | 9 | – | 7 |
| var / 50 / 3 | 570 | 52 | 48 | 0 | 49 | 44 | 28 | 20 | – | 60 |
| var / 50 / 5 | 1567 | 34 | 66 | 0 | 43 | 46 | 23 | 17 | 59 | 91 |
| var / 100 / 2 | 278 | 87 | 11 | 1 | 45 | 35 | 23 | 29 | 57 | 31 |
| var / 100 / 3 | 393 | 73 | 27 | 0 | 51 | 30 | 31 | 27 | – | 35 |
| var / 100 / 5 | 1234 | 44 | 55 | 1 | 35 | 56 | 16 | 21 | 67 | 100 |
| var / 200 / 2 | 258 | 92 | 7 | 2 | 68 | 0 | 65 | 38 | 80 | 18 |
| var / 200 / 3 | 300 | 85 | 15 | 0 | 44 | 40 | 22 | 24 | – | 37 |
| var / 200 / 5 | 778 | 71 | 28 | 1 | 40 | 49 | 22 | 23 | 57 | 66 |

**Koşul koşul (başarıya göre sıralı, en kötü üstte)**

| Koşul | Bölüm | Başarı % | Kopma % | Süre aşımı % | Kopmada işin %'si bitmiş | Erken kopma % | Geç kopma % | Kopma anı (sürenin %'si) | Süre aşımında iş % | Karar değişimi |
|---|---|---|---|---|---|---|---|---|---|---|
| duvarsiz_ruzgarli / coklu / var / 50 / 5 / 5 | 829 | 32 | 67 | 1 | 44 | 48 | 22 | 17 | 59 | 112 |
| duvarli_ruzgarsiz / tek / var / 50 / 5 / 10 | 738 | 36 | 64 | 0 | 42 | 43 | 24 | 17 | – | 67 |
| duvarsiz_ruzgarli / tek / var / 100 / 5 / 10 | 593 | 38 | 60 | 2 | 39 | 45 | 18 | 30 | 71 | 116 |
| duvarli_ruzgarsiz / coklu / yok / 50 / 5 / 3 | 528 | 40 | 60 | 0 | 22 | 75 | 6 | 9 | 61 | 91 |
| duvarli_ruzgarsiz / coklu / var / 100 / 5 / 3 | 641 | 49 | 51 | 0 | 31 | 68 | 13 | 15 | 52 | 85 |
| duvarsiz_ruzgarsiz / coklu / var / 50 / 3 / 5 | 570 | 52 | 48 | 0 | 49 | 44 | 28 | 20 | – | 60 |
| duvarsiz_ruzgarli / tek / yok / 50 / 5 / 10 | 475 | 62 | 37 | 1 | 34 | 62 | 25 | 15 | 77 | 86 |
| duvarsiz_ruzgarli / coklu / var / 200 / 5 / 3 | 396 | 65 | 33 | 2 | 39 | 57 | 22 | 19 | 59 | 86 |
| duvarli_ruzgarsiz / coklu / yok / 200 / 5 / 10 | 419 | 69 | 31 | 0 | 42 | 49 | 28 | 14 | – | 163 |
| duvarsiz_ruzgarsiz / tek / var / 100 / 3 / 10 | 393 | 73 | 27 | 0 | 51 | 30 | 31 | 27 | – | 35 |
| duvarsiz_ruzgarli / coklu / yok / 100 / 5 / 3 | 364 | 73 | 26 | 1 | 33 | 59 | 13 | 18 | 89 | 60 |
| duvarli_ruzgarsiz / tek / var / 200 / 5 / 5 | 382 | 77 | 22 | 1 | 41 | 36 | 22 | 24 | 53 | 44 |
| duvarli_ruzgarli / coklu / yok / 50 / 2 / 5 | 324 | 77 | 22 | 0 | 33 | 61 | 19 | 13 | 67 | 39 |
| duvarli_ruzgarsiz / tek / yok / 100 / 5 / 5 | 307 | 84 | 16 | 0 | 42 | 38 | 17 | 20 | – | 32 |
| duvarsiz_ruzgarsiz / coklu / var / 200 / 3 / 3 | 300 | 85 | 15 | 0 | 44 | 40 | 22 | 24 | – | 37 |
| duvarli_ruzgarli / coklu / var / 100 / 2 / 5 | 278 | 87 | 11 | 1 | 45 | 35 | 23 | 29 | 57 | 31 |
| duvarsiz_ruzgarsiz / tek / yok / 50 / 3 / 10 | 279 | 89 | 10 | 0 | 20 | 76 | 10 | 2 | 50 | 27 |
| duvarli_ruzgarli / tek / var / 200 / 2 / 10 | 258 | 92 | 7 | 2 | 68 | 0 | 65 | 38 | 80 | 18 |
| duvarsiz_ruzgarsiz / coklu / yok / 100 / 3 / 3 | 254 | 92 | 8 | 0 | 33 | 60 | 25 | 10 | – | 25 |
| duvarli_ruzgarli / tek / var / 50 / 2 / 3 | 242 | 92 | 8 | 0 | 44 | 53 | 11 | 9 | – | 7 |
| duvarli_ruzgarli / tek / yok / 100 / 2 / 10 | 255 | 93 | 7 | 0 | 36 | 53 | 18 | 15 | 60 | 21 |
| duvarli_ruzgarli / coklu / var / 500 / 5 / 10 | 229 | 97 | 3 | 0 | 48 | 50 | 38 | 16 | – | 262 |
| duvarsiz_ruzgarli / tek / yok / 200 / 5 / 5 | 238 | 97 | 3 | 0 | 46 | 29 | 29 | 26 | – | 22 |
| duvarli_ruzgarli / coklu / yok / 200 / 2 / 3 | 243 | 97 | 3 | 0 | 32 | 57 | 14 | 21 | – | 19 |
| duvarsiz_ruzgarsiz / tek / yok / 200 / 3 / 5 | 233 | 99 | 1 | 0 | 50 | 50 | 50 | 19 | – | 11 |
| duvarsiz_ruzgarsiz / tek / yok / 500 / 2 / 5 | 232 | 100 | 0 | 0 | 80 | 0 | 100 | 41 | – | 9 |
