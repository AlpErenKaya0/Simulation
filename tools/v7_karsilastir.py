"""On kayitli karsilastirma (docs/ON_KAYIT_v7_pilot.md): iki kolun son uc ORTAK dogrulamasi, esli fark,
harita kumeli bootstrap. Yalniz val.csv okur.
    .venv/bin/python tools/v7_karsilastir.py --ref v7_ref_s1 --pkt v7_pkt_s1
"""
import argparse, collections as C, csv, random

def load(run):
    rows = list(csv.DictReader(open(f"runs/{run}/val.csv")))
    for r in rows:
        r["episode"] = int(r["episode"]); r["world_index"] = int(r["world_index"])
        for k in ("success", "disconnect", "timeout", "decision_changes"): r[k] = int(float(r[k]))
        _, r["visit"], r["ground"], r["thr"], r["uavs"], r["goals"] = r["cond"].split("|")
    return rows

def pct(rows, key="success"):
    return 100.0 * sum(r[key] for r in rows) / len(rows) if rows else float("nan")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ref", required=True); ap.add_argument("--pkt", required=True)
    ap.add_argument("--son", type=int, default=3); a = ap.parse_args()
    R, P = load(a.ref), load(a.pkt)
    eps = sorted({r["episode"] for r in R} & {r["episode"] for r in P})
    print("Ortak dogrulama noktalari:", eps)
    print("\n| Bolum | ref ana | pkt ana | fark |\n|---|---|---|---|")
    for e in eps:
        x = pct([r for r in R if r["episode"] == e and r["thr"] != "500"]); y = pct([r for r in P if r["episode"] == e and r["thr"] != "500"])
        print(f"| {e} | {x:.1f} | {y:.1f} | {y - x:+.1f} |")
    last = eps[-a.son:]
    R3 = [r for r in R if r["episode"] in last]; P3 = [r for r in P if r["episode"] in last]
    print(f"\nSon {len(last)} ortak olcum: {last}")
    groups = [("Ana olcut (esik 50/100/200)", lambda r: r["thr"] != "500"), ("Kontrol (esik 500)", lambda r: r["thr"] == "500"),
              ("Ground yok", lambda r: r["thr"] != "500" and r["ground"] == "yok"), ("Ground var", lambda r: r["thr"] != "500" and r["ground"] == "var"),
              ("2-3 drone", lambda r: r["thr"] != "500" and r["uavs"] in ("2", "3")), ("5 drone", lambda r: r["thr"] != "500" and r["uavs"] == "5")]
    groups += [(f"Ground var + 5 drone + esik {t}", (lambda t: lambda r: r["ground"] == "var" and r["uavs"] == "5" and r["thr"] == t)(t)) for t in ("50", "100", "200")]
    groups += [(f"Ground yok + 5 drone + esik 50", lambda r: r["ground"] == "yok" and r["uavs"] == "5" and r["thr"] == "50")]
    rng = random.Random(0); maps = sorted({r["world_index"] for r in R3})
    print("\n| Grup | n | ref basari | pkt basari | fark | %95 aralik (harita kumeli) | ref kopma/sure | pkt kopma/sure |\n|---|---|---|---|---|---|---|---|")
    for name, f in groups:
        x = [r for r in R3 if f(r)]; y = [r for r in P3 if f(r)]
        if not x: continue
        bym = lambda rows: {m: [r for r in rows if r["world_index"] == m] for m in maps}
        xm, ym = bym(x), bym(y); ds = []
        for _ in range(2000):
            pick = [rng.choice(maps) for _ in maps]
            xs = [r for m in pick for r in xm[m]]; ys = [r for m in pick for r in ym[m]]
            ds.append(pct(ys) - pct(xs))
        ds.sort()
        print(f"| {name} | {len(x)} | {pct(x):.1f} | {pct(y):.1f} | {pct(y) - pct(x):+.1f} | {ds[49]:+.1f} .. {ds[1949]:+.1f} | "
              f"{pct(x, 'disconnect'):.0f}/{pct(x, 'timeout'):.0f} | {pct(y, 'disconnect'):.0f}/{pct(y, 'timeout'):.0f} |")
    ch = lambda rows: sum(r["decision_changes"] for r in rows if r["uavs"] == "5") / max(1, sum(1 for r in rows if r["uavs"] == "5"))
    print(f"\n5 drone'lu bolum basina karar degisimi: ref {ch(R3):.0f}, pkt {ch(P3):.0f}")

if __name__ == "__main__":
    main()
