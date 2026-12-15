"""
Iterasyonlu egitici (kararlar D12, D13, D21; bkz. docs/MIMARI_V2.md).

VARSAYILAN MOD (D26, 10 Aralik 2026): SABIT BOLUM SAYISI.
  Her kosul (1280) her iterasyonda episodes_per_condition bolum oynar; iterasyon t'de
  bolum j her kosulda build_world("train", t*1000+j, ...) (D28): her iterasyon yeni
  dunyalar; D29: dunya kaynagi master_seed + seed (tohuma ozgu, tekrarlanabilir). ε 0.30 -> 0.05. Adim butcesi,
  kalibrasyon ve yeniden dengeleme bu modda kullanilmaz. Asagidaki adim-butcesi
  tarifi eski moddur (episodes_per_condition = 0).

Bir iterasyon t (eski adim-butcesi modu):
  1) TOPLAMA: her kosul ayri bir is olarak islenir. Is, global modelin
     (iterasyon basindaki) bir kopyasiyla baslar ve adim butcesi kadar kosar.
     Butce kosulun KENDI gorev suresiyle olceklenir (D23):
         butce_c = max(steps_min, round(budget_scale x tipik_sinir_c))
     (tipik_sinir_c: experiments/timeout.condition_scale). Ilk bolum hic
     kesilmez (her kosul her iterasyonda en az bir TAM bolum gorur); sonraki
     bolumler butce dolunca kesilir (budget_cut, bootstrap'li).
     Kosul kendi bolumlerinden YEREL olarak ogrenir (2. bolum 1.'den faydalanir). Yerel kopya is bitince
     atilir. Bolum j'nin dunyasi tum kosullarda aynidir:
     build_world("train", t*1000 + j)  -> ortak rastgele sayilar.
     Kosulun gecisleri (ham durum) diske yazilir (kosul basina en fazla cap).
  2) GLOBAL OGRENME: son `replay_window` iterasyonun gecisleri, KOSUL-DENGELI
     orneklenerek (once kosul esit olasilikla, sonra o kosulun bir gecisi)
     global modeli global_updates guncellemeyle egitir.
  3) OZET: iterasyon ozeti, ilerleme tablosu, durum dosyasi.

Tekrarlanabilirlik (D21): butce (adim butcesi, global guncelleme sayisi) kosu
olusturulurken BIR KEZ olculur (kalibrasyon) ve config.json'a yazilir; sonra
hicbir karar sureye bagli degildir. Ayni config.json + ayni yazilim/donanim ile
egitim BIREBIR ayni agirliklari uretir (islemci sayisi da onemsizdir: her is
kendi tohumuyla calisir, sonuclar gonderim sirasiyla birlestirilir, torch
deterministik ve sabit is parcacigi sayisiyla calisir). Farkli islemci/kutuphane
surumlerinde kayan nokta farklari olabilir (bkz. docs/MIMARI_V2.md D21).

Tohum (seed): ag baslangici, kesif, rezervuar, global ornekleme ve (D29) egitim
dunyalari: build_world("train", t*1000+j, master_seed + seed). Ayni tohum -> ayni
dunyalar; farkli tohum -> farkli dunyalar. Tohum 0 = D28 ile ayni. Test dunyalari ortak.

Kesinti: her kosulun ciktisi atomik yazilir; episodes.parquet en son yazilir
ve "tamamlandi" isaretidir. Ayni komut kaldigi yerden devam eder.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
import json
import math
import os
import random
import shutil
import signal
import subprocess
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import asdict, dataclass, field, fields
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from algorithms.reinforcementagent import (
    AgentConfig, Features, Learner, Snapshot, Transition, load_checkpoint, save_checkpoint,
)
from experiments.conditions import (
    ENV_LABELS, ENVS, GOAL_COUNTS, GROUND_LABELS, GROUNDS, THRESHOLDS, UAV_COUNTS, VISIT_LABELS,
    VISITS, Condition, all_conditions,
)
from experiments.episode import UAV_SPEED, make_engine, run_episode
from experiments.recording import SNAP_FIELDS, ConditionRecorder, load_transitions, trajectory_selected
from experiments.timeout import HARD_CAP, condition_scale, episode_limit
from experiments.storage import (
    code_version, environment_info, ensure_dir, read_json, read_parquet, write_json,
    write_parquet, write_text,
)
from simulation_core.worlds import build_world

WORLDS_PER_ITERATION = 1000   # bolum j'nin dunya indeksi: t * 1000 + j


DEFAULT_GLOBAL_UPDATES = 18_000   # D26: ~50 dk (0,17 sn/guncelleme), iterasyonun ~%30'u
DEFAULT_MAX_STEPS = HARD_CAP   # D22: bolum siniri bolume ozgudur; bu yalnizca guvenlik tavani


@dataclass
class TrainerConfig:
    name: str
    seed: int = 0                   # egitim tohumu (ag, kesif, ornekleme) + egitim dunyalari (D29)
    master_seed: int = 2026         # dunyalar: egitim dunyalari master_seed + seed (D29)
    envs: List[str] = field(default_factory=lambda: list(ENVS))
    visits: List[str] = field(default_factory=lambda: list(VISITS))
    grounds: List[str] = field(default_factory=lambda: list(GROUNDS))
    thresholds: List[int] = field(default_factory=lambda: list(THRESHOLDS))
    uavs: List[int] = field(default_factory=lambda: list(UAV_COUNTS))
    goals: List[int] = field(default_factory=lambda: list(GOAL_COUNTS))
    iterations_total: int = 25              # D26: tohum basina 25 iterasyon (~3 gun)
    iterations_per_run: int = 25
    workers: int = 8
    max_steps: int = DEFAULT_MAX_STEPS      # guvenlik tavani; bolum siniri bolume ozgu (D22)
    # butce (D21): kalibrasyonla BIR KEZ belirlenir, sonra sabittir
    iteration_hours: float = 3.0            # yalnizca kalibrasyon hedefi
    global_share: float = 0.2               # yalnizca kalibrasyon hedefi
    budget_scale: float = 0.0               # beta; 0 -> kalibrasyonla belirlenir (D23)
    # D26: SABIT BOLUM SAYISI. > 0 ise her kosul her iterasyonda tam bu kadar bolum oynar
    # D28/D29: bolum j, iterasyon t de build_world("train", t*1000+j, master_seed+seed).
    # Adim butcesi, kalibrasyon ve yeniden dengeleme kullanilmaz.
    episodes_per_condition: int = 6
    global_updates: int = 0                 # 0 -> kalibrasyonla belirlenir
    steps_min: int = 1000                   # cok kucuk gorevler icin taban (veri miktari)
    episodes_max: int = 2000                # yalnizca guvenlik; butceyi pratikte sinirlamaz
    global_updates_min: int = 300
    global_updates_max: int = 40000
    global_batch: int = 256
    global_threads: int = 4                 # sabit: sonuc isci sayisina bagli olmasin
    calibration: Dict = field(default_factory=dict)
    # Iterasyon 0'dan sonra BIR KEZ gercek sureye gore duzeltme (D23). Sonra sabit.
    budget_scale_first: float = 0.0         # iterasyon 0'da kullanilan beta (0: budget_scale)
    global_updates_first: int = 0
    rebalanced: bool = False
    rebalance: Dict = field(default_factory=dict)
    # veri
    trans_cap: int = 600
    replay_window: int = 3
    trajectory_rate: float = 0.01
    # kesif (D25, D26): ilk iterasyondan SON iterasyona dogrusal 0.30 -> 0.05;
    # iterasyon icinde sabit.
    # eps_decay_iters 0 -> egri son iterasyonda (iterations_total-1) bitecek sekilde uzar.
    eps_start: float = 0.30
    eps_end: float = 0.05
    eps_decay_iters: int = 0
    # Egri bu iterasyondan baslar; oncekiler eps_legacy ile kosulmustur
    # (ana_s0: iterasyon 0-3 eski 1.0 -> 0.05 / 40 iterasyon egrisi). Yeni tohumlarda 0 / {}.
    eps_from_iter: int = 0
    eps_legacy: Dict = field(default_factory=dict)
    # yerel ogrenme
    local_warmup: int = 500
    local_train_every: int = 32
    local_replay: int = 30_000
    agent: Dict = field(default_factory=lambda: AgentConfig().to_dict())

    @classmethod
    def from_dict(cls, d: Dict) -> "TrainerConfig":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})

    @property
    def world_master(self) -> int:
        """D29: egitim dunyalarinin kaynagi = master_seed + seed. Tohum 0 icin
        master_seed'in kendisi (D28 ile birebir ayni); her tohum kendi dunya dizisini
        gorur, ayni tohum her zaman ayni dunyalari uretir. Test (bench) dunyalari
        tohumdan bagimsizdir."""
        return int(self.master_seed) + int(self.seed)

    def conditions(self) -> List[Condition]:
        return all_conditions(self.envs, self.thresholds, self.uavs, self.goals, self.visits, self.grounds)

    def epsilon(self, t: int) -> float:
        if t < self.eps_from_iter and self.eps_legacy:
            L = self.eps_legacy
            frac = min(t / max(int(L["decay_iters"]), 1), 1.0)
            return L["start"] + (L["end"] - L["start"]) * frac
        span = (self.eps_decay_iters if self.eps_decay_iters > 0
                else self.iterations_total - 1 - self.eps_from_iter)
        frac = min(max(t - self.eps_from_iter, 0) / max(span, 1), 1.0)
        return self.eps_start + (self.eps_end - self.eps_start) * frac


def _seed(*parts) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:4], "big")


# ====================================================================== #
# Yollar                                                                 #
# ====================================================================== #

class RunPaths:
    def __init__(self, root: str) -> None:
        self.root = root

    def p(self, *a) -> str:
        return os.path.join(self.root, *a)

    @property
    def config(self): return self.p("config.json")
    @property
    def state(self): return self.p("state.json")
    @property
    def latest(self): return self.p("global", "latest.pt")
    @property
    def log(self): return self.p("train.log")
    @property
    def progress(self): return self.p("ilerleme.parquet")

    def it(self, t: int, *a) -> str:
        return self.p(f"iter_{t:04d}", *a)

    def model(self, t: int) -> str:
        return self.p("global", f"model_iter_{t:04d}.pt")


class Log:
    def __init__(self, path: str) -> None:
        self.path = path
        ensure_dir(os.path.dirname(path))

    def __call__(self, msg: str) -> None:
        line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
        print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


# ====================================================================== #
# Isci: bir kosulun toplama isi                                          #
# ====================================================================== #

_WEIGHTS: Dict = {}
_GOALS: Dict = {}


def _worker_init(nice: int) -> None:
    import torch

    torch.set_num_threads(1)
    try:
        os.nice(nice)
    except OSError:
        pass
    signal.signal(signal.SIGINT, signal.SIG_IGN)   # Ctrl+C'yi ana surec yonetir


def _global_weights(path: str) -> Learner:
    key = (path, os.path.getmtime(path))
    if key not in _WEIGHTS:
        _WEIGHTS.clear()
        learner, _ = load_checkpoint(path, with_optimizer=False)
        _WEIGHTS[key] = learner
    return _WEIGHTS[key]


def collect_condition(root: str, t: int, cond_key: str, plan: Dict, tcfg_d: Dict) -> Dict:
    from algorithms.model import DroneDQNAlgorithm

    tcfg = TrainerConfig.from_dict(tcfg_d)
    paths = RunPaths(root)
    cond = Condition.from_key(cond_key)
    t0 = time.perf_counter()
    glob = _global_weights(paths.latest)
    local = Learner(glob.cfg)
    local.copy_weights_from(glob)                    # iterasyon basindaki global agirliklar
    seed = _seed(tcfg.master_seed, tcfg.seed, "explore", t, cond_key)
    alg = DroneDQNAlgorithm(
        learner=local, training=True, epsilon=plan["epsilon"], seed=seed,
        replay_capacity=tcfg.local_replay,
        warmup=tcfg.local_warmup, train_every=tcfg.local_train_every,
    )
    rec = ConditionRecorder(cap=tcfg.trans_cap, seed=_seed(tcfg.master_seed, tcfg.seed, "reservoir", t, cond_key))
    alg.recorder = rec
    engine = make_engine(cond)
    t_load = time.perf_counter() - t0
    steps_total = 0
    j = 0
    # Adim butcesi dolana kadar TAM bolumler (deterministik: sure degil adim sayilir).
    fixed = int(plan.get("episodes", 0) or 0)
    budget = condition_budget(cond, float(plan["budget_scale"]), tcfg) if not fixed else 0
    while (j < fixed) if fixed else (steps_total < budget and j < tcfg.episodes_max):
        # D28: iterasyon t, bolum j -> train/(t*1000+j); her iterasyon yeni dunyalar.
        # D29: kaynak master_seed + seed -> her tohumun kendi (tekrarlanabilir) dunya dizisi
        widx = t * WORLDS_PER_ITERATION + j
        world = build_world("train", widx, tcfg.world_master)
        rec.begin_episode(iteration=t, episode=j, world_index=world.index)
        res = run_episode(
            engine, alg, world, cond, hard_cap=tcfg.max_steps,
            cut_at=None if (fixed or j == 0) else budget - steps_total,   # ilk bolum tam
            reward_cfg=glob.cfg,
            keep_trajectory=trajectory_selected(t, cond_key, j, tcfg.trajectory_rate),
            extra={"iteration": t, "episode": j, "epsilon": plan["epsilon"],
                   "local_updates": local.updates,
                   "local_loss": float(local.last_loss) if local.last_loss is not None else float("nan")},
        )
        rec.end_episode(res.row, res.trajectory)
        steps_total += int(res.row["steps"])
        j += 1
    t_eps = time.perf_counter() - t0 - t_load
    stats = rec.write(paths.it(t, cond.folder))
    total = time.perf_counter() - t0
    return {"cond": cond_key, "seconds": total, "t_load": t_load, "t_episodes": t_eps,
            "t_write": total - t_load - t_eps, "steps": steps_total, "budget": budget, "pid": os.getpid(),
            "finished_at": time.time(), **stats}


# ====================================================================== #
# Global ogrenme                                                         #
# ====================================================================== #

def _scale_job(a) -> float:
    key, master, cap = a
    return condition_scale(Condition.from_key(key), master, cap)


def _feat_init() -> None:
    import torch

    torch.set_num_threads(1)
    try:
        os.nice(5)
    except OSError:
        pass
    signal.signal(signal.SIGINT, signal.SIG_IGN)


_WORLDS: "OrderedDict[Tuple[int, int], object]" = OrderedDict()
WORLD_CACHE = 256


def _world(index: int, master: int):
    """Isci icinde dunya onbellegi (LRU). Dunya kendi yerlesimlerini de onbellekler."""
    key = (index, master)
    w = _WORLDS.get(key)
    if w is None:
        w = build_world("train", index, master)
        _WORLDS[key] = w
        if len(_WORLDS) > WORLD_CACHE:
            _WORLDS.popitem(last=False)
    else:
        _WORLDS.move_to_end(key)
    return w


def _world_layout(index: int, master: int, cond: Condition, hard_cap: int, limit: int = 0):
    """(kosulun hedef konumlari, ground konumu ya da None, bolum siniri).
    limit gecisle birlikte kaydedildiyse yeniden hesaplanmaz."""
    w = _world(index, master)
    goals = np.asarray(w.goal_layout(cond.uavs, cond.thr, cond.has_ground), float)
    ground = np.asarray(w.center, float) if cond.has_ground else None
    return goals, ground, (int(limit) if limit > 0 else episode_limit(w, cond, hard_cap)[0])


def featurize(samples: List[Dict], agent_d: Dict, max_steps: int, master: int) -> List[Transition]:
    """Ham durumlardan ogrenme gecisleri (ozellikler yeniden hesaplanir).
    max_steps = guvenlik tavani; her ornegin bolum siniri dunya + kosuldan yeniden hesaplanir."""
    cfg = AgentConfig.from_dict(agent_d)
    out: List[Transition] = []
    for s in samples:
        cond = Condition.from_key(s["cond"])
        goals, ground, limit = _world_layout(s["world_index"], master, cond, max_steps, s.get("limit", 0))
        gp = goals[: cond.goals]

        def build(packed):
            snap = Snapshot.unpack(packed, gp, cond.thr, UAV_SPEED, limit, ground=ground,
                                   visits_required=cond.visits_required, cooldown=cond.cooldown)
            f = Features(snap, cfg)
            d = [s["drone"]]
            obs = f.observations(d)[0]
            gs = f.goal_set(d)[0]
            us = f.uav_set(d)[0]
            _, kind, ref, cf = f.candidates(d)
            return obs, gs, us, kind, ref, cf

        obs, gs, us, kind, ref, cf = build(s["s"])
        hit = np.flatnonzero((kind == s["kind"]) & (ref == s["ref"]))
        if hit.size == 0:
            raise RuntimeError(f"Eylem aday listesinde yok: {s['cond']} {s['kind']} {s['ref']}")
        nobs = ngs = nus = ncf = None
        if not s["done"]:
            nobs, ngs, nus, _, _, ncf = build(s["n"])
            nobs, ngs, nus, ncf = (x.astype(np.float16) for x in (nobs, ngs, nus, ncf))
        out.append(Transition(
            obs=obs.astype(np.float16), gset=gs.astype(np.float16), uset=us.astype(np.float16),
            cands=cf.astype(np.float16), action=int(hit[0]),
            reward=np.asarray(s["reward"], np.float32), discount=float(s["discount"]),
            done=bool(s["done"]), next_obs=nobs, next_gset=ngs, next_uset=nus, next_cands=ncf,
        ))
    return out


class TransitionPool:
    """Son W iterasyonun gecisleri; kosul-dengeli ornekleme."""

    def __init__(self, paths: RunPaths, conds: Sequence[Condition], t: int, window: int) -> None:
        self.by_cond: Dict[str, List[Dict[str, np.ndarray]]] = {}
        self.sizes: Dict[str, np.ndarray] = {}
        self.total = 0
        for c in conds:
            parts = []
            for it in range(max(0, t - window + 1), t + 1):
                p = paths.it(it, c.folder, "transitions.npz")
                if os.path.exists(p):
                    parts.append(load_transitions(p))
            if parts:
                self.by_cond[c.key] = parts
                self.sizes[c.key] = np.array([len(p["drone"]) for p in parts])
                self.total += int(self.sizes[c.key].sum())
        self.keys = sorted(self.by_cond)

    def sample(self, rng: np.random.Generator, n: int) -> List[Dict]:
        out = []
        for _ in range(n):
            key = self.keys[int(rng.integers(len(self.keys)))]        # kosul esit olasilikla
            sizes = self.sizes[key]
            k = int(rng.integers(int(sizes.sum())))
            part = int(np.searchsorted(np.cumsum(sizes), k, side="right"))
            i = k - int(sizes[:part].sum())
            arr = self.by_cond[key][part]
            out.append({
                "cond": key,
                "world_index": int(arr["world_index"][i]),
                "limit": int(arr["limit"][i]) if "limit" in arr else 0, "drone": int(arr["drone"][i]),
                "kind": int(arr["kind"][i]), "ref": int(arr["ref"][i]),
                "reward": arr["reward"][i], "discount": float(arr["discount"][i]),
                "done": bool(arr["done"][i]),
                "s": {f: arr["s_" + f][i] for f in SNAP_FIELDS},
                "n": {f: arr["n_" + f][i] for f in SNAP_FIELDS},
            })
        return out


def global_phase(paths: RunPaths, tcfg: TrainerConfig, t: int, updates: int, log: Log) -> Dict:
    import torch

    torch.set_num_threads(tcfg.global_threads)          # sabit (D21)
    torch.use_deterministic_algorithms(True)
    t0 = time.perf_counter()
    pool_data = TransitionPool(paths, tcfg.conditions(), t, tcfg.replay_window)
    log(f"  global: {pool_data.total:,} gecis, {len(pool_data.keys)} kosul (son {tcfg.replay_window} iterasyon), {updates} guncelleme")
    learner, _ = load_checkpoint(paths.latest, with_optimizer=True)
    rng = np.random.default_rng(_seed(tcfg.master_seed, tcfg.seed, "global", t))
    B = tcfg.global_batch
    losses = []
    comp = []
    t_train = 0.0
    with _Pool(max_workers=tcfg.workers, initializer=_feat_init) as ex:
        pending = []
        submitted = 0
        prefetch = 2 * tcfg.workers
        while submitted < min(prefetch, updates):
            pending.append(ex.submit(featurize, pool_data.sample(rng, B), tcfg.agent, tcfg.max_steps, tcfg.world_master))
            submitted += 1
        last = time.time()
        for u in range(updates):
            batch = pending.pop(0).result()
            if submitted < updates:
                pending.append(ex.submit(featurize, pool_data.sample(rng, B), tcfg.agent, tcfg.max_steps, tcfg.world_master))
                submitted += 1
            ts = time.perf_counter()
            losses.append(learner.train_batch(batch))
            comp.append(learner.last_loss_comp)
            t_train += time.perf_counter() - ts
            if time.time() - last > 120:
                last = time.time()
                log(f"  global: {u + 1}/{updates} guncelleme, kayip {np.mean(losses[-200:]):.4f}")
    seconds = time.perf_counter() - t0
    comp_m = np.mean(np.stack(comp), 0) if comp else np.zeros(5)
    g = {
        "updates": updates, "seconds": seconds, "train_seconds": t_train,
        "seconds_per_update": seconds / max(updates, 1), "transitions": pool_data.total,
        "loss_mean": float(np.mean(losses)) if losses else float("nan"),
        "loss_last200": float(np.mean(losses[-200:])) if losses else float("nan"),
        **{f"loss_{n}": float(v) for n, v in zip(("visit", "success", "disconnect", "step", "switch"), comp_m)},
        "weights_sha256": _weights_hash(learner),
    }
    # Ozet checkpoint'in icinde: latest.pt degistirildikten sonra global.json yazilmadan
    # kesinti olursa devam, guncellemeyi IKINCI KEZ uygulamaz (bkz. train()).
    extra = {"iteration": t, "updates_total": learner.updates, "global": g}
    save_checkpoint(paths.model(t), learner, extra, with_optimizer=False)   # gecmis: yalnizca agirliklar
    save_checkpoint(paths.latest + ".new", learner, extra)                   # devam icin: optimizer dahil
    os.replace(paths.latest + ".new", paths.latest)
    return g


def _weights_hash(learner: Learner) -> str:
    """Agirliklarin SHA-256'si (tekrarlanabilirlik denetimi icin)."""
    h = hashlib.sha256()
    for k, v in sorted(learner.online.state_dict().items()):
        h.update(k.encode())
        h.update(v.detach().numpy().tobytes())
    return h.hexdigest()[:16]


