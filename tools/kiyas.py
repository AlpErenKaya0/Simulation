"""Kosulari dogrulama kayitlarindan (val.csv) yan yana kiyaslar ve tek bir MD dosyasi yazar.
Her kosunun SON `--son` dogrulama olcumu birlestirilir (kosul basina son x harita deneme, e = 0).

  .venv/bin/python tools/kiyas.py --out sonuclar/KIYAS.md \
      "Önceki=runs/arsiv_2026-12-24/sifir_s_tam_lr3" "Referans=runs/v7_ref_s1" "Yeni düzen=runs/v7_egt_s1"
"""
import argparse, collections as C, csv, time

AD = {"duvarli_ruzgarli": "duvarlı + yavaş bölgeli", "duvarli_ruzgarsiz": "duvarlı + yavaş bölgesiz",
      "duvarsiz_ruzgarli": "duvarsız + yavaş bölgeli", "duvarsiz_ruzgarsiz": "duvarsız + yavaş bölgesiz",
      "tek": "tek ziyaret", "coklu": "çoklu ziyaret", "var": "ground var", "yok": "ground yok"}


def load(path):
    d = C.defaultdict(list)
    for x in csv.DictReader(open(path + "/val.csv")):
        d[int(x["episode"])].append(x)
    return d


def oran(rows, alan="success"):
    if not rows:
        return None
    if alan == "success":
        return 100 * sum(int(r["success"]) for r in rows) / len(rows)
    return 100 * sum(int(r[alan]) for r in rows) / len(rows)


