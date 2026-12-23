"""
Mufredatli cevrimici egitim (D32). Proje kokunden:

    python train_mufredat.py --name mufredat_v3          # yeni kosu ya da kaldigi yerden devam

Tek model; her kosul %80'e (son 50 bolum) ulasana kadar, sonra bir sonraki.
Ayrintilar: experiments/mufredat.py. Ctrl+C guvenli. Mac uyumaz (caffeinate), kapak acik kalmali.
"""

from __future__ import annotations

import argparse

from experiments.mufredat import CurriculumConfig, run


def main() -> None:
    ap = argparse.ArgumentParser(description="Mufredatli cevrimici DQN egitimi")
    ap.add_argument("--name", default="mufredat_v3")
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--epsilon", type=float, default=0.05)
    ap.add_argument("--target", type=float, default=0.80)
    ap.add_argument("--window", type=int, default=50)
    ap.add_argument("--cap", type=int, default=3000)
    ap.add_argument("--max-minutes", type=float, default=30.0)
    a = ap.parse_args()
    run(CurriculumConfig(name=a.name, workers=a.workers, epsilon=a.epsilon, target=a.target,
                         window=a.window, cap=a.cap, max_minutes=a.max_minutes), a.runs_dir)


if __name__ == "__main__":
    main()
