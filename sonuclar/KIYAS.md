# KIYAS — koşulların yan yana karşılaştırması

Üretildi: 2026-12-25 11:42 (`tools/kiyas.py`)

## Nasıl okunur

- **Başarı** = bölüm başına 0/1: bütün hedefler bağlantı kopmadan ve süre dolmadan ziyaret edildiyse 1.
- Ölçüm: **doğrulama** (eğitimde görülmemiş 10 harita, 26 koşul, rastgelelik kapalı, ε = 0).
- Her sütun o koşunun **son 3 doğrulama ölçümünün** birleşimidir (koşul başına 30 deneme).
- **Asıl ölçü** = eşik 50 / 100 / 200 (24 koşul). Eşik 500 ayrı kontrol satırıdır.
- Tek tohum. Tek bir hücrede ±15 puan oynama olağandır; grup satırları daha güvenilir.
- Bu sayılar **makale tablosu değildir**; makale tablosu eğitim bitince mühürlü test haritalarından gelir.

## Koşular

| Ad | Klasör | Kullanılan doğrulama noktaları (bölüm) | Toplam deneme |
|---|---|---|---|
| Önceki | `runs/arsiv_2026-12-24/sifir_s_tam_lr3` | 60000, 64000, 68000 | 780 |
| Referans | `runs/v7_ref_s1` | 56000, 60000, 62400 | 780 |
| Yeni düzen | `runs/v7_egt_s1` | 56000, 60000, 62400 | 780 |

- Önceki koşu eski doğrulama haritalarında (ana tohum 71002), v7 kolları yeni haritalarda (72002) ölçüldü: ikisi de görülmemiş, ama aynı haritalar değil.
- Referans ve Yeni düzen aynı ağ, aynı ödül, aynı başlangıç ağırlıkları; fark yalnız eğitim düzeninde (kopma kaybı D64, oranlı hafıza D65, tam menzil payı D57).

## 1. Genel

### Başarı

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| asıl ölçü (eşik 50/100/200) | %69 | %70 | %83 | 720 |
| kontrol (eşik 500) | %100 | %97 | %98 | 60 |

### Kopma oranı (asıl ölçü)

| | Önceki | Referans | Yeni düzen |
|---|---|---|---|
| tümü | %28 | %30 | %15 |
| ground yok | %16 | %14 | %5 |
| ground var | %39 | %46 | %26 |
| ground var + 5 drone | %68 | %68 | %43 |
| ground var + 5 drone + eşik 50 | %93 | %95 | %80 |

### Zaman aşımı oranı (asıl ölçü)

| | Önceki | Referans | Yeni düzen |
|---|---|---|---|
| tümü | %3 | %0 | %1 |
| ground yok | %1 | %0 | %0 |
| ground var | %4 | %1 | %2 |
| ground var + 5 drone | %6 | %1 | %4 |
| ground var + 5 drone + eşik 50 | %7 | %0 | %8 |

## 2. Tek etkenler (asıl ölçü)

### Ground

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| ground var | %56 | %54 | %72 | 360 |
| ground yok | %83 | %86 | %95 | 360 |

### Eşik

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| 50 | %52 | %54 | %68 | 240 |
| 100 | %69 | %72 | %86 | 240 |
| 200 | %88 | %83 | %96 | 240 |

### Drone sayısı

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| 2 | %90 | %96 | %98 | 180 |
| 3 | %88 | %77 | %91 | 180 |
| 5 | %50 | %53 | %72 | 360 |

### Hedef sayısı

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| 3 | %76 | %72 | %91 | 240 |
| 5 | %70 | %72 | %82 | 240 |
| 10 | %62 | %65 | %78 | 240 |

### Ziyaret türü

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| çoklu ziyaret | %70 | %64 | %82 | 360 |
| tek ziyaret | %69 | %76 | %84 | 360 |

### Duvar

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| duvarlı | %70 | %73 | %85 | 360 |
| duvarsız | %69 | %66 | %82 | 360 |

### Yavaş bölge

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| yavaş bölgeli | %70 | %76 | %86 | 360 |
| yavaş bölgesiz | %69 | %64 | %81 | 360 |

### Dört ortam

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| duvarlı + yavaş bölgeli | %90 | %96 | %98 | 180 |
| duvarlı + yavaş bölgesiz | %49 | %51 | %71 | 180 |
| duvarsız + yavaş bölgeli | %50 | %55 | %74 | 180 |
| duvarsız + yavaş bölgesiz | %88 | %77 | %91 | 180 |

