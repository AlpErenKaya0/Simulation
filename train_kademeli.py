"""D35: kosul kosul sabit butceli egitim (240 bolum, %35-%80 arasina +2x ek egitim), once 10 drone
haric 960 kosul, sonra 10 droneli 320 kosul; ardindan bench testi (ana_final.pt ve final.pt).

    python train_kademeli.py --init-from <model.pt>
    python train_kademeli.py --name duman --budget 16 --window 8 --limit 3 --eval-passes 1   # duman testi
Ayni komut kaldigi yerden devam eder. Ayrintilar: experiments/kademeli.py, docs/EGITIM_SOYAGACI.md.
"""
import argparse

from experiments.kademeli import StageConfig, run

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="v5_kademeli")
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--init-from", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--budget", type=int, default=240)
    ap.add_argument("--window", type=int, default=50)
    ap.add_argument("--eval-passes", type=int, default=10)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    run(StageConfig(name=a.name, init_from=a.init_from, workers=a.workers, budget=a.budget, window=a.window,
                    eval_passes=a.eval_passes, limit=a.limit), runs_dir=a.runs_dir)
