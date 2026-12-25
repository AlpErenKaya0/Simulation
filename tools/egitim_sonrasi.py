"""D60: egitim biter bitmez calisir. (1) her koldan dogrulamada en iyi 3 model, (2) bunlar `ana` (576 kosul)
kumesinde AYRI secim haritalarinda olculur, tek model secilir, (3) secilen model hic kullanilmamis TEST
haritalarinda bir kez kosar. Test sonucu secimde kullanilmaz.
  .venv/bin/python tools/egitim_sonrasi.py --runs a,b --out sonuclar/x --minutes 120
"""
import argparse, collections as C, csv, json, os, subprocess, sys
SECIM_MASTER, TEST_MASTER = 71003, 71004
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--minutes", type=float, default=120); ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--rounds", type=int, default=3); ap.add_argument("--workers", type=int, default=9)
    ap.add_argument("--set", default="ana"); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True); py = sys.executable; res = {}
    for r in a.runs.split(","):
        d = C.defaultdict(list)
        for x in csv.DictReader(open(f"runs/{r}/val.csv")):
            if x["cond"].split("|")[3] != "500": d[int(x["episode"])].append(int(x["success"]))
        for e in sorted(d, key=lambda e: -sum(d[e]) / len(d[e]))[:a.top]:
            m = f"runs/{r}/model/val_{e:07d}.pt"; o = f"{a.out}/secim/{r}_{e}"
            subprocess.run([py, "tools/tablo_kosusu.py", "--model", m, "--set", a.set, "--rounds", str(a.rounds), "--split", "val",
                            "--master", str(SECIM_MASTER), "--eps", "0.0", "--workers", str(a.workers), "--out", o], check=True)
            s = [int(x["success"]) for x in csv.DictReader(open(o + "/tablo.csv")) if x["cond"].split("|")[3] != "500"]
            res[m] = sum(s) / len(s); print(m, round(100 * res[m], 1), flush=True)
    best = max(res, key=res.get)
    json.dump({"adaylar": res, "secilen": best, "secim_master": SECIM_MASTER, "test_master": TEST_MASTER},
              open(a.out + "/secim.json", "w"), indent=1)
    subprocess.run([py, "tools/tablo_kosusu.py", "--model", best, "--set", a.set, "--minutes", str(a.minutes), "--split", "bench",
                    "--master", str(TEST_MASTER), "--eps", "0.05", "--workers", str(a.workers), "--out", a.out + "/test"], check=True)
if __name__ == "__main__":
    main()
