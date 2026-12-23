"""
Sure butceli cevrimici egitim + gorulmemis dunyalarda test (D34, 19 Aralik 2026, kullanici karari).

Neden (mufredat_v3 / D32 olcumlerinden):
  * "%80'e ulasana kadar" kapisi sureyi garanti etmiyor (bir kosul 30 dk yakabiliyor) ve
    gecildigi an durmak basariyi iyimser gosteriyor (gecilen kosullarin tekrar basarisi
    %97 -> %47-67 dustu).
  * FIFO hafiza: takilinan kosulun binlerce basarisiz bolumu eski becerileri siliyordu.

Akis (TEK model, TEK Q, e sabit):
  0. BASLANGIC: onceden egitilmis agirliklar (asama A = mufredat_v3) islevi koruyarak
     genisletilir (zincir oznitelikleri; reinforcementagent.widen_learner). Kaynak dosyanin
     SHA-256'si kaydedilir (soy agaci: docs/EGITIM_SOYAGACI.md).
  1. TARAMA: 1280 kosulun her biri kolaydan zora `sweep_episodes` kez oynanir (her kosul icin
     ilk basari tahmini; ayni zamanda tum kosullardan hafizaya dengeli deneyim).
  2. ODAKLI EGITIM: her bolumun kosulu, agirlik w_c = floor + 4 s_c (1 - s_c) ile cekilir;
     s_c = (son `window` bolumdeki basari + 1) / (n + 2) (Beta(1,1) sonrasi). Ne cozulmus
     (s ~ 1) ne umutsuz (s ~ 0) kosullar en cok pay alir: "orta zorluk" ilkesi (Florensa ve
     ark. 2018 GoalGAN; Jiang ve ark. 2021 Prioritized Level Replay). floor her kosulun
     tekrar edilmesini garanti eder (unutmaya karsi).
  3. Hafiza: kosul grubu basina kotali, grup icinde rezervuar (StratifiedReplay).
     Grup = ziyaret|ground|esik|drone|hedef (ortam haric: dort ortam ayni basarida, D32 olcumu).
  4. `train_hours` dolunca egitim durur; `eval_hours` boyunca BENCH dunyalarinda (egitimde
     hic kullanilmayan bolum) e = 0, ogrenme yok, tur tur: tur p'de 1280 kosulun her biri
     bench/p dunyasinda bir kez. Yeni tur, kalan sure bir onceki turun suresine yetiyorsa baslar.

Dunyalar: egitim build_world("train", bolum_no, world_master) -- world_master daha once
hicbir kosuda kullanilmamis (2026-2028 ana_s*, 3030 mufredat_v3). Test build_world("bench", p,
bench_master): egitim bolumuyle SHA-256 tohum uzayi ayri (D5).

Tekrarlanabilirlik: turdaki bolumler sabit tohumlarla oynanir, sonuclar gonderim sirasiyla
islenir, ogrenici deterministiktir. Yalnizca durma ani duvar saatine bagli; kaydedilen tur
sayisi `max_rounds` ile verilirse ayni egitim birebir tekrar uretilir.
Kesinti: model + durum her `checkpoint_minutes` dakikada kaydedilir; ayni komut kaldigi yerden
devam eder (hafiza bos baslar; durum.json'a not edilir).

Ciktilar: runs/<isim>/
    config.json, durum.json, egitim.log, soy.json (baslangic agirliklarinin kaynagi ve ozeti)
    model/latest.pt, model/saat_XX.pt (her 4 saatte), model/final.pt
    bolumler.csv   her egitim bolumu bir satir
    test.csv       her test bolumu bir satir (bench, e = 0)
    sonuc.md       test ozeti (kirilimlar)
"""

from __future__ import annotations

import collections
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

from algorithms.reinforcementagent import (AgentConfig, Learner, StratifiedReplay, load_checkpoint,
                                           save_checkpoint, widen_learner)
from experiments.conditions import ENV_LABELS, Condition, all_conditions
from experiments.mufredat import EP_FIELDS, Log, _append_csv, _init_worker, _seed, _start_caffeinate, \
    _weights, difficulty_order, play
from experiments.storage import ensure_dir, read_json, write_json, write_text
from experiments.timeout import HARD_CAP