# ====================================================================== #
# Ozetler                                                                #
# ====================================================================== #

AGG = ("success", "disconnect", "timeout", "coverage", "steps", "reward_total", "r_visit",
       "r_success", "r_disconnect", "r_step", "r_switch", "decision_changes", "wall_time_s")


def aggregate_iteration(paths: RunPaths, tcfg: TrainerConfig, t: int) -> List[Dict]:
    rows = []
    for c in tcfg.conditions():
        p = paths.it(t, c.folder, "episodes.parquet")
        if not os.path.exists(p):
            continue
        all_eps = read_parquet(p)
        # budget_cut bolumleri yarida kesildi: oranlara girmez (D23)
        eps = [e for e in all_eps if not e.get("cut", 0)]
        r = {"iteration": t, "env": c.env, "visit": c.visit, "ground": c.ground, "thr": c.thr,
             "uavs": c.uavs, "goals": c.goals,
             "episodes": len(eps), "episodes_cut": len(all_eps) - len(eps),
             "steps_total": int(sum(e["steps"] for e in all_eps)),
             "epsilon": all_eps[0]["epsilon"] if all_eps else float("nan")}
        for k in AGG:
            r[k] = float(np.mean([e[k] for e in eps])) if eps else float("nan")
        rows.append(r)
    return rows


