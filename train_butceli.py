"""D34: 40 saatlik sure butceli egitim (38 sa egitim + 2 sa bench testi).

    python train_butceli.py                      # runs/v4_40saat, asama A = mufredat_v3/latest.pt
    python train_butceli.py --name X --train-hours 0.1 --eval-hours 0.05   # duman testi
Ayni komut kaldigi yerden devam eder. Ayrintilar: experiments/butceli.py, docs/EGITIM_SOYAGACI.md.
"""
import argparse

from experiments.butceli import BudgetConfig, run

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="v4_40saat")
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--init-from", default="runs/mufredat_v3/model/latest.pt")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--train-hours", type=float, default=38.0)
    ap.add_argument("--eval-hours", type=float, default=2.0)
    ap.add_argument("--sweep-episodes", type=int, default=4)
    ap.add_argument("--max-rounds", type=int, default=0)
    a = ap.parse_args()
    run(BudgetConfig(name=a.name, init_from=a.init_from, workers=a.workers, train_hours=a.train_hours,
                     eval_hours=a.eval_hours, sweep_episodes=a.sweep_episodes, max_rounds=a.max_rounds),
        runs_dir=a.runs_dir)