def _agent_v4() -> Dict:
    return AgentConfig(reward_version=3, chain_features=True, n_step=5, v3_tension=0.0,
                       v3_tension_from=0.8).to_dict()


@dataclass
class BudgetConfig:
    name: str
    init_from: str = "runs/mufredat_v3/model/latest.pt"   # asama A agirliklari ("" = sifirdan)
    seed: int = 0
    world_master: int = 4040          # YENI egitim dunyalari (daha once kullanilmadi)
    bench_master: int = 2026          # test: bench bolumu (egitimde hic gorulmedi)
    workers: int = 8
    epsilon: float = 0.05
    train_hours: float = 38.0
    eval_hours: float = 2.0
    sweep_episodes: int = 4
    window: int = 20
    floor: float = 0.15
    replay_capacity: int = 300_000
    warmup: int = 2000
    train_every: int = 8
    checkpoint_minutes: float = 15.0
    snapshot_hours: float = 4.0
    max_rounds: int = 0               # >0: tam bu kadar egitim turu (tekrar uretim icin)
    agent: Dict = field(default_factory=_agent_v4)

    @classmethod
    def from_dict(cls, d: Dict) -> "BudgetConfig":
        names = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in names})


def group_key(c: Condition) -> str:
    return f"{c.visit}|{c.ground}|{c.thr}|{c.uavs}|{c.goals}"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def evaluate(weights_path: str, stamp: int, cond_key: str, world_index: int, bench_master: int) -> Dict:
    """Bench dunyasinda bir test bolumu: e = 0, ogrenme yok."""
    from algorithms.model import DroneDQNAlgorithm
    from experiments.episode import make_engine, run_episode
    from simulation_core.worlds import build_world

    learner = _weights(weights_path, stamp)
    cond = Condition.from_key(cond_key)
    alg = DroneDQNAlgorithm(learner=learner, training=False, epsilon=0.0, seed=0)
    world = build_world("bench", world_index, bench_master)
    t0 = time.perf_counter()
    res = run_episode(make_engine(cond), alg, world, cond, hard_cap=HARD_CAP, reward_cfg=learner.cfg)
    row = {k: res.row[k] for k in ("end", "success", "disconnect", "timeout", "steps", "visited", "coverage",
                                    "max_steps", "decision_changes", "zone_steps", "wall_hits")}
    row["seconds"] = round(time.perf_counter() - t0, 3)
    return row


TEST_FIELDS = ["pass", "cond", "env", "visit", "ground", "thr", "uavs", "goals", "world_index", "end", "success",
               "disconnect", "timeout", "steps", "max_steps", "visited", "coverage", "decision_changes",
               "zone_steps", "wall_hits", "seconds"]
B_FIELDS = EP_FIELDS + ["phase", "weight"]


# ---------------------------------------------------------------------- #
def _init_learner(b: BudgetConfig, agent: AgentConfig, root: str, log) -> Learner:
    if not b.init_from:
        log("Baslangic: SIFIRDAN (init_from bos).")
        write_json(os.path.join(root, "soy.json"), {"init": None})
        return Learner(agent, seed=_seed(b.seed, "init"))
    src, extra = load_checkpoint(b.init_from, with_optimizer=True)
    learner = widen_learner(src, agent)
    info = {"init_from": b.init_from, "sha256": sha256_file(b.init_from), "source_extra": extra,
            "source_updates": src.updates, "source_config": src.cfg.to_dict(),
            "widened_obs_dim": [src.cfg.obs_dim, agent.obs_dim],
            "note": "Islevi koruyan genisletme: yeni gozlem sutunlarinin ilk katman agirliklari sifir "
                    "(Net2Net). Baslangicta Q(s,a) kaynak modelle aynidir (tests/test_d34.py)."}
    src_run = os.path.dirname(os.path.dirname(b.init_from))
    for name in ("config.json", "durum.json"):
        p = os.path.join(src_run, name)
        if os.path.exists(p):
            d = read_json(p)
            if name == "durum.json":
                d = {"episode": d.get("episode"), "round": d.get("round"), "stage": d.get("stage"),
                     "runs": d.get("runs")}
            info["source_" + name.split(".")[0]] = d
    write_json(os.path.join(root, "soy.json"), info)
    log(f"Baslangic: {b.init_from} (sha256 {info['sha256'][:12]}..., {src.updates} guncelleme), "
        f"gozlem {src.cfg.obs_dim} -> {agent.obs_dim} sifir agirlikla genisletildi.")
    return learner