def export_iteration(paths: "RunPaths", tcfg: TrainerConfig, t: int, log=print) -> None:
    """Iterasyon sonu, otomatik: (1) tum bolumler tek dosyada
    runs/<isim>/episodes/iter_XXXX.parquet + .csv; (2) ilerleme_tablosu.md yenilenir.
    Yalnizca okur ve yeni dosya yazar; egitim durumunu degistirmez, hata egitimi durdurmaz."""
    try:
        eps = []
        for c in tcfg.conditions():
            p = paths.it(t, c.folder, "episodes.parquet")
            if os.path.exists(p):
                eps.extend(read_parquet(p))
        dst = paths.p("episodes", f"iter_{t:04d}.parquet")
        ensure_dir(os.path.dirname(dst))
        write_parquet(dst, eps)
        import csv
        keys = list(eps[0].keys()) if eps else []
        tmp = dst[:-8] + ".csv.tmp"
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
            w.writeheader()
            w.writerows(eps)
        os.replace(tmp, dst[:-8] + ".csv")
        from tools.ilerleme_tablosu import build
        build(paths.p(), quiet=True)
        log(f"  kayit: episodes/iter_{t:04d}.parquet/.csv ({len(eps):,} bolum), ilerleme_tablosu.md")
    except Exception as e:  # noqa: BLE001
        log(f"  UYARI: iterasyon {t} disa aktarimi basarisiz ({e!r}); egitim etkilenmez. "
            f"Elle: python tools/ilerleme_tablosu.py --run {paths.p()}")


