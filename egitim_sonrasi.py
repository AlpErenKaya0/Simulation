"""
Egitim sonrasi kosusu: damitma + 768 kosul x 30 tur (tek model, e=0.05, ayni dunyalar).

    python egitim_sonrasi.py            # 3 tohum bitene kadar bekler, sonra kendiliginden baslar

Simdiden baslatilabilir: train.py calistigi ve ana_s0/s1/s2 25/25 bitmedigi
surece 10 dakikada bir kontrol edip bekler. Ctrl+C guvenlidir; ayni komut kaldigi
yerden devam eder. Ciktilar: egitimbitimikosusu/
"""

from __future__ import annotations

import argparse
import os

from experiments.sonrasi import run


def main() -> None:
    ap = argparse.ArgumentParser(description="Damitma + 768 kosul x 30 tur")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--poll-minutes", type=int, default=10)
    a = ap.parse_args()
    run(os.path.dirname(os.path.abspath(__file__)), a.workers, wait_poll=60 * a.poll_minutes)


if __name__ == "__main__":
    main()
