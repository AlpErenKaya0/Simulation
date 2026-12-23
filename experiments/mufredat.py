"""
Mufredatli (curriculum) cevrimici egitim (D32, 17 Aralik 2026, kullanici karari).

TEK model, TEK Q: her bolumun gecisleri dogrudan merkezi hafizaya (replay) gider ve
model her turda guncellenir; sonraki bolumler hep en guncel modelle oynanir.

Akis:
  * 1280 kosul KOLAYDAN ZORA siralanir (ziyaret sayisi, hedef, drone, ground,
    esik buyukten kucuge, ortam: bos < duvar < ruzgar < ikisi).
  * Sirada bir kosul "aktif"tir. Her tur `workers` bolum paralel oynanir (her bolum
    yeni bir egitim haritasi). Bolumlerin ~%25'i daha once gecilmis kosullardan
    rastgele secilir (unutmayi onlemek); gerisi aktif kosuldur.
  * Aktif kosulun son `window` bolumunun basarisi >= `target` olunca kosul GECILIR
    ve siradakine gecilir. `cap` bolumde ulasamazsa "ulasamadi" diye kaydedilir ve
    gecilir (egitim takilmasin).
  * e sabit (varsayilan 0.05). Odul v3 (D31), suru hizi kurali (D30) acik.

Tekrarlanabilirlik: tur icindeki bolumler sabit tohumlarla oynanir, sonuclar
gonderim sirasiyla islenir, ogrenici deterministiktir -> ayni ayarlar ayni sonuc.
Kesinti: her kosul gecildiginde model + durum kaydedilir; ayni komut kaldigi
kosuldan devam eder (o andaki replay hafizasi bos baslar; bu not edilir).

Ciktilar: runs/<isim>/
    config.json, durum.json, egitim.log, model/latest.pt, model/kosul_XXXX.pt (her 50 kosulda)
    bolumler.csv            her bolum bir satir
    mufredat.csv / .md      her kosul: kac bolumde, kac dakikada, son basari
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import random
import signal
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

import numpy as np

from algorithms.reinforcementagent import AgentConfig, Learner, ReplayBuffer, load_checkpoint, save_checkpoint
from experiments.conditions import ENV_LABELS, ENVS, Condition, all_conditions
from experiments.storage import ensure_dir, read_json, write_json, write_text
from experiments.timeout import HARD_CAP

ENV_ORDER = {"duvarsiz_ruzgarsiz": 0, "duvarli_ruzgarsiz": 1, "duvarsiz_ruzgarli": 2, "duvarli_ruzgarli": 3}


def _seed(*parts) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:4], "big")


def difficulty_order(conds: List[Condition]) -> List[Condition]:
    return sorted(conds, key=lambda c: (c.visits_required, c.goals, c.uavs, c.has_ground, -c.thr,
                                        ENV_ORDER[c.env]))


@dataclass
class CurriculumConfig:
    name: str
    seed: int = 0
    world_master: int = 3030          # v3 egitim dunyalari: train/<bolum no>, bu tohumla
    workers: int = 8
    epsilon: float = 0.05
    target: float = 0.80
    window: int = 50
    cap: int = 3000                   # kosul basina en fazla bolum (aktif kosul)
    max_minutes: float = 30.0         # kosul basina en fazla sure (dakika); asilirsa 'ulasamadi'
    review_share: float = 0.25        # gecilmis kosullardan tekrar orani
    replay_capacity: int = 300_000
    warmup: int = 1000
    train_every: int = 8              # her 8 yeni gecise 1 guncelleme (batch 64)
    snapshot_every: int = 50          # her 50 kosulda bir model kopyasi
    agent: Dict = field(default_factory=lambda: AgentConfig(reward_version=3).to_dict())

    @classmethod
    def from_dict(cls, d: Dict) -> "CurriculumConfig":
        names = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in names})


# ---------------------------------------------------------------------- #
# Isci                                                                   #
# ---------------------------------------------------------------------- #
_W: Dict = {}


def _init_worker() -> None:
    import torch

    torch.set_num_threads(1)
    try:
        os.nice(10)
    except OSError:
        pass
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def _weights(path: str, stamp: int) -> Learner:
    key = (path, stamp)
    if key not in _W:
        _W.clear()
        _W[key] = load_checkpoint(path, with_optimizer=False)[0]
    return _W[key]


def play(weights_path: str, stamp: int, cond_key: str, world_index: int, world_master: int,
         epsilon: float, seed: int) -> Dict:
    """Bir bolum oynar; ogrenme YOK (merkez ogrenir). Gecisleri ve ozet satiri doner."""
    from algorithms.model import DroneDQNAlgorithm
    from experiments.episode import make_engine, run_episode
    from simulation_core.worlds import build_world

    learner = _weights(weights_path, stamp)
    cond = Condition.from_key(cond_key)
    alg = DroneDQNAlgorithm(learner=learner, training=True, epsilon=epsilon, seed=seed,
                            replay_capacity=10 ** 7, warmup=10 ** 12)      # yalnizca gecis toplar
    world = build_world("train", world_index, world_master)
    t0 = time.perf_counter()
    res = run_episode(make_engine(cond), alg, world, cond, hard_cap=HARD_CAP, reward_cfg=learner.cfg)
    le = alg.last_episode or {}
    row = {k: res.row[k] for k in ("end", "success", "disconnect", "timeout", "steps", "visited", "coverage",
                                    "max_steps", "decision_changes", "zone_steps", "wall_hits")}
    row["reward_v3"] = float(np.sum(le.get("reward", np.zeros(1))))
    row["seconds"] = round(time.perf_counter() - t0, 3)
    return {"row": row, "transitions": list(alg.replay.data)}


# ---------------------------------------------------------------------- #
# Merkez                                                                 #
# ---------------------------------------------------------------------- #
class Log:
    def __init__(self, path: str) -> None:
        self.path = path

    def __call__(self, msg: str) -> None:
        line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


EP_FIELDS = ["episode", "round", "stage", "cond", "review", "env", "visit", "ground", "thr", "uavs", "goals",
             "world_index", "epsilon", "end", "success", "disconnect", "timeout", "steps", "max_steps", "visited",
             "coverage", "decision_changes", "zone_steps", "wall_hits", "reward_v3", "seconds", "updates"]
ST_FIELDS = ["stage", "cond", "env", "visit", "ground", "thr", "uavs", "goals", "reached", "episodes",
             "rounds", "minutes", "final_rate", "best_rate", "first_success_episode", "updates_total"]


def _append_csv(path: str, fields: List[str], rows: List[Dict]) -> None:
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def _report(root: str, stages: List[Dict], total: int, ccfg: CurriculumConfig) -> None:
    n = len(stages)
    ok = sum(1 for s in stages if s["reached"])
    L = [f"# Müfredat ilerlemesi: {ccfg.name}", "",
         f"_Güncelleme: {time.strftime('%Y-%m-%d %H:%M:%S')}. Hedef: son {ccfg.window} bölümde başarı ≥ "
         f"%{100 * ccfg.target:.0f}; koşul başına en fazla {ccfg.cap} bölüm ya da {ccfg.max_minutes:.0f} dakika; ε = {ccfg.epsilon}._", "",
         f"- Tamamlanan koşul: **{n}/{total}** · hedefe ulaşan: **{ok}** · ulaşamayan: **{n - ok}**",
         f"- Toplam bölüm: {sum(s['episodes'] for s in stages):,} · toplam süre: "
         f"{sum(s['minutes'] for s in stages) / 60:.1f} saat", "",
         "| # | Ortam | Ziyaret | Ground | Eşik | Drone | Hedef | Sonuç | Bölüm | Dakika | Son başarı % | En iyi % |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for s in stages:
        L.append(f"| {s['stage']} | {ENV_LABELS[s['env']]} | {s['visit']} | {s['ground']} | {s['thr']} | {s['uavs']} | "
                 f"{s['goals']} | {'✅' if s['reached'] else '❌'} | {s['episodes']} | {s['minutes']:.1f} | "
                 f"{100 * s['final_rate']:.0f} | {100 * s['best_rate']:.0f} |")
    write_text(os.path.join(root, "mufredat.md"), "\n".join(L) + "\n")


def _start_caffeinate():
    from experiments.training import _start_caffeinate as caf
    return caf()


def run(ccfg: CurriculumConfig, runs_dir: str = "runs") -> None:
    import torch

    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    root = os.path.join(runs_dir, ccfg.name)
    ensure_dir(os.path.join(root, "model"))
    log = Log(os.path.join(root, "egitim.log"))
    cfg_path = os.path.join(root, "config.json")
    if os.path.exists(cfg_path):
        saved = CurriculumConfig.from_dict(read_json(cfg_path))
        saved.workers = ccfg.workers
        ccfg = saved
    write_json(cfg_path, asdict(ccfg))
    agent = AgentConfig.from_dict(ccfg.agent)
    order = difficulty_order(all_conditions())
    state_path = os.path.join(root, "durum.json")
    state = read_json(state_path, {"stage": 0, "episode": 0, "round": 0, "stages": [], "runs": []})
    state["runs"].append({"started": time.strftime("%Y-%m-%d %H:%M:%S"), "stage": state["stage"],
                          "note": "replay hafizasi bos basladi" if state["stage"] else "ilk calisma"})
    latest = os.path.join(root, "model", "latest.pt")
    if os.path.exists(latest):
        learner, _ = load_checkpoint(latest, with_optimizer=True)
    else:
        learner = Learner(agent, seed=_seed(ccfg.seed, "init"))
        save_checkpoint(latest, learner, {"stage": 0})
    weights_path = os.path.join(root, "model", "oyuncu.pt")
    replay = ReplayBuffer(ccfg.replay_capacity)
    rng = random.Random(_seed(ccfg.seed, "central", state["stage"]))
    write_json(state_path, state)

    signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    caf = _start_caffeinate()
    log(f"Basladi: {len(order)} kosul, asama {state['stage']}, {ccfg.workers} isci, e {ccfg.epsilon}, "
        f"hedef %{100 * ccfg.target:.0f}/{ccfg.window} bolum, tavan {ccfg.cap}. "
        + ("Uyku engeli etkin (caffeinate). KAPAGI KAPATMAYIN." if caf else "UYARI: caffeinate yok."))
    try:
        with ProcessPoolExecutor(max_workers=ccfg.workers, initializer=_init_worker) as ex:
            while state["stage"] < len(order):
                k = state["stage"]
                cond = order[k]
                passed = [c.key for c in order[:k]]
                hist: List[int] = []
                n_eps = rounds = 0
                best = 0.0
                first = -1
                upd0 = learner.updates
                t0 = time.time()
                last_log = t0
                reached = False
                while n_eps < ccfg.cap and (time.time() - t0) < 60 * ccfg.max_minutes:
                    stamp = state["round"]
                    save_checkpoint(weights_path, learner, {"round": stamp}, with_optimizer=False)
                    jobs = []
                    for i in range(ccfg.workers):
                        gidx = state["episode"] + i
                        rr = random.Random(_seed(ccfg.seed, "slot", gidx))
                        review = bool(passed) and rr.random() < ccfg.review_share
                        key = rr.choice(passed) if review else cond.key
                        jobs.append((gidx, key, review))
                    futs = [ex.submit(play, weights_path, stamp, key, gidx, ccfg.world_master, ccfg.epsilon,
                                      _seed(ccfg.seed, "explore", gidx)) for gidx, key, review in jobs]
                    rows = []
                    new_t = 0
                    for (gidx, key, review), f in zip(jobs, futs):
                        out = f.result()
                        for t in out["transitions"]:
                            replay.append(t)
                        new_t += len(out["transitions"])
                        c = Condition.from_key(key)
                        r = {**out["row"], "episode": gidx, "round": stamp, "stage": k, "cond": key,
                             "review": int(review), "env": c.env, "visit": c.visit, "ground": c.ground,
                             "thr": c.thr, "uavs": c.uavs, "goals": c.goals, "world_index": gidx,
                             "epsilon": ccfg.epsilon}
                        if not review:
                            n_eps += 1
                            hist.append(int(r["success"]))
                            if r["success"] and first < 0:
                                first = n_eps
                        rows.append(r)
                    # ogrenme: her train_every yeni gecise bir guncelleme
                    n_upd = new_t // ccfg.train_every if len(replay) >= max(ccfg.warmup, agent.batch_size) else 0
                    for _ in range(n_upd):
                        learner.train_batch(replay.sample(agent.batch_size, rng))
                    for r in rows:
                        r["updates"] = learner.updates
                    _append_csv(os.path.join(root, "bolumler.csv"), EP_FIELDS, rows)
                    state["episode"] += ccfg.workers
                    state["round"] += 1
                    rounds += 1
                    if len(hist) >= ccfg.window:
                        rate = float(np.mean(hist[-ccfg.window:]))
                        best = max(best, rate)
                        if rate >= ccfg.target:
                            reached = True
                            break
                    if time.time() - last_log > 300:
                        last_log = time.time()
                        rate = float(np.mean(hist[-ccfg.window:])) if hist else 0.0
                        log(f"  [{k + 1}/{len(order)}] {cond.key}: {n_eps} bolum, son {min(len(hist), ccfg.window)} "
                            f"basari %{100 * rate:.0f}, {(time.time() - t0) / 60:.1f} dk")
                final = float(np.mean(hist[-ccfg.window:])) if hist else 0.0
                st = {"stage": k + 1, "cond": cond.key, "env": cond.env, "visit": cond.visit, "ground": cond.ground,
                      "thr": cond.thr, "uavs": cond.uavs, "goals": cond.goals, "reached": int(reached),
                      "episodes": n_eps, "rounds": rounds, "minutes": round((time.time() - t0) / 60, 2),
                      "final_rate": round(final, 3), "best_rate": round(max(best, final), 3),
                      "first_success_episode": first, "updates_total": learner.updates - upd0}
                state["stages"].append(st)
                state["stage"] = k + 1
                save_checkpoint(latest + ".new", learner, {"stage": k + 1})
                os.replace(latest + ".new", latest)
                if (k + 1) % ccfg.snapshot_every == 0:
                    save_checkpoint(os.path.join(root, "model", f"kosul_{k + 1:04d}.pt"), learner,
                                    {"stage": k + 1}, with_optimizer=False)
                write_json(state_path, state)
                _append_csv(os.path.join(root, "mufredat.csv"), ST_FIELDS, [st])
                _report(root, state["stages"], len(order), ccfg)
                log(f"[{k + 1}/{len(order)}] {cond.key}: {'ULASTI' if reached else 'ULASAMADI'} "
                    f"%{100 * final:.0f}, {n_eps} bolum, {st['minutes']:.1f} dk")
        log(f"Bitti: {len(order)} kosul. Rapor: {os.path.join(root, 'mufredat.md')}")
    except KeyboardInterrupt:
        log("Durduruldu (Ctrl+C). Ayni komutla kaldigi kosuldan devam eder.")
        raise SystemExit(130)
    finally:
        if caf is not None:
            caf.terminate()