def _pct(x: float) -> str:
    return "–" if x != x else f"{100 * x:.1f}"


def iteration_report(t: int, rows: List[Dict], plan: Dict, g: Dict) -> str:
    def marg(key, values, label):
        lines = [f"| {label} | Başarı % | Kopma % | Zaman aşımı % | Kapsama % | Ort. adım |", "|---|---|---|---|---|---|"]
        for v in values:
            sel = [r for r in rows if r[key] == v]
            if not sel:
                continue
            m = {k: np.mean([r[k] for r in sel]) for k in ("success", "disconnect", "timeout", "coverage", "steps")}
            name = {"env": ENV_LABELS, "visit": VISIT_LABELS, "ground": GROUND_LABELS}.get(key, {}).get(v, v)
            lines.append(f"| {name} | {_pct(m['success'])} | {_pct(m['disconnect'])} | {_pct(m['timeout'])} | {_pct(m['coverage'])} | {m['steps']:.0f} |")
        return "\n".join(lines)

    allm = {k: np.mean([r[k] for r in rows]) for k in ("success", "disconnect", "timeout", "coverage")} if rows else {}
    out = [
        f"# İterasyon {t} özeti", "",
        (f"- Koşul: {len(rows)} · koşul başına {plan['episodes']} bölüm (iterasyona ve tohuma özgü dünyalar) · "
         if plan.get("episodes") else
         f"- Koşul: {len(rows)} · adım bütçesi: {plan['budget_scale']} × koşulun tipik bölüm sınırı · ")
        + f"tamamlanan bölüm: {int(sum(r['episodes'] for r in rows)):,} (+{int(sum(r['episodes_cut'] for r in rows)):,} "
        f"bütçe kesmesi, oranlara girmez) · ε = {plan['epsilon']:.3f}",
        f"- Global öğrenme: {g.get('updates', 0)} güncelleme, {g.get('transitions', 0):,} geçiş, kayıp {g.get('loss_mean', float('nan')):.4f}",
        f"- Tüm koşulların eşit ağırlıklı ortalaması: başarı %{_pct(allm.get('success', float('nan')))}, "
        f"kopma %{_pct(allm.get('disconnect', float('nan')))}, zaman aşımı %{_pct(allm.get('timeout', float('nan')))}, "
        f"kapsama %{_pct(allm.get('coverage', float('nan')))}",
        "", "## Ortama göre", "", marg("env", list(ENVS), "Ortam"),
        "", "## Ziyaret moduna göre", "", marg("visit", list(VISITS), "Ziyaret"),
        "", "## Ground'a göre", "", marg("ground", list(GROUNDS), "Ground"),
        "", "## Eşiğe göre", "", marg("thr", sorted({r['thr'] for r in rows}), "Eşik"),
        "", "## Drone sayısına göre", "", marg("uavs", sorted({r['uavs'] for r in rows}), "Drone"),
        "", "## Hedef sayısına göre", "", marg("goals", sorted({r['goals'] for r in rows}), "Hedef"),
        "",
    ]
    return "\n".join(out)


