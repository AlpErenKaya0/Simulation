"""Pilot kosularinin durumunu terminalde gosterir.

    .venv/bin/python tools/durum.py              # tum pilot kosulari, son 8 dogrulama
    .venv/bin/python tools/durum.py pilot_v6b    # tek kosu
    .venv/bin/python tools/durum.py -n 30        # son 30 dogrulama
"""
import argparse
import csv
import glob
import os
import subprocess
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "runs")


def show(name: str, last: int) -> None:
    root = os.path.join(ROOT, name)
    val = os.path.join(root, "val.csv")
    if not os.path.exists(val):
        return
    alive = subprocess.run(["pgrep", "-f", f"train_pilot.py --name {name} "], capture_output=True).stdout.strip()
    log = open(os.path.join(root, "egitim.log"), encoding="utf-8").read().splitlines()
    done = any("Bitti" in line for line in log[-3:])
    print(f"\n=== {name}  [{'KOSUYOR' if alive else ('BITTI' if done else 'DURDU')}]")
    prog = [line for line in log if " sa, bolum " in line]
    if prog:
        print("   " + prog[-1].split("]", 1)[1].strip())
    by = defaultdict(list)
    for r in csv.DictReader(open(val, encoding="utf-8")):
        by[int(r["episode"])].append(r)
    conds = sorted({r["cond"] for rows in by.values() for r in rows})
    # egitim basarisi: her dogrulamadan onceki 600 egitim bolumu (kesif acik, mufredat menziliyle)
    train = []
    tp = os.path.join(root, "bolumler.csv")
    if os.path.exists(tp):
        trows = list(csv.DictReader(open(tp, encoding="utf-8")))
        train = [(int(r["episode"]), float(r["success"])) for r in trows]
        reach_rows = [(int(r["episode"]), float(r["reach"])) for r in trows if r.get("reach")]
    else:
        reach_rows = []
    if os.path.exists(os.path.join(root, "durum.json")):
        import json as _j
        lv = _j.load(open(os.path.join(root, "durum.json"), encoding="utf-8")).get("reach")
        if lv:
            print("   kosul menzilleri: " + " , ".join(f"{k.split('|', 1)[1]}={v:.2f}" for k, v in sorted(lv.items())))
    cfg = {}
    try:
        import json
        cfg = json.load(open(os.path.join(root, "config.json"), encoding="utf-8"))
    except Exception:
        pass
    rs, share, total = cfg.get("reach_start", 1.0), cfg.get("reach_share", 0.5), cfg.get("episodes", 1)

    def reach(ep):
        return min(1.0, rs + (1.0 - rs) * ep / max(1.0, share * total))

    print("   EGITIM = o anki menzille, kesif acik   |   DOGRULAMA = tam menzil, gorulmemis harita, kesif yok")
    print(f"   {'bolum':>6} {'menzil':>6} {'EGITIM':>7} | {'DOGRUL.':>7} {'kopma':>6} {'zaman':>6} {'durma':>6}   kosul basina dogrulama basarisi %")
    for ep in sorted(by)[-last:]:
        rows = by[ep]
        tr = [s for e, s in train if ep - 600 <= e < ep]
        tr_s = f"{100 * sum(tr) / len(tr):6.1f}%" if tr else "     - "
        rr = [x for e, x in reach_rows if ep - 600 <= e < ep]
        pre = f"{(sum(rr) / len(rr)) if rr else reach(ep):>6.2f} {tr_s} |"
        f = lambda k: 100 * sum(float(r[k]) for r in rows) / len(rows)
        steps = max(1, sum(int(r["steps"]) for r in rows))
        stall = 100 * sum(int(r["stall_steps"]) for r in rows) / steps
        per = " ".join(f"{100 * sum(float(r['success']) for r in rows if r['cond'] == c) / max(1, sum(r['cond'] == c for r in rows)):3.0f}"
                       for c in conds)
        print(f"   {ep:>6} {pre} {f('success'):>6.1f}% {f('disconnect'):>5.0f}% {f('timeout'):>5.0f}% {stall:>5.0f}%   {per}")
    print("   kosullar (soldan saga): " + " , ".join(c.split("|", 1)[1] + "@" + c.split("|")[0][:9] for c in conds))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("-n", type=int, default=8)
    a = ap.parse_args()
    names = a.names or sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ROOT, "*", "val.csv")))
    for n in names:
        show(n, a.n)