def _weights_of(state: Dict, order: List[Condition], b: BudgetConfig) -> np.ndarray:
    w = np.empty(len(order))
    for i, c in enumerate(order):
        h = state["hist"].get(c.key, [])
        s = (sum(h) + 1.0) / (len(h) + 2.0)
        w[i] = b.floor + 4.0 * s * (1.0 - s)
    return w


def _report(root: str, b: BudgetConfig) -> None:
    path = os.path.join(root, "test.csv")
    if not os.path.exists(path):
        return
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    if not rows:
        return

    def table(title, keyf, label):
        d = collections.defaultdict(list)
        for r in rows:
            d[keyf(r)].append(r)
        L = [f"### {title}", "", f"| {label} | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Koşul ≥%80 |",
             "|---|---|---|---|---|---|"]

        def sk(k):
            return [int(x) if str(x).isdigit() else str(x) for x in (k if isinstance(k, tuple) else (k,))]

        for k in sorted(d, key=sk):
            v = d[k]
            per = collections.defaultdict(list)
            for r in v:
                per[r["cond"]].append(int(r["success"]))
            ok = sum(1 for x in per.values() if np.mean(x) >= 0.8)
            L.append(f"| {k if not isinstance(k, tuple) else ' / '.join(map(str, k))} | {len(v)} | "
                     f"{100 * np.mean([int(r['success']) for r in v]):.1f} | "
                     f"{100 * np.mean([int(r['disconnect']) for r in v]):.1f} | "
                     f"{100 * np.mean([int(r['timeout']) for r in v]):.1f} | {ok}/{len(per)} |")
        return L + [""]

    n_pass = len({r["pass"] for r in rows})
    succ = np.mean([int(r["success"]) for r in rows])
    L = [f"# Test sonucu: {b.name}", "",
         f"_Bench dünyaları (eğitimde hiç görülmedi), ε = 0, öğrenme yok. {len(rows)} bölüm, {n_pass} tur "
         f"(tur p: her koşul bench/p dünyasında bir kez)._", "",
         f"**Genel başarı: %{100 * succ:.1f}**", ""]
    L += table("Ortam", lambda r: ENV_LABELS.get(r["env"], r["env"]), "Ortam")
    L += table("Ziyaret", lambda r: r["visit"], "Ziyaret")
    L += table("Ground × eşik", lambda r: (r["ground"], r["thr"]), "Ground / eşik")
    L += table("Drone × hedef", lambda r: (r["uavs"], r["goals"]), "Drone / hedef")
    L += table("Ziyaret × ground", lambda r: (r["visit"], r["ground"]), "Ziyaret / ground")
    write_text(os.path.join(root, "sonuc.md"), "\n".join(L) + "\n")