# ====================================================================== #
# Ana dongu                                                              #
# ====================================================================== #

def condition_budget(cond: Condition, scale: float, tcfg: "TrainerConfig") -> int:
    """Kosulun iterasyon basina adim butcesi (D23): kendi tipik siniriyla olcekli."""
    return max(int(tcfg.steps_min), int(round(scale * condition_scale(cond, tcfg.master_seed, tcfg.max_steps))))


def _plan_iteration(tcfg: TrainerConfig, t: int) -> Dict:
    """Iterasyon plani YALNIZCA config'ten turetilir (sureye bagli karar yok, D21)."""
    first = t == 0 and tcfg.budget_scale_first > 0
    if tcfg.episodes_per_condition > 0:
        return {"iteration": t, "budget_scale": 0.0, "episodes": int(tcfg.episodes_per_condition),
                "global_updates": int(tcfg.global_updates), "epsilon": tcfg.epsilon(t),
                "planned_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    return {"iteration": t,
            "budget_scale": float(tcfg.budget_scale_first if first else tcfg.budget_scale),
            "global_updates": int(tcfg.global_updates_first if (t == 0 and tcfg.global_updates_first > 0)
                                  else tcfg.global_updates),
            "epsilon": tcfg.epsilon(t),
            "planned_at": time.strftime("%Y-%m-%d %H:%M:%S")}


