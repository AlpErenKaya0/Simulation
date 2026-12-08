"""
Bilimsel degerlendirme (benchmark) — mimari v2 (karar D17).

    python benchmark.py --run runs/ana_s0 runs/ana_s1 runs/ana_s2 --out results/bench_ana   # 3 tohum + tabanlar
    python benchmark.py --run runs/ana_s0 --model-iteration 40 --episodes 500 --out results/bench_it40
    python benchmark.py --out results/bench_tabanlar --algorithms greedy_distance connectivity_current
    python benchmark.py --run runs/ana_s0 --out results/x --envs duvarli_ruzgarli --visits coklu \
                        --grounds var --thresholds 200 --uavs 5 --goals 10

Tasarim
-------
* Kosullar: egitimle ayni izgara (ortam x ziyaret x ground x esik x drone x hedef).
* DQN: her egitim kosusu (tohum) ayri bir algoritma olarak degerlendirilir:
  dqn_s0, dqn_s1, ... (tohum config.json'dan). Tablolar tohumlari ayri ve
  ortalama +- standart sapma olarak verir.
* Dunyalar: "bench" bolumunden k = 0..N-1. Egitimde HIC kullanilmamis, ama tum
  kosul ve algoritmalar icin AYNI (ortak rastgele sayilar). Her kosul dunyanin
  on ekini kullanir (3 drone = ilk 3 drone, 10 hedef = ilk 10 hedef).
* Kanit: her satirda dunya ve yerlesim parmak izi (SHA-256), kod commit'i ve
  DQN icin model dosyasinin SHA-256'si bulunur. tablolar.py ayni bolum
  numarasinda tum hucrelerin ayni dunyayi kullandigini dogrular.
* DQN epsilon = 0 ile degerlendirilir; tabanlar deterministiktir.
* Kesinti: parca parca atomik yazilir; ayni komut kaldigi yerden devam eder.
  Cikti klasoru ilk calistirmada model ozeti ve protokolle kilitlenir.

Cikti:  <out>/<kosul klasoru>/<algoritma>/ep_*.parquet
        <out>/<kosul klasoru>/tablo.md        (kosulun kendi tablosu)
        kosul klasoru = <ortam>/ziyaret_<..>/ground_<..>/esik_<T>/drone_<N>/hedef_<M>
        <out>/tablolar/*.md, *.csv                                  (birlesik tablolar)
"""

from __future__ import annotations

import argparse
import glob
import os
import sys
import time
from concurrent.futures import FIRST_COMPLETED, wait
from typing import Dict, List, Optional

from experiments.conditions import Condition, add_grid_arguments, conditions_from_args
from experiments.storage import (
    code_version, environment_info, file_sha256, read_json, write_json, write_parquet,
)

BASELINES = ("greedy_distance", "connectivity_current")
_ALG: Dict = {}


def _init(nice: int) -> None:
    import signal

    import torch

    torch.set_num_threads(1)
    try:
        os.nice(nice)
    except OSError:
        pass
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _algorithm(algo: str, cfg: Dict):
    if algo in _ALG:
        return _ALG[algo]
    if algo.startswith("dqn"):
        from algorithms.model import DroneDQNAlgorithm
        from algorithms.reinforcementagent import load_checkpoint

        learner, _ = load_checkpoint(cfg["models"][algo]["model_path"], with_optimizer=False)
        alg = DroneDQNAlgorithm(learner=learner, training=False, epsilon=0.0)   # sinir: run_episode
    else:
        from simulation_core.registry import AlgorithmRegistry

        alg = AlgorithmRegistry().create(algo)
    _ALG[algo] = alg
    return alg


class _Decisions:
    def __init__(self) -> None:
        self.rows: List[Dict] = []
        self.ctx: Dict = {}

    def decision(self, row: Dict) -> None:
        self.rows.append({**self.ctx, **row})

    def transition(self, rec: Dict) -> None:
        pass


