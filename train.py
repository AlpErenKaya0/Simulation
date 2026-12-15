"""
Iterasyonlu DQN egitimi (GUI'siz). Proje kokunden calistir:

    python train.py --name ana_s0 --seed 0         # yeni kosu ya da kaldigi yerden devam
    python train.py --name ana_s1 --seed 1         # ayni deney, baska tohum (D21)
    python train.py --name ana_s0 --workers 8      # isci sayisi (bu calisma icin)
    python train.py --name deneme --iteration-hours 0.1 --iterations-total 3 \
                    --envs duvarsiz_ruzgarsiz --thresholds 200 --uavs 2 3 --goals 1 3

Ilk calistirmada butce (kosul basina adim, global guncelleme) bir kez olculur
ve config.json'a yazilir; --budget-scale / --global-updates verilirse
olcum yapilmaz. Egitim bundan sonra sureden bagimsiz ve tekrarlanabilirdir.

Her calisma en fazla --iterations-per-run (varsayilan 10) iterasyon yapar ve
durur; ayni komut bir sonraki iterasyondan devam eder. Ctrl+C guvenlidir.

Devam ederken deney tanimi (izgara, ajan yapilandirmasi, butce) ilk calismada
runs/<isim>/config.json'a yazilan degerlerdir; komut satirindaki izgara/butce
secenekleri yalnizca YENI kosu olustururken kullanilir.

Ciktilar: runs/<isim>/
    config.json, state.json, train.log, ilerleme.parquet
    global/latest.pt, global/model_iter_XXXX.pt
    iter_XXXX/plan.json, global.json, ozet.md
    iter_XXXX/<ortam>/ziyaret_<tek|coklu>/ground_<yok|var>/esik_<T>/drone_<N>/hedef_<M>/
        episodes.parquet  decisions.parquet  transitions.npz  [trajectories.npz]
"""

from __future__ import annotations

import argparse
import os
from dataclasses import asdict, fields

from algorithms.reinforcementagent import AgentConfig
from experiments.conditions import add_grid_arguments
from experiments.training import DEFAULT_MAX_STEPS, TrainerConfig, train


def main() -> None:
    ap = argparse.ArgumentParser(description="Iterasyonlu global DQN egitimi")
    ap.add_argument("--name", required=True, help="kosu adi (runs/<isim>)")
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    ap.add_argument("--iterations-per-run", type=int, default=25)
    ap.add_argument("--iterations-total", type=int, default=25)
    ap.add_argument("--episodes-per-condition", type=int, default=TrainerConfig.episodes_per_condition,
                    help="D26: her kosul her iterasyonda bu kadar bolum, ayni dunyalarda (0: eski adim butcesi)")
    ap.add_argument("--iteration-hours", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=0, help="egitim tohumu (ag, kesif, ornekleme)")
    ap.add_argument("--master-seed", type=int, default=2026, help="dunya tohumu")
    ap.add_argument("--max-steps", type=int, default=DEFAULT_MAX_STEPS,
                    help="guvenlik tavani; bolum siniri bolume ozgudur (experiments/timeout.py)")
    ap.add_argument("--budget-scale", type=float, default=0.0,
                    help="kosul butcesi = bu x kosulun tipik bolum siniri; 0: kalibrasyonla")
    ap.add_argument("--global-updates", type=int, default=0, help="0: kalibrasyonla")
    ap.add_argument("--hidden", type=int, default=AgentConfig.hidden)
    ap.add_argument("--enc-layers", type=int, default=AgentConfig.enc_layers)
    ap.add_argument("--head-layers", type=int, default=AgentConfig.head_layers)
    ap.add_argument("--switch-steps", type=float, default=AgentConfig.switch_steps,
                    help="bir karar degisikliginin maliyeti, adim cinsinden (D24)")
    add_grid_arguments(ap)
    a = ap.parse_args()

    agent = AgentConfig(hidden=a.hidden, enc_layers=a.enc_layers, head_layers=a.head_layers,
                        switch_steps=a.switch_steps)
    tcfg = TrainerConfig(
        name=a.name, seed=a.seed, master_seed=a.master_seed, envs=a.envs, visits=a.visits,
        grounds=a.grounds, thresholds=a.thresholds,
        uavs=a.uavs, goals=a.goals, iterations_total=a.iterations_total,
        iterations_per_run=a.iterations_per_run, workers=a.workers, max_steps=a.max_steps,
        iteration_hours=a.iteration_hours, budget_scale=a.budget_scale,
        global_updates=a.global_updates, agent=agent.to_dict(),
        episodes_per_condition=a.episodes_per_condition,
    )
    train(tcfg, a.runs_dir)


if __name__ == "__main__":
    main()