CALIB_STEPS = 1500


def _rebalance(tcfg: TrainerConfig, plan: Dict, worker_seconds: float, g: Dict, log) -> None:
    """Iterasyon 0'in GERCEK suresine gore beta ve global guncelleme sayisini BIR KEZ
    duzeltir (on kalibrasyon ~2 kat yaniliyordu: ε, yerel ogrenme isinmasi, kisa
    bolumler, kesilmeyen ilk bolum). Yeni degerler config.json'a yazilir; sonraki
    tum iterasyonlar bunlari kullanir. Ayni config ile egitim yine birebir tekrarlanir."""
    budget = tcfg.iteration_hours * 3600.0
    target_collect = budget * (1.0 - tcfg.global_share) * tcfg.workers
    beta0, g0 = float(plan["budget_scale"]), int(plan["global_updates"])
    ratio = target_collect / max(worker_seconds, 1e-6)
    beta1 = round(beta0 * ratio, 3)
    spu = float(g.get("seconds_per_update") or 0) or 1.0
    g1 = int(round(budget * tcfg.global_share / spu, -2))
    g1 = max(tcfg.global_updates_min, min(tcfg.global_updates_max, g1))
    tcfg.budget_scale_first, tcfg.global_updates_first = beta0, g0
    tcfg.budget_scale, tcfg.global_updates = beta1, g1
    tcfg.rebalanced = True
    tcfg.rebalance = {"iteration0_worker_hours": round(worker_seconds / 3600, 2),
                      "target_worker_hours": round(target_collect / 3600, 2),
                      "seconds_per_update": round(spu, 4), "beta0": beta0, "beta1": beta1,
                      "global_updates0": g0, "global_updates1": g1,
                      "at": time.strftime("%Y-%m-%d %H:%M:%S")}
    log(f"Butce gercek sureye gore BIR KEZ duzeltildi: beta {beta0} -> {beta1}, global guncelleme "
        f"{g0} -> {g1} (iterasyon 0: {worker_seconds / 3600 / tcfg.workers:.2f} sa toplama). Artik sabit.")