def yaz(v):
    return "—" if v is None else f"%{v:.0f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kosular", nargs="+"); ap.add_argument("--out", required=True); ap.add_argument("--son", type=int, default=3)
    a = ap.parse_args()
    K = [(s.split("=", 1)[0], load(s.split("=", 1)[1]), s.split("=", 1)[1]) for s in a.kosular]
    son = {ad: sum((d[e] for e in sorted(d)[-a.son:]), []) for ad, d, _ in K}
    P = lambda r: r["cond"].split("|")
    asil = lambda r: P(r)[3] != "500"
    adlar = [k[0] for k in K]
    L = [f"# KIYAS — koşulların yan yana karşılaştırması\n", f"Üretildi: {time.strftime('%Y-%m-%d %H:%M')} (`tools/kiyas.py`)\n",
         "## Nasıl okunur\n",
         "- **Başarı** = bölüm başına 0/1: bütün hedefler bağlantı kopmadan ve süre dolmadan ziyaret edildiyse 1.",
         "- Ölçüm: **doğrulama** (eğitimde görülmemiş 10 harita, 26 koşul, rastgelelik kapalı, ε = 0).",
         f"- Her sütun o koşunun **son {a.son} doğrulama ölçümünün** birleşimidir (koşul başına {a.son * 10} deneme).",
         "- **Asıl ölçü** = eşik 50 / 100 / 200 (24 koşul). Eşik 500 ayrı kontrol satırıdır.",
         "- Tek tohum. Tek bir hücrede ±15 puan oynama olağandır; grup satırları daha güvenilir.",
         "- Bu sayılar **makale tablosu değildir**; makale tablosu eğitim bitince mühürlü test haritalarından gelir.\n",
         "## Koşular\n", "| Ad | Klasör | Kullanılan doğrulama noktaları (bölüm) | Toplam deneme |", "|---|---|---|---|"]
    for ad, d, yol in K:
        L.append(f"| {ad} | `{yol}` | {', '.join(str(e) for e in sorted(d)[-a.son:])} | {len(son[ad])} |")
    L += ["", "- Önceki koşu eski doğrulama haritalarında (ana tohum 71002), v7 kolları yeni haritalarda (72002) ölçüldü: "
          "ikisi de görülmemiş, ama aynı haritalar değil.",
          "- Referans ve Yeni düzen aynı ağ, aynı ödül, aynı başlangıç ağırlıkları; fark yalnız eğitim düzeninde "
          "(kopma kaybı D64, oranlı hafıza D65, tam menzil payı D57).\n"]

    def tablo(baslik, anahtar, filtre=asil, sirala=None, etiket=str):
        g = {ad: C.defaultdict(list) for ad in adlar}
        for ad in adlar:
            for r in son[ad]:
                if filtre(r):
                    g[ad][anahtar(r)].append(r)
        ks = sorted(set().union(*[set(x) for x in g.values()]), key=sirala)
        o = [f"\n### {baslik}\n", "| | " + " | ".join(adlar) + " | Deneme (son sütun) |", "|---|" + "---|" * (len(adlar) + 1)]
        for k in ks:
            o.append(f"| {etiket(k)} | " + " | ".join(yaz(oran(g[ad][k])) for ad in adlar) + f" | {len(g[adlar[-1]][k])} |")
        return o

    num = lambda k: tuple((0, int(s)) if str(s).isdigit() else (1, str(s)) for s in (k if isinstance(k, tuple) else (k,)))
    L.append("## 1. Genel")
    L += tablo("Başarı", lambda r: "asıl ölçü (eşik 50/100/200)" if asil(r) else "kontrol (eşik 500)", filtre=lambda r: True)
    for alan, ad in (("disconnect", "Kopma oranı"), ("timeout", "Zaman aşımı oranı")):
        o = [f"\n### {ad} (asıl ölçü)\n", "| | " + " | ".join(adlar) + " |", "|---|" + "---|" * len(adlar)]
        for etk, f in (("tümü", asil), ("ground yok", lambda r: asil(r) and P(r)[2] == "yok"), ("ground var", lambda r: asil(r) and P(r)[2] == "var"),
                       ("ground var + 5 drone", lambda r: asil(r) and P(r)[2] == "var" and P(r)[4] == "5"),
                       ("ground var + 5 drone + eşik 50", lambda r: P(r)[2] == "var" and P(r)[4] == "5" and P(r)[3] == "50")):
            o.append(f"| {etk} | " + " | ".join(yaz(oran([r for r in son[x] if f(r)], alan)) for x in adlar) + " |")
        L += o
    L.append("\n## 2. Tek etkenler (asıl ölçü)")
    L += tablo("Ground", lambda r: P(r)[2], etiket=lambda k: AD[k])
    L += tablo("Eşik", lambda r: P(r)[3], sirala=num)
    L += tablo("Drone sayısı", lambda r: P(r)[4], sirala=num)
    L += tablo("Hedef sayısı", lambda r: P(r)[5], sirala=num)
    L += tablo("Ziyaret türü", lambda r: P(r)[1], etiket=lambda k: AD[k])
    L += tablo("Duvar", lambda r: P(r)[0].split("_")[0], etiket=lambda k: {"duvarli": "duvarlı", "duvarsiz": "duvarsız"}[k])
    L += tablo("Yavaş bölge", lambda r: P(r)[0].split("_")[1], etiket=lambda k: {"ruzgarli": "yavaş bölgeli", "ruzgarsiz": "yavaş bölgesiz"}[k])
    L += tablo("Dört ortam", lambda r: P(r)[0], etiket=lambda k: AD[k])
    L += ["", "> **Uyarı (ortam tabloları):** 26 koşulluk kümede her hücre tek bir ortam ve ziyaret türüyle eşleşmiştir. "
          "En zor hücreler (ground var + 5 drone + dar eşik) *duvarlı + yavaş bölgesiz* ve *duvarsız + yavaş bölgeli* ortamlara düşer; "
          "bu ortamların düşük görünmesi ortamdan değil, hücrelerin zorluğundandır. Ortam etkisinin temiz ölçümü 576 koşullu testten gelir."]
    L.append("\n## 3. İkili ve üçlü kırılımlar (asıl ölçü)")
    L += tablo("Ground × drone", lambda r: (P(r)[2], P(r)[4]), sirala=num, etiket=lambda k: f"{AD[k[0]]}, {k[1]} drone")
    L += tablo("Ground × eşik", lambda r: (P(r)[2], P(r)[3]), sirala=num, etiket=lambda k: f"{AD[k[0]]}, eşik {k[1]}")
    L += tablo("Ground × ziyaret", lambda r: (P(r)[2], P(r)[1]), etiket=lambda k: f"{AD[k[0]]}, {AD[k[1]]}")
    L += tablo("Drone × hedef", lambda r: (P(r)[4], P(r)[5]), sirala=num, etiket=lambda k: f"{k[0]} drone, {k[1]} hedef")
    L += tablo("Ground × eşik × drone", lambda r: (P(r)[2], P(r)[3], P(r)[4]), sirala=num,
               etiket=lambda k: f"{AD[k[0]]}, eşik {k[1]}, {k[2]} drone")
    L.append("\n## 4. Koşul koşul (26 koşulun hepsi)\n")
    L += ["| Ground | Eşik | Drone | Hedef | Ziyaret | Ortam | " + " | ".join(adlar) + " | Fark (son − ilk) |", "|---|---|---|---|---|---|" + "---|" * (len(adlar) + 1)]
    conds = sorted({r["cond"] for r in son[adlar[-1]]}, key=lambda c: (c.split("|")[2], int(c.split("|")[3]), int(c.split("|")[4]), int(c.split("|")[5])))
    say = {ad: 0 for ad in adlar}
    for c in conds:
        p = c.split("|"); v = [oran([r for r in son[ad] if r["cond"] == c]) for ad in adlar]
        for ad, x in zip(adlar, v):
            say[ad] += int(x is not None and x >= 80 and p[3] != "500")
        fark = "—" if v[0] is None or v[-1] is None else f"{v[-1] - v[0]:+.0f}"
        L.append(f"| {p[2]} | {p[3]} | {p[4]} | {p[5]} | {p[1]} | {AD[p[0]]} | " + " | ".join(yaz(x) for x in v) + f" | {fark} |")
    L += ["", "**%80 ve üstü koşul sayısı (asıl ölçü, 24 koşul):** " + "; ".join(f"{ad}: {say[ad]}" for ad in adlar)]
    L.append("\n## 5. Eğitim boyunca doğrulama eğrisi (asıl ölçü, her nokta 240 deneme)\n")
    L += ["| Bölüm | " + " | ".join(adlar) + " |", "|---|" + "---|" * len(adlar)]
    for e in sorted(set().union(*[set(d) for _, d, _ in K])):
        v = [yaz(oran([r for r in d.get(e, []) if asil(r)])) for _, d, _ in K]
        L.append(f"| {e} | " + " | ".join(v) + " |")
    open(a.out, "w").write("\n".join(L) + "\n")
    print("yazildi", a.out, len(L), "satir")


if __name__ == "__main__":
    main()