> **Uyarı (ortam tabloları):** 26 koşulluk kümede her hücre tek bir ortam ve ziyaret türüyle eşleşmiştir. En zor hücreler (ground var + 5 drone + dar eşik) *duvarlı + yavaş bölgesiz* ve *duvarsız + yavaş bölgeli* ortamlara düşer; bu ortamların düşük görünmesi ortamdan değil, hücrelerin zorluğundandır. Ortam etkisinin temiz ölçümü 576 koşullu testten gelir.

## 3. İkili ve üçlü kırılımlar (asıl ölçü)

### Ground × drone

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| ground var, 2 drone | %93 | %99 | %99 | 90 |
| ground var, 3 drone | %79 | %53 | %81 | 90 |
| ground var, 5 drone | %26 | %31 | %53 | 180 |
| ground yok, 2 drone | %87 | %93 | %98 | 90 |
| ground yok, 3 drone | %98 | %100 | %100 | 90 |
| ground yok, 5 drone | %73 | %74 | %92 | 180 |

### Ground × eşik

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| ground var, eşik 50 | %39 | %34 | %46 | 120 |
| ground var, eşik 100 | %48 | %52 | %75 | 120 |
| ground var, eşik 200 | %81 | %75 | %94 | 120 |
| ground yok, eşik 50 | %65 | %74 | %91 | 120 |
| ground yok, eşik 100 | %89 | %92 | %97 | 120 |
| ground yok, eşik 200 | %94 | %91 | %98 | 120 |

### Ground × ziyaret

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| ground var, çoklu ziyaret | %55 | %49 | %71 | 180 |
| ground var, tek ziyaret | %57 | %58 | %72 | 180 |
| ground yok, çoklu ziyaret | %85 | %78 | %94 | 180 |
| ground yok, tek ziyaret | %81 | %93 | %97 | 180 |

### Drone × hedef

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| 2 drone, 3 hedef | %95 | %100 | %100 | 60 |
| 2 drone, 5 hedef | %87 | %92 | %98 | 60 |
| 2 drone, 10 hedef | %88 | %97 | %97 | 60 |
| 3 drone, 3 hedef | %100 | %87 | %97 | 60 |
| 3 drone, 5 hedef | %75 | %63 | %80 | 60 |
| 3 drone, 10 hedef | %90 | %80 | %95 | 60 |
| 5 drone, 3 hedef | %55 | %51 | %83 | 120 |
| 5 drone, 5 hedef | %58 | %66 | %74 | 120 |
| 5 drone, 10 hedef | %36 | %42 | %60 | 120 |

### Ground × eşik × drone

| | Önceki | Referans | Yeni düzen | Deneme (son sütun) |
|---|---|---|---|---|
| ground var, eşik 50, 2 drone | %100 | %100 | %100 | 30 |
| ground var, eşik 50, 3 drone | %57 | %27 | %60 | 30 |
| ground var, eşik 50, 5 drone | %0 | %5 | %12 | 60 |
| ground var, eşik 100, 2 drone | %90 | %100 | %100 | 30 |
| ground var, eşik 100, 3 drone | %80 | %60 | %90 | 30 |
| ground var, eşik 100, 5 drone | %12 | %23 | %55 | 60 |
| ground var, eşik 200, 2 drone | %90 | %97 | %97 | 30 |
| ground var, eşik 200, 3 drone | %100 | %73 | %93 | 30 |
| ground var, eşik 200, 5 drone | %67 | %65 | %93 | 60 |
| ground yok, eşik 50, 2 drone | %83 | %83 | %97 | 30 |
| ground yok, eşik 50, 3 drone | %100 | %100 | %100 | 30 |
| ground yok, eşik 50, 5 drone | %38 | %57 | %83 | 60 |
| ground yok, eşik 100, 2 drone | %87 | %97 | %97 | 30 |
| ground yok, eşik 100, 3 drone | %100 | %100 | %100 | 30 |
| ground yok, eşik 100, 5 drone | %85 | %85 | %95 | 60 |
| ground yok, eşik 200, 2 drone | %90 | %100 | %100 | 30 |
| ground yok, eşik 200, 3 drone | %93 | %100 | %100 | 30 |
| ground yok, eşik 200, 5 drone | %97 | %82 | %97 | 60 |

## 4. Koşul koşul (26 koşulun hepsi)