def calibrate(tcfg: TrainerConfig, runs_dir: str, log) -> Dict:
    """Butceyi BIR KEZ olcer: her (drone, hedef) cifti icin en agir ortamda adim
    basina sure (yerel ogrenme dahil) ve global guncelleme suresi. Sonuc
    config.json'a yazilir; egitim boyunca degismez."""
    import tempfile

    conds = tcfg.conditions()
    heavy_env = "duvarli_ruzgarli" if "duvarli_ruzgarli" in tcfg.envs else tcfg.envs[-1]
    probe = sorted({(c.uavs, c.goals) for c in conds})
    visit = "coklu" if "coklu" in tcfg.visits else tcfg.visits[0]
    ground = "var" if "var" in tcfg.grounds else tcfg.grounds[0]
    thr = sorted(tcfg.thresholds)[len(tcfg.thresholds) // 2]
    pconds = [Condition(heavy_env, thr, u, g, visit, ground) for u, g in probe]
    tmp_root = tempfile.mkdtemp(prefix="kalibrasyon_", dir=runs_dir)
    try:
        ptcfg = TrainerConfig.from_dict({**asdict(tcfg), "name": os.path.basename(tmp_root),
                                         "envs": [heavy_env], "visits": [visit], "grounds": [ground],
                                         "thresholds": [thr], "episodes_max": 50})
        paths = RunPaths(tmp_root)
        learner = Learner(AgentConfig.from_dict(tcfg.agent), seed=0)
        save_checkpoint(paths.latest, learner, {"iteration": -1})
        plan = {"budget_scale": 0.0, "global_updates": 0, "epsilon": 0.5}
        ptcfg.steps_min = CALIB_STEPS
        log(f"Kalibrasyon: {len(pconds)} kosul x {CALIB_STEPS} adim ({heavy_env}, {visit}, ground {ground}, esik {thr})...")
        ms = {}
        with _Pool(max_workers=tcfg.workers, initializer=_worker_init, initargs=(10,)) as ex:
            futs = [ex.submit(collect_condition, paths.root, 0, c.key, plan, asdict(ptcfg)) for c in pconds]
            for c, f in zip(pconds, futs):
                r = f.result()
                ms[(c.uavs, c.goals)] = r["t_episodes"] / max(r["steps"], 1)
        n_upd = 40
        g = global_phase(paths, ptcfg, 0, n_upd, lambda *_: None)
        sec_update = g["seconds"] / n_upd
    finally:
        shutil.rmtree(tmp_root, ignore_errors=True)
    # Kosullarin tipik sinirlari (paralel; deterministik). Adim maliyeti en agir
    # ortamda olculdu: tek ziyaret / ground yok kosullari daha ucuzdur (tahmin ust sinir).
    with _Pool(max_workers=tcfg.workers, initializer=_feat_init) as ex:
        scales = list(ex.map(_scale_job, [(c.key, tcfg.master_seed, tcfg.max_steps) for c in conds], chunksize=16))
    budget = tcfg.iteration_hours * 3600.0
    collect_s = budget * (1.0 - tcfg.global_share) * tcfg.workers
    # beta: sum_c max(steps_min, beta*L_c) * ms_c = collect_s  (ikiye bolme ile)
    def cost(beta: float) -> float:
        return sum(max(tcfg.steps_min, beta * L) * ms[(c.uavs, c.goals)] for c, L in zip(conds, scales))
    if cost(0.0) >= collect_s:
        raise SystemExit(
            f"Kalibrasyon: yalnizca taban butce (steps_min={tcfg.steps_min}) bile {cost(0.0) / tcfg.workers / 3600:.1f} "
            f"saat tutuyor (hedef {tcfg.iteration_hours} sa). Bilgisayar baska bir isle mesgulse (or. baska bir "
            "egitim) onu durdurup tekrar deneyin; degilse --iteration-hours'u artirin ya da izgarayi kucultun.")
    lo, hi = 0.0, 100.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if cost(mid) < collect_s else (lo, mid)
    beta = round(lo, 3)
    updates = int(budget * tcfg.global_share / max(sec_update, 1e-6))
    updates = max(tcfg.global_updates_min, min(tcfg.global_updates_max, int(round(updates, -2))))
    return {"budget_scale": beta, "global_updates": updates,
            "typical_limit_mean": round(float(np.mean(scales)), 1),
            "typical_limit_max": round(float(np.max(scales)), 1),
            "ms_per_step": {f"{u}x{g}": round(1000 * v, 3) for (u, g), v in ms.items()},
            "seconds_per_update": round(sec_update, 4), "workers": tcfg.workers,
            "measured_at": time.strftime("%Y-%m-%d %H:%M:%S")}


class _Pool:
    """ProcessPoolExecutor sarmalayici: kesintide (Ctrl+C / SIGTERM) bekleyen isleri
    iptal eder ve iscileri HEMEN sonlandirir (varsayilan davranis tum kuyrugu bekler)."""

    def __init__(self, **kw) -> None:
        self.ex = ProcessPoolExecutor(**kw)

    def __enter__(self) -> ProcessPoolExecutor:
        return self.ex

    def __exit__(self, exc_type, exc, tb) -> bool:
        if exc_type is None:
            self.ex.shutdown(wait=True)
            return False
        for proc in list((getattr(self.ex, "_processes", None) or {}).values()):
            try:
                proc.terminate()
            except Exception:
                pass
        self.ex.shutdown(wait=False, cancel_futures=True)
        return False


def _raise_interrupt(signum, frame):
    raise KeyboardInterrupt


def _start_caffeinate() -> Optional[subprocess.Popen]:
    if sys.platform != "darwin" or shutil.which("caffeinate") is None:
        return None
    try:
        # -i bosta uyku, -m disk uykusu, -s (AC'de) sistem uykusu engellenir.
        # Ekran kapanabilir. Kapak kapatilirsa macOS yine de uyur.
        proc = subprocess.Popen(
            ["caffeinate", "-ims", "-w", str(os.getpid())],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        time.sleep(0.3)
        return proc if proc.poll() is None else None
    except Exception:
        return None


def train(tcfg: TrainerConfig, runs_dir: str = "runs") -> None:
    paths = RunPaths(os.path.join(runs_dir, tcfg.name))
    ensure_dir(paths.root)
    log = Log(paths.log)
    if os.path.exists(paths.config):
        saved = TrainerConfig.from_dict(read_json(paths.config))
        # Devam ederken deney tanimi (izgara, ajan, butce) KAYITLI olandir;
        # yalnizca bu calismaya ozgu ayarlar komut satirindan alinir.
        saved.iterations_per_run = tcfg.iterations_per_run
        saved.workers = tcfg.workers
        tcfg = saved
    if tcfg.episodes_per_condition > 0:
        if tcfg.global_updates <= 0:
            tcfg.global_updates = DEFAULT_GLOBAL_UPDATES
        tcfg.rebalanced = True          # sabit bolum modunda zamana bagli ayar yok
    elif tcfg.budget_scale <= 0 or tcfg.global_updates <= 0:
        cal = calibrate(tcfg, os.path.dirname(paths.root) or ".", log)
        if tcfg.budget_scale <= 0:
            tcfg.budget_scale = cal["budget_scale"]
        if tcfg.global_updates <= 0:
            tcfg.global_updates = cal["global_updates"]
        tcfg.calibration = cal
        log(f"Butce sabitlendi: kosul basina {tcfg.budget_scale} x tipik bolum siniri adim, "
            f"iterasyon basina {tcfg.global_updates:,} global guncelleme (config.json).")
    write_json(paths.config, asdict(tcfg))
    state = read_json(paths.state, {"completed_iterations": 0, "history": [], "runs": []})
    state["runs"].append({"started": time.strftime("%Y-%m-%d %H:%M:%S"), **code_version(), **environment_info()})
    write_json(paths.state, state)

    conds = sorted(tcfg.conditions(), key=lambda c: -c.cost_hint())
    if not os.path.exists(paths.latest):
        learner = Learner(AgentConfig.from_dict(tcfg.agent), seed=_seed(tcfg.master_seed, tcfg.seed, "init"))
        save_checkpoint(paths.latest, learner, {"iteration": -1})
        log(f"Yeni global model olusturuldu ({sum(p.numel() for p in learner.online.parameters()):,} parametre).")

    signal.signal(signal.SIGTERM, _raise_interrupt)   # kapanma vb. -> Ctrl+C gibi
    signal.signal(signal.SIGINT, signal.default_int_handler)
    caf = _start_caffeinate()
    if caf is not None:
        log(f"Uyku engeli etkin (caffeinate pid {caf.pid}). Ekran kapanabilir; kapagi KAPATMAYIN.")
    elif sys.platform == "darwin":
        log("UYARI: caffeinate baslatilamadi; Mac uykuya gecerse egitim duraklar (veri bozulmaz).")
    start_t = state["completed_iterations"]
    stop_t = min(tcfg.iterations_total, start_t + tcfg.iterations_per_run)
    log(f"Kosu '{tcfg.name}' (tohum {tcfg.seed}): iterasyon {start_t} -> {stop_t - 1} "
        f"(toplam hedef {tcfg.iterations_total}), {len(conds)} kosul, {tcfg.workers} isci")
    try:
        for t in range(start_t, stop_t):
            it_t0 = time.time()
            plan = read_json(paths.it(t, "plan.json"))
            if plan is None:
                plan = _plan_iteration(tcfg, t)
                write_json(paths.it(t, "plan.json"), plan)
            bud = (f"kosul basina {plan['episodes']} bolum (iterasyona ve tohuma ozgu dunyalar)" if plan.get("episodes")
                   else f"butce {plan['budget_scale']} x tipik sinir")
            log(f"=== Iterasyon {t}: {bud}, eps {plan['epsilon']:.3f}, "
                f"{plan['global_updates']} global guncelleme ===")

            # 1) Toplama
            todo = [c for c in conds if not os.path.exists(paths.it(t, c.folder, "episodes.parquet"))]
            done_prev = len(conds) - len(todo)
            worker_seconds = 0.0
            stats_path = paths.it(t, "collect_stats.json")
            prev_stats = read_json(stats_path, {"worker_seconds": 0.0})
            worker_seconds = float(prev_stats["worker_seconds"]) if done_prev else 0.0
            if todo:
                log(f"  toplama: {len(todo)} kosul (tamamlanmis {done_prev})")
                tc0 = time.time()
                last = tc0
                with _Pool(max_workers=tcfg.workers, initializer=_worker_init, initargs=(10,)) as ex:
                    futs = {ex.submit(collect_condition, paths.root, t, c.key, plan, asdict(tcfg)): c for c in todo}
                    finished = 0
                    pending = set(futs)
                    while pending:
                        done, pending = wait(pending, timeout=60, return_when=FIRST_COMPLETED)
                        for f in done:
                            r = f.result()
                            worker_seconds += r["seconds"]
                            finished += 1
                            with open(paths.it(t, "collect_times.jsonl"), "a") as fh:
                                fh.write(json.dumps(r) + "\n")
                        write_json(stats_path, {"worker_seconds": worker_seconds})
                        if time.time() - last > 300 or not pending:
                            last = time.time()
                            el = time.time() - tc0
                            eta = el / max(finished, 1) * (len(todo) - finished)
                            log(f"  toplama: {finished}/{len(todo)} kosul, {el / 60:.1f} dk, kalan ~{eta / 60:.0f} dk")

            # 2) Global ogrenme
            gpath = paths.it(t, "global.json")
            g = read_json(gpath)
            if g is None:
                _, ex = load_checkpoint(paths.latest, with_optimizer=False)
                if ex.get("iteration") == t and ex.get("global"):
                    g = ex["global"]           # guncelleme zaten uygulanmis (kesinti), tekrar etme
                    log("  global: bu iterasyonun guncellemesi zaten uygulanmis; ozet checkpoint'ten alindi.")
                else:
                    g = global_phase(paths, tcfg, t, plan["global_updates"], log)
                write_json(gpath, g)
            log(f"  global: {g['updates']} guncelleme, {g['seconds'] / 60:.1f} dk, kayip {g['loss_mean']:.4f}")
            # Pencereden cikan iterasyonun gecisleri artik kullanilmaz (karar kaydindan
            # yeniden uretilebilirler); disk icin silinir.
            old_t = t - tcfg.replay_window + 1
            if old_t >= 0:
                for c in conds:
                    p = paths.it(old_t, c.folder, "transitions.npz")
                    if os.path.exists(p):
                        os.remove(p)

            # 3) Ozet
            rows = aggregate_iteration(paths, tcfg, t)
            old = read_parquet(paths.progress) if os.path.exists(paths.progress) else []
            old = [r for r in old if r["iteration"] != t]
            write_parquet(paths.progress, old + rows)
            write_text(paths.it(t, "ozet.md"), iteration_report(t, rows, plan, g))
            export_iteration(paths, tcfg, t, log)
            state["history"] = [h for h in state["history"] if h["iteration"] != t] + [{
                "iteration": t, "episodes": int(sum(r["episodes"] for r in rows)),
                "collect_worker_seconds": worker_seconds, "weights_sha256": g.get("weights_sha256"),
                "global_updates": g["updates"], "global_seconds_per_update": g["seconds_per_update"],
                "wall_seconds": time.time() - it_t0,
                "success": float(np.mean([r["success"] for r in rows])) if rows else float("nan"),
                "coverage": float(np.mean([r["coverage"] for r in rows])) if rows else float("nan"),
            }]
            state["completed_iterations"] = t + 1
            write_json(paths.state, state)
            if t == 0 and not tcfg.rebalanced:
                _rebalance(tcfg, plan, worker_seconds, g, log)
                write_json(paths.config, asdict(tcfg))
            h = state["history"][-1]
            log(f"=== Iterasyon {t} bitti: basari %{_pct(h['success'])}, kapsama %{_pct(h['coverage'])}, "
                f"sure {h['wall_seconds'] / 3600:.2f} sa ===")
    except KeyboardInterrupt:
        log("Durduruldu (Ctrl+C). Ayni komutla kaldigi yerden devam eder.")
        raise SystemExit(130)
    finally:
        if caf is not None:
            caf.terminate()
    done = state["completed_iterations"]
    if done >= tcfg.iterations_total:
        log(f"Egitim tamamlandi: {done} iterasyon.")
    else:
        log(f"Bu calisma bitti ({done}/{tcfg.iterations_total}). Devam icin ayni komutu tekrar calistirin: "
            f"python train.py --name {tcfg.name}")
