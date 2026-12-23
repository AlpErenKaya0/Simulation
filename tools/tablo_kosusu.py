"""Tablo kosusu: egitilmis modeli e = 0.05 ile, gorulmemis `bench` haritalarinda, sure dolana kadar kosturur.
Her tur = her kosuldan bir bolum (harita no = tur no). Cikti: <out>/tablo.csv ve <out>/tablo.md.

  .venv/bin/python tools/tablo_kosusu.py --model runs/X/model/val_0045000.pt --set kucuk --minutes 10 --out sonuclar/tablo_pilot
"""
import argparse, collections as C, csv, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, '.')
FIELDS = ["tur", "cond", "end", "success", "disconnect", "timeout", "steps", "max_steps", "visited", "coverage",
          "time_used", "reward_total", "decision_changes", "recoveries", "r_recover"]
_L = {}

def one(args):
    model, ck, i, eps = args
    from algorithms.model import DroneDQNAlgorithm
    from algorithms.reinforcementagent import load_checkpoint
    from experiments.conditions import Condition
    from experiments.episode import make_engine, run_episode
    from experiments.timeout import HARD_CAP
    from simulation_core.worlds import build_world
    if model not in _L:
        _L[model] = load_checkpoint(model, with_optimizer=False)[0]
    learner = _L[model]
    cond = Condition.from_key(ck)
    alg = DroneDQNAlgorithm(learner=learner, training=False, epsilon=eps, seed=1000 + i,
                            replay_capacity=10 ** 7, warmup=10 ** 12)
    r = run_episode(make_engine(cond), alg, build_world("bench", i, 2026), cond, hard_cap=HARD_CAP,
                    reward_cfg=learner.cfg).row
    le = alg.last_episode or {}
    out = {k: r[k] for k in FIELDS if k in r}
    out.update(tur=i, cond=ck, recoveries=int(le.get("recoveries", 0)), r_recover=float(le.get("r_recover", 0.0)))
    return out

def table(rows, title, key):
    d = C.defaultdict(list)
    for r in rows:
        d[key(r)].append(r)
    srt = lambda x: tuple((0, int(s)) if str(s).isdigit() else (1, str(s)) for s in (x if isinstance(x, tuple) else (x,)))
    L = [f"\n### {title}\n", "| | Deneme | Kopmadan tamamlanan | Başarı % | Kopma % | Zaman aşımı % | Kapsama % | Süre kullanımı (başarılı) | Ödül ort. |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k in sorted(d, key=srt):
        rs = d[k]; n = len(rs); s = sum(int(r["success"]) for r in rs); ok = [r for r in rs if int(r["success"])]
        L.append(f"| {' / '.join(k) if isinstance(k, tuple) else k} | {n} | {s} | {100 * s / n:.1f} | "
                 f"{100 * np.mean([int(r['disconnect']) for r in rs]):.1f} | {100 * np.mean([int(r['timeout']) for r in rs]):.1f} | "
                 f"{100 * np.mean([float(r['coverage']) for r in rs]):.1f} | "
                 f"{(np.mean([float(r['time_used']) for r in ok]) if ok else float('nan')):.2f} | {np.mean([float(r['reward_total']) for r in rs]):.2f} |")
    return L

def report(rows, head):
    P = lambda r: r["cond"].split("|")
    L = [head]
    L += table(rows, "Genel", lambda r: "tümü")
    L += table(rows, "Asıl ölçü (eşik 50 / 100 / 200) ve kontrol (eşik 500)",
               lambda r: "kontrol (500)" if P(r)[3] == "500" else "asıl (50/100/200)")
    for i, t in enumerate(["Ortam", "Ziyaret", "Ground", "Eşik", "Drone", "Hedef"]):
        L += table(rows, t, lambda r, i=i: P(r)[i])
    L += table(rows, "Ground × eşik × drone", lambda r: (P(r)[2], P(r)[3], P(r)[4]))
    per = C.defaultdict(list)
    for r in rows:
        per[r["cond"]].append(int(r["success"]))
    m = {c: np.mean(v) for c, v in per.items()}
    L += ["\n### Koşul bazında dağılım\n", f"- Koşul sayısı: {len(m)}",
          f"- Başarı ≥ %90: {sum(v >= .9 for v in m.values())}; %80–90: {sum(.8 <= v < .9 for v in m.values())}; "
          f"%50–80: {sum(.5 <= v < .8 for v in m.values())}; < %50: {sum(v < .5 for v in m.values())}; %0: {sum(v == 0 for v in m.values())}"]
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--set", default="kucuk")
    ap.add_argument("--minutes", type=float, default=10); ap.add_argument("--eps", type=float, default=0.05)
    ap.add_argument("--workers", type=int, default=10); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from experiments.pilot import CONDITION_SETS
    conds = list(CONDITION_SETS[a.set]); os.makedirs(a.out, exist_ok=True)
    rows, t0, tur = [], time.time(), 0
    with ProcessPoolExecutor(a.workers) as ex, open(os.path.join(a.out, "tablo.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader()
        while time.time() - t0 < 60 * a.minutes:
            got = list(ex.map(one, [(a.model, c, tur, a.eps) for c in conds], chunksize=4))
            w.writerows(got); f.flush(); rows += got; tur += 1
            print(f"tur {tur}: {len(rows)} bolum, {(time.time() - t0) / 60:.1f} dk, basari %{100 * np.mean([int(r['success']) for r in rows]):.1f}", flush=True)
    head = (f"# Tablo koşusu\n\n- Model: `{a.model}`\n- Koşul kümesi: `{a.set}` ({len(conds)} koşul), harita: `bench` (eğitimde ve doğrulamada görülmedi), "
            f"ε = {a.eps}\n- Süre: {(time.time() - t0) / 60:.1f} dk, tur: {tur} (koşul başına {tur} harita), toplam deneme: {len(rows)}\n"
            f"- Başarı = bütün hedefler bağlantı kopmadan ve süre dolmadan ziyaret edildi. Süre kullanımı = adım / zaman sınırı.\n")
    open(os.path.join(a.out, "tablo.md"), "w").write(report(rows, head))
    print("bitti", a.out)