| Ground | Eşik | Drone | Hedef | Ziyaret | Ortam | Önceki | Referans | Yeni düzen | Fark (son − ilk) |
|---|---|---|---|---|---|---|---|---|---|
| var | 50 | 2 | 3 | tek | duvarlı + yavaş bölgeli | %100 | %100 | %100 | +0 |
| var | 50 | 3 | 5 | coklu | duvarsız + yavaş bölgesiz | %57 | %27 | %60 | +3 |
| var | 50 | 5 | 5 | coklu | duvarsız + yavaş bölgeli | %0 | %7 | %13 | +13 |
| var | 50 | 5 | 10 | tek | duvarlı + yavaş bölgesiz | %0 | %3 | %10 | +10 |
| var | 100 | 2 | 5 | coklu | duvarlı + yavaş bölgeli | %90 | %100 | %100 | +10 |
| var | 100 | 3 | 10 | tek | duvarsız + yavaş bölgesiz | %80 | %60 | %90 | +10 |
| var | 100 | 5 | 3 | coklu | duvarlı + yavaş bölgesiz | %13 | %30 | %63 | +50 |
| var | 100 | 5 | 10 | tek | duvarsız + yavaş bölgeli | %10 | %17 | %47 | +37 |
| var | 200 | 2 | 10 | tek | duvarlı + yavaş bölgeli | %90 | %97 | %97 | +7 |
| var | 200 | 3 | 3 | coklu | duvarsız + yavaş bölgesiz | %100 | %73 | %93 | -7 |
| var | 200 | 5 | 3 | coklu | duvarsız + yavaş bölgeli | %70 | %57 | %97 | +27 |
| var | 200 | 5 | 5 | tek | duvarlı + yavaş bölgesiz | %63 | %73 | %90 | +27 |
| var | 500 | 5 | 10 | coklu | duvarlı + yavaş bölgeli | %100 | %93 | %97 | -3 |
| yok | 50 | 2 | 5 | coklu | duvarlı + yavaş bölgeli | %83 | %83 | %97 | +13 |
| yok | 50 | 3 | 10 | tek | duvarsız + yavaş bölgesiz | %100 | %100 | %100 | +0 |
| yok | 50 | 5 | 3 | coklu | duvarlı + yavaş bölgesiz | %43 | %37 | %77 | +33 |
| yok | 50 | 5 | 10 | tek | duvarsız + yavaş bölgeli | %33 | %77 | %90 | +57 |
| yok | 100 | 2 | 10 | tek | duvarlı + yavaş bölgeli | %87 | %97 | %97 | +10 |
| yok | 100 | 3 | 3 | coklu | duvarsız + yavaş bölgesiz | %100 | %100 | %100 | +0 |
| yok | 100 | 5 | 3 | coklu | duvarsız + yavaş bölgeli | %93 | %80 | %97 | +3 |
| yok | 100 | 5 | 5 | tek | duvarlı + yavaş bölgesiz | %77 | %90 | %93 | +17 |
| yok | 200 | 2 | 3 | coklu | duvarlı + yavaş bölgeli | %90 | %100 | %100 | +10 |
| yok | 200 | 3 | 5 | tek | duvarsız + yavaş bölgesiz | %93 | %100 | %100 | +7 |
| yok | 200 | 5 | 5 | tek | duvarsız + yavaş bölgeli | %93 | %93 | %100 | +7 |
| yok | 200 | 5 | 10 | coklu | duvarlı + yavaş bölgesiz | %100 | %70 | %93 | -7 |
| yok | 500 | 2 | 5 | tek | duvarsız + yavaş bölgesiz | %100 | %100 | %100 | +0 |

**%80 ve üstü koşul sayısı (asıl ölçü, 24 koşul):** Önceki: 14; Referans: 12; Yeni düzen: 18

## 5. Eğitim boyunca doğrulama eğrisi (asıl ölçü, her nokta 240 deneme)

| Bölüm | Önceki | Referans | Yeni düzen |
|---|---|---|---|
| 0 | %3 | %10 | %10 |
| 4000 | %46 | %56 | %60 |
| 8000 | %67 | %67 | %69 |
| 12000 | %65 | %82 | %73 |
| 16000 | %65 | %89 | %72 |
| 20000 | %60 | %80 | %79 |
| 24000 | %68 | %84 | %77 |
| 28000 | %72 | %83 | %80 |
| 32000 | %71 | %81 | %82 |
| 36000 | %70 | %76 | %80 |
| 40000 | %69 | %80 | %86 |
| 44000 | %64 | %79 | %84 |
| 48000 | %66 | %78 | %86 |
| 52000 | %71 | %76 | %80 |
| 56000 | %74 | %72 | %83 |
| 60000 | %71 | %65 | %85 |
| 62400 | — | %72 | %82 |
| 64000 | %67 | — | — |
| 68000 | %70 | — | — |