def run_chunk(cond_key: str, algo: str, start: int, stop: int, cfg: Dict, folder: str) -> Dict:
    from algorithms.reinforcementagent import AgentConfig
    from experiments.episode import make_engine, run_episode
    from simulation_core.worlds import build_world

    cond = Condition.from_key(cond_key)
    alg = _algorithm(algo, cfg)
    reward_cfg = AgentConfig.from_dict(cfg["agent"]) if cfg.get("agent") else AgentConfig()
    is_dqn = algo.startswith("dqn")
    dec = _Decisions() if is_dqn else None
    if dec is not None:
        alg.recorder = dec
    engine = make_engine(cond)
    rows = []
    t0 = time.perf_counter()
    for k in range(start, stop):
        world = build_world("bench", k, cfg["master_seed"])
        if dec is not None:
            dec.ctx = {"episode": k, "world_index": k}
        res = run_episode(engine, alg, world, cond, hard_cap=cfg["max_steps"], reward_cfg=reward_cfg,
                          extra={"algo": algo, "episode": k,
                                 "model_sha256": cfg["models"][algo]["model_sha256"] if is_dqn else "",
                                 "code_commit": cfg["code"].get("git_commit") or ""})
        rows.append(res.row)
    if dec is not None and dec.rows:
        write_parquet(os.path.join(folder, f"decisions_{start:07d}-{stop:07d}.parquet"), dec.rows, float32=True)
    write_parquet(os.path.join(folder, f"ep_{start:07d}-{stop:07d}.parquet"), rows)   # en son: tamamlandi isareti
    return {"cond": cond_key, "algo": algo, "n": stop - start, "seconds": time.perf_counter() - t0}


def done_episodes(folder: str) -> set:
    out = set()
    for p in glob.glob(os.path.join(folder, "ep_*.parquet")):
        a, b = os.path.basename(p)[3:-8].split("-")
        out.update(range(int(a), int(b)))
    return out