# ---------------------------------------------------------------------- #
def run(b: BudgetConfig, runs_dir: str = "runs") -> None:
    import torch

    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    root = os.path.join(runs_dir, b.name)
    ensure_dir(os.path.join(root, "model"))
    log = Log(os.path.join(root, "egitim.log"))
    cfg_path = os.path.join(root, "config.json")
    if os.path.exists(cfg_path):
        saved = BudgetConfig.from_dict(read_json(cfg_path))
        saved.workers = b.workers
        b = saved
    write_json(cfg_path, asdict(b))
    agent = AgentConfig.from_dict(b.agent)
    order = difficulty_order(all_conditions())
    keys = [c.key for c in order]
    state_path = os.path.join(root, "durum.json")
    state = read_json(state_path, {"phase": "train", "round": 0, "episode": 0, "train_seconds": 0.0,
                                   "eval_seconds": 0.0, "eval_pass": 0, "hist": {}, "plays": {},
                                   "snapshots": 0, "runs": []})
    state["runs"].append({"started": time.strftime("%Y-%m-%d %H:%M:%S"), "round": state["round"],
                          "phase": state["phase"],
                          "note": "ilk calisma" if state["round"] == 0 else "devam: hafiza bos basladi"})
    latest = os.path.join(root, "model", "latest.pt")
    if os.path.exists(latest):
        learner, _ = load_checkpoint(latest, with_optimizer=True)
    else:
        learner = _init_learner(b, agent, root, log)
        save_checkpoint(latest, learner, {"round": 0})
    if learner.cfg != agent:
        raise ValueError("Kayitli model yapilandirmasi config.json ile uyusmuyor")
    weights_path = os.path.join(root, "model", "oyuncu.pt")
    replay = StratifiedReplay(b.replay_capacity, seed=_seed(b.seed, "replay", state["round"]))
    rng = random.Random(_seed(b.seed, "central", state["round"]))
    write_json(state_path, state)
    sweep = [k for k in keys for _ in range(b.sweep_episodes)]

    signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    caf = _start_caffeinate()
    log(f"Basladi ({state['phase']}): {len(order)} kosul, tur {state['round']}, {b.workers} isci, e {b.epsilon}, "
        f"egitim {b.train_hours} sa + test {b.eval_hours} sa, n-step {agent.n_step}, gerginlik {agent.v3_tension}, "
        f"zincir oznitelikleri {agent.chain_features}, dunyalar train/{b.world_master}. "
        + ("Uyku engeli etkin (caffeinate). KAPAGI KAPATMAYIN." if caf else "UYARI: caffeinate yok."))

    def save(tag: str = "") -> None:
        save_checkpoint(latest + ".new", learner, {"round": state["round"], "episode": state["episode"]})
        os.replace(latest + ".new", latest)
        write_json(state_path, state)
        if tag:
            log(tag)

    seg_box = {"t": None}
    try:
        with ProcessPoolExecutor(max_workers=b.workers, initializer=_init_worker) as ex:
            # ---------------- egitim ---------------- #
            if state["phase"] == "train":
                seg = seg_box["t"] = time.time()
                last_ck = last_log = seg
                win = collections.deque(maxlen=2000)
                while True:
                    elapsed = state["train_seconds"] + (time.time() - seg)
                    if b.max_rounds > 0 and state["round"] >= b.max_rounds:
                        break
                    if b.max_rounds <= 0 and elapsed >= 3600 * b.train_hours:
                        break
                    stamp = state["round"]
                    save_checkpoint(weights_path, learner, {"round": stamp}, with_optimizer=False)
                    weights = None
                    jobs = []
                    for i in range(b.workers):
                        gidx = state["episode"] + i
                        if gidx < len(sweep):
                            key, phase, wgt = sweep[gidx], "tarama", 1.0
                        else:
                            if weights is None:
                                weights = _weights_of(state, order, b)
                            rr = random.Random(_seed(b.seed, "pick", gidx))
                            j = rr.choices(range(len(order)), weights=weights)[0]
                            key, phase, wgt = keys[j], "odak", float(weights[j])
                        jobs.append((gidx, key, phase, wgt))
                    futs = [ex.submit(play, weights_path, stamp, key, gidx, b.world_master, b.epsilon,
                                      _seed(b.seed, "explore", gidx)) for gidx, key, _, _ in jobs]
                    rows = []
                    new_t = 0
                    for (gidx, key, phase, wgt), f in zip(jobs, futs):
                        out = f.result()
                        c = Condition.from_key(key)
                        gk = group_key(c)
                        for t in out["transitions"]:
                            replay.append(t, gk)
                        new_t += len(out["transitions"])
                        h = state["hist"].setdefault(key, [])
                        h.append(int(out["row"]["success"]))
                        del h[:-b.window]
                        state["plays"][key] = state["plays"].get(key, 0) + 1
                        win.append(int(out["row"]["success"]))
                        rows.append({**out["row"], "episode": gidx, "round": stamp, "stage": keys.index(key),
                                     "cond": key, "review": 0, "env": c.env, "visit": c.visit, "ground": c.ground,
                                     "thr": c.thr, "uavs": c.uavs, "goals": c.goals, "world_index": gidx,
                                     "epsilon": b.epsilon, "phase": phase, "weight": round(wgt, 4)})
                    n_upd = new_t // b.train_every if len(replay) >= max(b.warmup, agent.batch_size) else 0
                    for _ in range(n_upd):
                        learner.train_batch(replay.sample(agent.batch_size, rng))
                    for r in rows:
                        r["updates"] = learner.updates
                    _append_csv(os.path.join(root, "bolumler.csv"), B_FIELDS, rows)
                    state["episode"] += b.workers
                    state["round"] += 1
                    now = time.time()
                    if now - last_log > 300:
                        last_log = now
                        el = state["train_seconds"] + (now - seg)
                        solved = sum(1 for k in keys if len(state["hist"].get(k, [])) >= 4
                                     and np.mean(state["hist"][k]) >= 0.8)
                        seen = sum(1 for k in keys if state["plays"].get(k))
                        ph = "tarama" if state["episode"] < len(sweep) else "odak"
                        log(f"  [{ph}] {el / 3600:.2f}/{b.train_hours} sa, tur {state['round']}, bolum "
                            f"{state['episode']}, son {len(win)} bolum basari %{100 * np.mean(win):.0f}, "
                            f"gorulen kosul {seen}/1280, son {b.window}'de >=%80: {solved}, hafiza {len(replay)} "
                            f"({len(replay.buckets)} grup), guncelleme {learner.updates}")
                    if now - last_ck > 60 * b.checkpoint_minutes:
                        state["train_seconds"] += now - seg
                        seg = seg_box["t"] = now
                        last_ck = now
                        save()
                        k = int(state["train_seconds"] // (3600 * b.snapshot_hours))
                        if k > state["snapshots"]:
                            state["snapshots"] = k
                            save_checkpoint(os.path.join(root, "model", f"saat_{int(k * b.snapshot_hours):02d}.pt"),
                                            learner, {"round": state["round"]}, with_optimizer=False)
                state["train_seconds"] += time.time() - seg
                seg_box["t"] = None
                state["phase"] = "eval"
                save_checkpoint(os.path.join(root, "model", "final.pt"), learner,
                                {"round": state["round"], "episode": state["episode"]}, with_optimizer=False)
                save(f"Egitim bitti: {state['train_seconds'] / 3600:.2f} sa, {state['round']} tur, "
                     f"{state['episode']} bolum, {learner.updates} guncelleme. Test basliyor (bench, e 0).")

            # ---------------- test ---------------- #
            if state["phase"] == "eval":
                final = os.path.join(root, "model", "final.pt")
                stamp = -1
                last_pass = None
                while True:
                    p = state["eval_pass"]
                    left = 3600 * b.eval_hours - state["eval_seconds"]
                    if p > 0 and (left <= 0 or (last_pass is not None and last_pass > left)):
                        break
                    t0 = time.time()
                    results = ex.map(evaluate, [final] * len(keys), [stamp] * len(keys), keys,
                                     [p] * len(keys), [b.bench_master] * len(keys), chunksize=4)
                    rows = []
                    for key, r in zip(keys, results):
                        c = Condition.from_key(key)
                        rows.append({**r, "pass": p, "cond": key, "env": c.env, "visit": c.visit,
                                     "ground": c.ground, "thr": c.thr, "uavs": c.uavs, "goals": c.goals,
                                     "world_index": p})
                    _append_csv(os.path.join(root, "test.csv"), TEST_FIELDS, rows)
                    last_pass = time.time() - t0
                    state["eval_seconds"] += last_pass
                    state["eval_pass"] = p + 1
                    write_json(state_path, state)
                    _report(root, b)
                    log(f"Test turu {p + 1}: {len(rows)} bolum, basari %{100 * np.mean([r['success'] for r in rows]):.1f}, "
                        f"{last_pass / 60:.1f} dk")
                state["phase"] = "done"
                write_json(state_path, state)
                _report(root, b)
                log(f"Bitti. Rapor: {os.path.join(root, 'sonuc.md')}")
    except KeyboardInterrupt:
        if state["phase"] == "train":
            if seg_box["t"] is not None:
                state["train_seconds"] += time.time() - seg_box["t"]
            save()
        log("Durduruldu (Ctrl+C). Ayni komutla kaldigi yerden devam eder.")
        raise SystemExit(130)
    finally:
        if caf is not None:
            caf.terminate()
