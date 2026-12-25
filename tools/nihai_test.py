"""Egitim sonrasi nihai test: gorulmemis dunyalarda, toplam sure butcesiyle (varsayilan 8 saat).

Her kol (kosu) icin AYRI ayri:
  1. On eleme : kolun butcesinin ikinci yarisindaki kayitlardan, izleme dogrulamasinda (asil olcu: esik 50/100/200)
                en iyi `--aday` tanesi.
  2. Secim    : adaylar SECIM haritalarinda (ana 576 kosul, e = test ile ayni) olculur, kol basina TEK model secilir.
  3. Test     : secilen model hic kullanilmamis TEST haritalarinda bir kez kosar. Test sonucu secimde kullanilmaz.
Kalan sure kollar arasinda esit bolunur. Secim kurali, tohumlar ve kullanilan modeller `secim.json`a yazilir.

Muhurlu tohumlar (72003 secim, 72004 test) yalniz `--nihai` ile acilir; her acilis `runs/muhur_defteri.csv`ye
yazilir ve test tohumu daha once acildiysa `--tekrar-onay` olmadan calismaz ("test bir kez").
`--nihai` yoksa gelistirme tohumlari (71003 / 71004) kullanilir: prova ve ara kiyas icin.

  .venv/bin/python tools/nihai_test.py --runs v8_s1 --out sonuclar/nihai --saat 8 --nihai
  .venv/bin/python tools/nihai_test.py --runs v7_ref_s1,v7_egt_s1 --out sonuclar/v7_gelistirme --saat 2
"""
import argparse, collections as C, csv, json, os, subprocess, sys, time

GELISTIRME = (71003, 71004)
NIHAI = (72003, 72004)
DEFTER = "runs/muhur_defteri.csv"


def adaylar(run, n):
    """Butcenin ikinci yarisindaki kayitlar icinde izleme dogrulamasinda (esik 500 haric) en iyi n tanesi."""
    d = C.defaultdict(list)
    for x in csv.DictReader(open(f"runs/{run}/val.csv")):
        if x["cond"].split("|")[3] != "500":
            d[int(x["episode"])].append(int(x["success"]))
    var = [e for e in d if os.path.isfile(f"runs/{run}/model/val_{e:07d}.pt")]
    if not var:
        sys.exit(f"{run}: kayitli model yok")
    gec = [e for e in var if e >= max(var) / 2] or var
    return [(e, sum(d[e]) / len(d[e])) for e in sorted(gec, key=lambda e: (-sum(d[e]) / len(d[e]), -e))[:n]]


def tablo(model, out, split, master, eps, a, **sure):
    cmd = [sys.executable, "tools/tablo_kosusu.py", "--model", model, "--set", a.set, "--split", split,
           "--master", str(master), "--eps", str(eps), "--workers", str(a.workers), "--out", out]
    for k, v in sure.items():
        cmd += [f"--{k}", str(v)]
    subprocess.run(cmd, check=True)
    s = [int(x["success"]) for x in csv.DictReader(open(out + "/tablo.csv")) if x["cond"].split("|")[3] != "500"]
    return sum(s) / max(len(s), 1), len(s)


def muhur(a, test_master):
    eski = list(csv.DictReader(open(DEFTER))) if os.path.isfile(DEFTER) else []
    if any(int(x["test_tohumu"]) == test_master for x in eski) and not a.tekrar_onay:
        sys.exit(f"Test tohumu {test_master} daha once acilmis ({DEFTER}). Test bir kez kosar; bilerek tekrar icin --tekrar-onay.")
    yeni = not os.path.isfile(DEFTER)
    with open(DEFTER, "a", newline="") as f:
        w = csv.writer(f)
        if yeni:
            w.writerow(["zaman", "kosular", "cikti", "secim_tohumu", "test_tohumu"])
        w.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), a.runs, a.out, NIHAI[0], test_master])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--saat", type=float, default=8.0)          # secim + test, hepsi dahil
    ap.add_argument("--aday", type=int, default=4); ap.add_argument("--secim-tur", type=int, default=2)
    ap.add_argument("--test-tur", type=int, default=0)           # > 0: test sure yerine sabit tur (kollar arasi esit deneme)
    ap.add_argument("--eps", type=float, default=0.05); ap.add_argument("--set", default="ana")
    ap.add_argument("--workers", type=int, default=9)
    ap.add_argument("--nihai", action="store_true"); ap.add_argument("--tekrar-onay", action="store_true")
    a = ap.parse_args()
    runs = a.runs.split(",")
    secim_m, test_m = NIHAI if a.nihai else GELISTIRME
    if os.path.exists(a.out + "/secim.json"):
        sys.exit(f"{a.out} dolu: eski sonucun ustune yazilmaz, baska bir cikti klasoru verin.")
    if a.nihai:
        muhur(a, test_m)
    os.makedirs(a.out, exist_ok=True)
    t0, kayit = time.time(), {"secim_tohumu": secim_m, "test_tohumu": test_m, "eps": a.eps, "kume": a.set,
                              "nihai": bool(a.nihai), "kural": f"ikinci yaridaki kayitlardan izlemede en iyi {a.aday}; "
                              f"secim haritalarinda {a.secim_tur} tur, esik 50/100/200 basarisi en yuksek olan", "kollar": {}}
    for r in runs:                                               # 1-2: on eleme + secim, kol basina
        sonuc = {}
        for e, izleme in adaylar(r, a.aday):
            m = f"runs/{r}/model/val_{e:07d}.pt"
            p, n = tablo(m, f"{a.out}/secim/{r}_{e}", "val", secim_m, a.eps, a, rounds=a.secim_tur)
            sonuc[m] = {"izleme": round(izleme, 4), "secim": round(p, 4), "deneme": n}
            print(f"SECIM {r} bolum {e}: izleme %{100 * izleme:.1f}, secim %{100 * p:.1f} ({n} deneme)", flush=True)
        kayit["kollar"][r] = {"adaylar": sonuc, "secilen": max(sonuc, key=lambda m: sonuc[m]["secim"])}
        json.dump(kayit, open(a.out + "/secim.json", "w"), indent=1, ensure_ascii=False)
    kalan = max(a.saat * 60 - (time.time() - t0) / 60, 1.0)      # 3: test, kalan sure esit paylasilir
    for r in runs:
        sure = {"rounds": a.test_tur} if a.test_tur > 0 else {"minutes": round(kalan / len(runs), 1)}
        p, n = tablo(kayit["kollar"][r]["secilen"], f"{a.out}/test/{r}", "bench", test_m, a.eps, a, **sure)
        kayit["kollar"][r]["test"] = {"basari_asil": round(p, 4), "deneme": n}
        json.dump(kayit, open(a.out + "/secim.json", "w"), indent=1, ensure_ascii=False)
        print(f"TEST {r}: asil olcu %{100 * p:.1f} ({n} deneme) -> {a.out}/test/{r}/tablo.md", flush=True)
    print(f"bitti: {(time.time() - t0) / 3600:.2f} saat")


if __name__ == "__main__":
    main()