def main() -> None:
    from experiments.training import _Pool, _raise_interrupt

    ap = argparse.ArgumentParser(description="Ortak dunyali benchmark (mimari v2)")
    ap.add_argument("--run", nargs="+", default=[], help="egitim kosulari (runs/<isim> ...); her biri bir tohum")
    ap.add_argument("--model-iteration", type=int, default=None, help="varsayilan: son model (latest.pt)")
    # Varsayilan: DQN tohumlari + Greedy. Baglanti-korumali (connectivity_current) kullanici
    # karariyla (9 Aralik 2026) tablolara alinmiyor; istenirse --algorithms ile eklenebilir.
    ap.add_argument("--algorithms", nargs="+", default=["dqn", "greedy_distance"])
    ap.add_argument("--episodes", type=int, default=200, help="HER kosul ve algoritma icin bolum sayisi")
    ap.add_argument("--chunk", type=int, default=25)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    ap.add_argument("--master-seed", type=int, default=2026)
    ap.add_argument("--max-steps", type=int, default=None, help="guvenlik tavani (bolum siniri bolume ozgu)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tables-only", action="store_true")
    add_grid_arguments(ap)
    a = ap.parse_args()

    import signal

    signal.signal(signal.SIGTERM, _raise_interrupt)
    os.makedirs(a.out, exist_ok=True)
    lock_path = os.path.join(a.out, "benchmark.json")
    if a.tables_only:
        from tablolar import build_tables

        build_tables(a.out)
        return

    from experiments.training import DEFAULT_MAX_STEPS

    from experiments import timeout as T

    from algorithms.reinforcementagent import AgentConfig
    from experiments import conditions as CND
    from simulation_core import worlds as WLD

    code = code_version()
    cfg: Dict = {"master_seed": a.master_seed, "max_steps": a.max_steps or DEFAULT_MAX_STEPS,
                 "agent": AgentConfig().to_dict(), "episodes": a.episodes,
                 "task": {"revisit_visits": CND.REVISIT_VISITS, "revisit_cooldown": CND.REVISIT_COOLDOWN,
                          "ground_reach": CND.GROUND_REACH, "world_ground_reach": WLD.GROUND_REACH},
                 "code_lock": {"git_commit": code.get("git_commit"), "dirty_sha256": code.get("dirty_sha256")},
                 "timeout_rule": {"kappa": T.KAPPA, "margin": T.MARGIN, "hard_cap": a.max_steps or DEFAULT_MAX_STEPS},
                 "models": {}, "code": code, "environment": environment_info()}
    algorithms = [x for x in a.algorithms if x != "dqn"]
    if "dqn" in a.algorithms:
        if not a.run:
            sys.exit("dqn icin --run gerekli")
        from algorithms.reinforcementagent import load_checkpoint

        dqn_algos = []
        run_steps = set()
        for run in a.run:
            run_cfg = read_json(os.path.join(run, "config.json"))
            if run_cfg is None:
                sys.exit(f"Egitim kosusu bulunamadi: {run}")
            mp = (os.path.join(run, "global", f"model_iter_{a.model_iteration:04d}.pt")
                  if a.model_iteration is not None else os.path.join(run, "global", "latest.pt"))
            if not os.path.exists(mp):
                sys.exit(f"Model yok: {mp}")
            _, extra = load_checkpoint(mp, with_optimizer=False)
            name = f"dqn_s{int(run_cfg.get('seed', 0))}"
            if name in cfg["models"]:
                sys.exit(f"Ayni tohumlu iki kosu verildi: {name}")
            if dqn_algos and cfg["agent"] != run_cfg["agent"]:
                sys.exit("Kosularin ajan yapilandirmasi farkli; ayni benchmark'ta karsilastirilamaz.")
            cfg["agent"] = run_cfg["agent"]           # odul tanimi egitimdeki ile ayni
            run_steps.add(int(run_cfg["max_steps"]))
            cfg["models"][name] = {"model_path": os.path.abspath(mp), "model_sha256": file_sha256(mp),
                                   "model_iteration": extra.get("iteration"), "run": os.path.abspath(run),
                                   "seed": int(run_cfg.get("seed", 0))}
            dqn_algos.append(name)
        if len(run_steps) != 1:
            sys.exit(f"Kosularin adim siniri farkli: {sorted(run_steps)}")
        cfg["max_steps"] = a.max_steps or run_steps.pop()
        algorithms = sorted(dqn_algos) + algorithms

    old = read_json(lock_path)
    if old is not None:
        # Kilit: protokol, odul tanimi, gorev sabitleri, bolum sayisi ve KOD surumu.
        diff = [k for k in ("master_seed", "max_steps", "timeout_rule", "agent", "task", "episodes", "code_lock")
                if old.get(k) != cfg.get(k)]
        for name, m in cfg["models"].items():
            o = (old.get("models") or {}).get(name)
            if o is not None and o.get("model_sha256") != m["model_sha256"]:
                diff.append(name)
        if diff:
            sys.exit(f"{a.out} baska protokol/modelle olusturulmus ({diff}). Baska --out kullanin.")
        cfg["models"] = {**(old.get("models") or {}), **cfg["models"]}
    write_json(lock_path, {**cfg, "algorithms": algorithms, "episodes": a.episodes,
                           "grid": {"envs": a.envs, "visits": a.visits, "grounds": a.grounds,
                                    "thresholds": a.thresholds, "uavs": a.uavs, "goals": a.goals}})

    conds = conditions_from_args(a)
    tasks = []
    for c in conds:
        for algo in algorithms:
            folder = os.path.join(a.out, c.folder, algo)
            done = done_episodes(folder)
            missing = [k for k in range(a.episodes) if k not in done]
            run: List[int] = []
            for k in missing + [None]:
                if run and (k is None or k != run[-1] + 1 or len(run) >= a.chunk):
                    tasks.append((c, algo, run[0], run[-1] + 1, folder))
                    run = []
                if k is not None:
                    run.append(k)
    tasks.sort(key=lambda t: -t[0].cost_hint() * (2 if t[1].startswith("dqn") else 1))
    total = sum(t[3] - t[2] for t in tasks)
    print(f"{len(conds)} kosul x {len(algorithms)} algoritma x {a.episodes} bolum | "
          f"calistirilacak {total:,} bolum, {len(tasks)} parca, {a.workers} isci", flush=True)
    for name, m in cfg["models"].items():
        print(f"{name}: {m['model_path']} (iterasyon {m.get('model_iteration')}, sha256 {m['model_sha256'][:12]})", flush=True)

    t0 = time.time()
    finished = 0
    last = t0
    try:
        with _Pool(max_workers=a.workers, initializer=_init, initargs=(10,)) as ex:
            pending = {ex.submit(run_chunk, c.key, algo, s, e, cfg, folder) for c, algo, s, e, folder in tasks}
            while pending:
                done, pending = wait(pending, timeout=60, return_when=FIRST_COMPLETED)
                for f in done:
                    finished += f.result()["n"]
                if time.time() - last > 120 or not pending:
                    last = time.time()
                    el = time.time() - t0
                    eta = el / max(finished, 1) * (total - finished)
                    print(f"   [{time.strftime('%H:%M')}] {finished:,}/{total:,} bolum "
                          f"({100 * finished / max(total, 1):.1f}%), {el / 60:.1f} dk, kalan ~{eta / 60:.0f} dk", flush=True)
    except KeyboardInterrupt:
        print("Durduruldu. Ayni komutla kaldigi yerden devam eder.", flush=True)
        raise SystemExit(130)

    from tablolar import build_tables

    build_tables(a.out)


if __name__ == "__main__":
    main()
