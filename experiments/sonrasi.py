"""
Egitim sonrasi kosusu (15 Aralik 2026 plani; bkz.
egitimbitimikosusu/TEK_HAFIZADA_BIRLESTIRILIP_AYNI_ORTAMI_30_KERE_KOSTURMANIN_SONUCLARI.md).

Asamalar (hepsi kaldigi yerden devam eder):
  0) BEKLE    : ana_s0, ana_s1, ana_s2 25/25 bitene ve train.py kapanana kadar bekler.
  1) DAMITMA  : 3 tohumun son modeli (model_iter_0024.pt) ogretmendir. Ogretmen
                toplulugu (Q ortalamasi, e=0.05) 1280 egitim kosulunda bolum oynar;
                durumlar kaydedilir. Ayni mimarideki ogrenci DQN, her durumda
                ogretmenlerin 5 bilesenli Q ortalamasini taklit eder (smooth L1).
                Damitma dunyalari: train bolumu, indeks 900000+ (egitimde kullanilmadi).
  2) DUNYALAR : 768 kosulun her birine 1 sabit dunya: build_world("train", k, 20261215).
                Egitim (3 tohum), bench ve damitma dunyalariyla parmak izi cakismasi
                denetlenir; cakisma varsa kosu durur.
  3) 30 TUR   : tur = 768 kosulun her biri 1 bolum, hep AYNI dunyada; e = 0.05 sabit.
                TEK model: toplama sirasinda yerel ogrenme yok (kopya yok); tur sonunda
                global guncelleme (egitimle ayni DQN, ayni oduller, ayni ornekleme;
                son 3 turun gecisleri, 1800 guncelleme ~ egitimdeki bolum basina oran).
  4) RAPOR    : bolumler/tur_XX.parquet+csv, ozet tablolar, ana md dosyasinin
                "Sonuclar" bolumu.

Butun calisan egitim dosyalarina (training.py, worlds.py, ...) DOKUNMAZ; yalnizca
onlarin fonksiyonlarini cagirir.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import signal
import subprocess
import time
from concurrent.futures import FIRST_COMPLETED, wait
from dataclasses import asdict
from typing import Dict, List, Optional

import numpy as np

from algorithms.reinforcementagent import (
    GOAL_SET_DIM, UAV_SET_DIM, AgentConfig, Learner, _pad, load_checkpoint, save_checkpoint,
)
from experiments.conditions import Condition, all_conditions
from experiments.episode import make_engine, run_episode
from experiments.recording import ConditionRecorder
from experiments.storage import ensure_dir, read_json, read_parquet, write_json, write_parquet, write_text
from experiments.timeout import HARD_CAP
from experiments.training import (
    WORLDS_PER_ITERATION, Log, RunPaths, TrainerConfig, TransitionPool, _Pool, _feat_init,
    _seed, _start_caffeinate, _weights_hash, aggregate_iteration, featurize, global_phase,
    iteration_report,
)
from simulation_core.worlds import build_world

# ---------------------------------------------------------------------- #
# Sabitler (plan)                                                        #
# ---------------------------------------------------------------------- #
ROOT_NAME = "egitimbitimikosusu"
TEACHER_RUNS = ("ana_s0", "ana_s1", "ana_s2")
TEACHER_ITER = 24
TRAIN_ITERATIONS = 25
TRAIN_EPISODES = 6
TRAIN_MASTER = 2026

POST_MASTER = 20261215            # 768 sabit dunyanin kaynagi
POST_UAVS = [3, 5, 10]
POST_GOALS = [1, 5, 10, 20]
POST_THRESHOLDS = [50, 100, 200, 500]
TOURS = 30
EPSILON = 0.05
GLOBAL_UPDATES = 1800             # 18000 / 7680 bolum x 768 bolum
REPLAY_WINDOW = 3

DISTILL_BASE = 900_000            # damitma dunyalari: train/(900000 + j), master 2026
DISTILL_EPISODES = 2              # kosul basina (ogrenme verisi)
DISTILL_VAL_INDEX = 900_100       # dogrulama: ayri dunya, kosul basina 1 bolum
DISTILL_CAP = 600                 # kosul basina kaydedilen durum
DISTILL_UPDATES = 15_000
DISTILL_BATCH = 256
BENCH_CHECK = 2000                # cakisma denetimi: bench 0..1999

CODE_DIRS = ("algorithms", "experiments", "simulation_core")


def _sha_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def code_hashes(project: str) -> Dict[str, str]:
    out = {}
    for d in CODE_DIRS:
        for name in sorted(os.listdir(os.path.join(project, d))):
            if name.endswith(".py"):
                out[f"{d}/{name}"] = _sha_file(os.path.join(project, d, name))[:16]
    for extra in ("egitim_sonrasi.py",):
        p = os.path.join(project, extra)
        if os.path.exists(p):
            out[extra] = _sha_file(p)[:16]
    return out


def post_conditions() -> List[Condition]:
    from experiments.conditions import ENVS, GROUNDS, VISITS
    return all_conditions(list(ENVS), POST_THRESHOLDS, POST_UAVS, POST_GOALS, list(VISITS), list(GROUNDS))


def post_world_index(conds: List[Condition]) -> Dict[str, int]:
    """Kosul -> sabit dunya indeksi (anahtara gore sirali, 0..767)."""
    return {c.key: i for i, c in enumerate(sorted(conds, key=lambda c: c.key))}


# ---------------------------------------------------------------------- #
# Ogretmen toplulugu                                                     #
# ---------------------------------------------------------------------- #
class Ensemble:
    """DroneDQNAlgorithm icin learner yerine: Q = ogretmenlerin ortalamasi."""

    def __init__(self, members: List[Learner]) -> None:
        self.members = members
        self.cfg = members[0].cfg
        self.updates = 0
        self.last_loss = None

    def q_flat(self, *a) -> np.ndarray:
        return np.mean([m.q_flat(*a) for m in self.members], axis=0)


_TEACHERS: Dict = {}


def _teachers(paths: List[str]) -> Ensemble:
    key = tuple(paths)
    if key not in _TEACHERS:
        _TEACHERS.clear()
        _TEACHERS[key] = Ensemble([load_checkpoint(p, with_optimizer=False)[0] for p in paths])
    return _TEACHERS[key]


def distill_collect(root: str, cond_key: str, teacher_paths: List[str], val: bool) -> Dict:
    """Topluluk politikasiyla (e=0.05) bolum oynar, durumlari kaydeder."""
    from algorithms.model import DroneDQNAlgorithm

    ens = _teachers(teacher_paths)
    cond = Condition.from_key(cond_key)
    t = 1 if val else 0
    alg = DroneDQNAlgorithm(learner=ens, training=False, epsilon=EPSILON,
                            seed=_seed(TRAIN_MASTER, "distill", t, cond_key))
    rec = ConditionRecorder(cap=DISTILL_CAP, seed=_seed(TRAIN_MASTER, "distill-res", t, cond_key))
    alg.recorder = rec
    engine = make_engine(cond)
    indices = [DISTILL_VAL_INDEX] if val else [DISTILL_BASE + j for j in range(DISTILL_EPISODES)]
    for j, widx in enumerate(indices):
        world = build_world("train", widx, TRAIN_MASTER)
        rec.begin_episode(iteration=t, episode=j, world_index=world.index)
        res = run_episode(engine, alg, world, cond, hard_cap=HARD_CAP, reward_cfg=ens.cfg,
                          extra={"iteration": t, "episode": j, "epsilon": EPSILON})
        rec.end_episode(res.row, res.trajectory)
    return rec.write(RunPaths(root).it(t, cond.folder))


def _state_batch(batch, cfg: AgentConfig):
    import torch

    obs = np.stack([b.obs for b in batch]).astype(np.float32)
    gset, gmask = _pad([b.gset for b in batch], GOAL_SET_DIM)
    uset, umask = _pad([b.uset for b in batch], UAV_SET_DIM)
    cands, cmask = _pad([b.cands for b in batch], cfg.cand_dim)
    return tuple(torch.as_tensor(x) for x in (obs, gset, gmask, uset, umask, cands, cmask))


def distill_train(root: str, teacher_paths: List[str], student_out: str, workers: int, log) -> Dict:
    import torch
    import torch.nn.functional as F

    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    paths = RunPaths(root)
    conds = all_conditions()
    teachers = [load_checkpoint(p, with_optimizer=False)[0] for p in teacher_paths]
    cfg = teachers[0].cfg
    for tl in teachers[1:]:
        if tl.cfg != cfg:
            raise SystemExit("Ogretmenlerin ajan yapilandirmasi farkli; damitma yapilamaz.")
    student = Learner(cfg, seed=_seed(TRAIN_MASTER, "student"))
    opt = torch.optim.AdamW(student.online.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    pool_tr = TransitionPool(paths, conds, 0, 1)
    pool_va = TransitionPool(paths, conds, 1, 1)
    log(f"Damitma: {pool_tr.total:,} ogrenme durumu, {pool_va.total:,} dogrulama durumu, "
        f"{DISTILL_UPDATES} guncelleme")
    rng = np.random.default_rng(_seed(TRAIN_MASTER, "distill-sample"))
    rng_va = np.random.default_rng(_seed(TRAIN_MASTER, "distill-val"))

    def targets(x):
        with torch.no_grad():
            return torch.stack([tl.online(*x[:6]) for tl in teachers]).mean(0)   # (B,C,5)

    def loss_of(q, y, cmask):
        per = F.smooth_l1_loss(q, y, reduction="none").sum(-1)                  # (B,C)
        return (per * cmask).sum() / cmask.sum()

    def agree(q, y, cmask):
        qs = q.sum(-1).masked_fill(~cmask, float("-inf")).argmax(1)
        ys = y.sum(-1).masked_fill(~cmask, float("-inf")).argmax(1)
        return float((qs == ys).float().mean())

    with _Pool(max_workers=workers, initializer=_feat_init) as ex:
        val_batches = [ex.submit(featurize, pool_va.sample(rng_va, DISTILL_BATCH), cfg.to_dict(), HARD_CAP,
                                 TRAIN_MASTER) for _ in range(20)]
        val_batches = [_state_batch(f.result(), cfg) for f in val_batches]
        val_y = [targets(x) for x in val_batches]

        def validate():
            with torch.no_grad():
                ls, ag = [], []
                for x, y in zip(val_batches, val_y):
                    q = student.online(*x[:6])
                    ls.append(float(loss_of(q, y, x[6])))
                    ag.append(agree(q, y, x[6]))
            return float(np.mean(ls)), float(np.mean(ag))

        history = []
        pending = []
        submitted = 0
        while submitted < min(2 * workers, DISTILL_UPDATES):
            pending.append(ex.submit(featurize, pool_tr.sample(rng, DISTILL_BATCH), cfg.to_dict(), HARD_CAP, TRAIN_MASTER))
            submitted += 1
        losses = []
        last = time.time()
        for u in range(DISTILL_UPDATES):
            batch = pending.pop(0).result()
            if submitted < DISTILL_UPDATES:
                pending.append(ex.submit(featurize, pool_tr.sample(rng, DISTILL_BATCH), cfg.to_dict(), HARD_CAP, TRAIN_MASTER))
                submitted += 1
            x = _state_batch(batch, cfg)
            y = targets(x)
            q = student.online(*x[:6])
            loss = loss_of(q, y, x[6])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(student.online.parameters(), cfg.grad_clip)
            opt.step()
            losses.append(float(loss.item()))
            if (u + 1) % 1000 == 0 or u + 1 == DISTILL_UPDATES:
                vl, va = validate()
                history.append({"update": u + 1, "train_loss": float(np.mean(losses[-1000:])),
                                "val_loss": vl, "val_action_agreement": va})
            if time.time() - last > 120:
                last = time.time()
                log(f"  damitma: {u + 1}/{DISTILL_UPDATES}, kayip {np.mean(losses[-200:]):.4f}")
    # Hedef ag = cevrimici ag; optimizer ve guncelleme sayaci sifir: sonraki DQN
    # ogrenmesi bu agirliklardan normal sekilde baslar.
    student.target.load_state_dict(student.online.state_dict())
    student.updates = 0
    # tek ogretmenlerin de dogrulama uyumu (karsilastirma icin)
    per_teacher = []
    with torch.no_grad():
        for tl in teachers:
            per_teacher.append(float(np.mean([agree(tl.online(*x[:6]), y, x[6]) for x, y in zip(val_batches, val_y)])))
    info = {"history": history, "final": history[-1] if history else {},
            "teacher_agreement_with_ensemble": per_teacher,
            "states_train": pool_tr.total, "states_val": pool_va.total,
            "weights_sha256": _weights_hash(student)}
    save_checkpoint(student_out, student, {"iteration": -1, "distill": info})
    return info


# ---------------------------------------------------------------------- #
# Dunyalar ve cakisma denetimi                                           #
# ---------------------------------------------------------------------- #
def _fp(args) -> str:
    split, idx, master = args
    return build_world(split, idx, master).fingerprint


def make_worlds(root: str, workers: int, log) -> None:
    out = os.path.join(root, "dunyalar")
    if os.path.exists(os.path.join(out, "cakisma_kontrolu.md")):
        return
    ensure_dir(out)
    conds = post_conditions()
    widx = post_world_index(conds)
    used = [("train", t * WORLDS_PER_ITERATION + j, TRAIN_MASTER + s)
            for s in range(len(TEACHER_RUNS)) for t in range(TRAIN_ITERATIONS) for j in range(TRAIN_EPISODES)]
    used += [("bench", k, TRAIN_MASTER) for k in range(BENCH_CHECK)]
    used += [("train", DISTILL_BASE + j, TRAIN_MASTER) for j in range(DISTILL_EPISODES)]
    used += [("train", DISTILL_VAL_INDEX, TRAIN_MASTER)]
    post = [("train", i, POST_MASTER) for i in range(len(widx))]
    log(f"Dunyalar: {len(post)} yeni dunya, {len(used):,} kullanilmis dunyayla karsilastiriliyor...")
    with _Pool(max_workers=workers, initializer=_feat_init) as ex:
        fp_used = list(ex.map(_fp, used, chunksize=32))
        fp_post = list(ex.map(_fp, post, chunksize=32))
    clash = sorted(set(fp_used) & set(fp_post))
    dup = len(fp_post) - len(set(fp_post))
    by_idx = {i: c for c, i in widx.items()}
    rows = []
    for i, fp in enumerate(fp_post):
        c = Condition.from_key(by_idx[i])
        rows.append({"dunya_indeksi": i, "kosul": c.key, "ortam": c.env, "ziyaret": c.visit, "ground": c.ground,
                     "esik": c.thr, "drone": c.uavs, "hedef": c.goals, "master_seed": POST_MASTER,
                     "parmak_izi": fp})
    with open(os.path.join(out, "manifest.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    if clash or dup:
        raise SystemExit(f"DURDU: {len(clash)} yeni dunya kullanilmis bir dunyayla ayni, {dup} tekrar. "
                         "Kosu baslatilmadi.")
    write_text(os.path.join(out, "cakisma_kontrolu.md"), "\n".join([
        "# Çakışma kontrolü", "",
        f"- Yeni dünyalar: {len(fp_post)} (build_world('train', 0..{len(fp_post) - 1}, {POST_MASTER}))",
        f"- Karşılaştırılan kullanılmış dünyalar: {len(fp_used):,}",
        f"  - eğitim: 3 tohum × {TRAIN_ITERATIONS} iterasyon × {TRAIN_EPISODES} bölüm "
        f"(master {TRAIN_MASTER}–{TRAIN_MASTER + 2})",
        f"  - bench: 0..{BENCH_CHECK - 1}",
        f"  - damıtma: train/{DISTILL_BASE}..{DISTILL_BASE + DISTILL_EPISODES - 1} ve {DISTILL_VAL_INDEX}",
        "- Karşılaştırma ölçütü: dünya parmak izi (SHA-256; merkez, duvarlar, yavaş bölgeler, hedefler, "
        "drone çekilişleri)",
        f"- Ortak parmak izi: **{len(clash)}** · yeni dünyalar arasında tekrar: **{dup}**",
        f"- Tarih: {time.strftime('%Y-%m-%d %H:%M:%S')}", "",
    ]))
    log("Dunyalar: cakisma yok; manifest ve kanit yazildi.")


# ---------------------------------------------------------------------- #
# Tur toplama                                                            #
# ---------------------------------------------------------------------- #
def tour_collect(root: str, t: int, cond_key: str, world_index: int) -> Dict:
    """TEK modelle (iterasyon basindaki agirliklar, yerel ogrenme YOK) 1 bolum."""
    from algorithms.model import DroneDQNAlgorithm

    paths = RunPaths(root)
    learner, _ = load_checkpoint(paths.latest, with_optimizer=False)
    cond = Condition.from_key(cond_key)
    t0 = time.perf_counter()
    alg = DroneDQNAlgorithm(learner=learner, training=False, epsilon=EPSILON,
                            seed=_seed(POST_MASTER, "explore", t, cond_key))
    rec = ConditionRecorder(cap=600, seed=_seed(POST_MASTER, "reservoir", t, cond_key))
    alg.recorder = rec
    engine = make_engine(cond)
    world = build_world("train", world_index, POST_MASTER)
    rec.begin_episode(iteration=t, episode=0, world_index=world.index)
    res = run_episode(engine, alg, world, cond, hard_cap=HARD_CAP, reward_cfg=learner.cfg,
                      extra={"iteration": t, "episode": 0, "epsilon": EPSILON, "tour": t,
                             "world_index": world.index, "world_fp": world.fingerprint})
    rec.end_episode(res.row, res.trajectory)
    stats = rec.write(paths.it(t, cond.folder))
    return {"cond": cond_key, "seconds": time.perf_counter() - t0, **stats}


def _worker_init_post() -> None:
    import torch

    torch.set_num_threads(1)
    try:
        os.nice(10)
    except OSError:
        pass
    signal.signal(signal.SIGINT, signal.SIG_IGN)


# ---------------------------------------------------------------------- #
# Rapor                                                                  #
# ---------------------------------------------------------------------- #
def _pct(x) -> str:
    return "–" if x != x else f"{100 * x:.1f}"


def export_tour(root: str, kosu: RunPaths, conds: List[Condition], t: int) -> List[Dict]:
    eps = []
    for c in conds:
        p = kosu.it(t, c.folder, "episodes.parquet")
        if os.path.exists(p):
            for e in read_parquet(p):
                eps.append({**e, "kosul": c.key, "env": c.env, "visit": c.visit, "ground": c.ground,
                            "thr": c.thr, "uavs": c.uavs, "goals": c.goals})
    dst = os.path.join(root, "bolumler", f"tur_{t:02d}.parquet")
    ensure_dir(os.path.dirname(dst))
    write_parquet(dst, eps)
    tmp = dst[:-8] + ".csv.tmp"
    keys = list(eps[0].keys()) if eps else []
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(eps)
    os.replace(tmp, dst[:-8] + ".csv")
    return eps


def final_report(root: str, md_path: str, state: Dict, distill: Dict) -> None:
    from experiments.conditions import ENV_LABELS, GROUND_LABELS, VISIT_LABELS

    tours = sorted(state["tours"], key=lambda h: h["tour"])
    eps = {}
    for h in tours:
        p = os.path.join(root, "bolumler", f"tur_{h['tour']:02d}.parquet")
        if os.path.exists(p):
            eps[h["tour"]] = read_parquet(p)
    T = sorted(eps)
    L = ["## 7. Sonuçlar", "",
         f"_Otomatik üretildi: {time.strftime('%Y-%m-%d %H:%M:%S')}. Tamamlanan tur: {len(T)}/{TOURS}. "
         f"Kaynak: `egitimbitimikosusu/bolumler/tur_XX.parquet`._", ""]
    if distill:
        f = distill.get("final", {})
        L += ["### 7.1 Damıtma", "",
              f"- Öğretmenler: {', '.join(TEACHER_RUNS)} (iterasyon {TEACHER_ITER}); hedef: 3 modelin Q ortalaması.",
              f"- Durum sayısı: öğrenme {distill.get('states_train', 0):,}, doğrulama {distill.get('states_val', 0):,} "
              "(ayrı dünyalar).",
              f"- Doğrulamada öğrencinin karar uyumu (topluluğa göre): **%{_pct(f.get('val_action_agreement', float('nan')))}**; "
              "tek öğretmenlerin uyumu: "
              + ", ".join(f"%{_pct(a)}" for a in distill.get("teacher_agreement_with_ensemble", [])) + ".",
              f"- Doğrulama kaybı: {f.get('val_loss', float('nan')):.4f}. Ağırlık özeti: `{distill.get('weights_sha256', '')}`.",
              ""]

    def m(rows, k):
        return float(np.mean([r[k] for r in rows])) if rows else float("nan")

    L += ["### 7.2 Tur × genel", "",
          "| Tur | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Kapsama % | Ort. adım | Model özeti |",
          "|---|---|---|---|---|---|---|---|"]
    for t in T:
        r = eps[t]
        h = next(x for x in tours if x["tour"] == t)
        L.append(f"| {t} | {len(r)} | {_pct(m(r, 'success'))} | {_pct(m(r, 'disconnect'))} | {_pct(m(r, 'timeout'))} | "
                 f"{_pct(m(r, 'coverage'))} | {m(r, 'steps'):.0f} | `{h.get('model_sha256_after', '')}` |")
    L.append("")
    dims = [("env", "Ortam", ENV_LABELS), ("visit", "Ziyaret", VISIT_LABELS), ("ground", "Ground", GROUND_LABELS),
            ("thr", "Eşik", {}), ("uavs", "Drone", {}), ("goals", "Hedef", {})]
    for metric, mname in (("success", "Başarı"), ("disconnect", "Kopma")):
        for key, label, names in dims:
            vals = sorted({e[key] for t in T for e in eps[t]}, key=lambda v: (str(type(v)), v))
            L += [f"### {mname} % — {label} × tur", "",
                  f"| {label} | " + " | ".join(str(t) for t in T) + " |",
                  "|---|" + "---|" * len(T)]
            for v in vals:
                L.append(f"| {names.get(v, v)} | " + " | ".join(
                    _pct(m([e for e in eps[t] if e[key] == v], metric)) for t in T) + " |")
            L.append("")
    # Kosul duzeyi: ilk basari turu, son 5 tur basarisi
    if T:
        keys = sorted({e["kosul"] for e in eps[T[0]]})
        first = {}
        last5 = {}
        for k in keys:
            ft = None
            for t in T:
                if any(e["kosul"] == k and e["success"] for e in eps[t]):
                    ft = t
                    break
            first[k] = ft
            tail = T[-5:]
            last5[k] = float(np.mean([e["success"] for t in tail for e in eps[t] if e["kosul"] == k]))
        never = sum(1 for v in first.values() if v is None)
        at0 = sum(1 for v in first.values() if v == 0)
        L += ["### 7.3 Koşul düzeyi", "",
              f"- Koşul sayısı: {len(keys)}",
              f"- Tur 0'da (ilk görüşte) başarılan: **{at0}** (%{_pct(at0 / len(keys))})",
              f"- En az bir kez başarılan: **{len(keys) - never}** (%{_pct((len(keys) - never) / len(keys))})",
              f"- Hiç başarılamayan: **{never}** (%{_pct(never / len(keys))})", "",
              "| İlk başarı turu | Koşul sayısı |", "|---|---|"]
        bins = [(0, 0), (1, 4), (5, 9), (10, 19), (20, TOURS - 1)]
        for a, b in bins:
            n = sum(1 for v in first.values() if v is not None and a <= v <= b)
            L.append(f"| {a}" + (f"–{b}" if b != a else "") + f" | {n} |")
        L.append(f"| hiç | {never} |")
        t0, tl = T[0], T[-1]
        L += ["", f"- Tur {t0} → tur {tl} başarı: %{_pct(m(eps[t0], 'success'))} → %{_pct(m(eps[tl], 'success'))}",
              f"- Son 5 turun ortalama başarısı (koşul ortalaması): %{_pct(float(np.mean(list(last5.values()))))}",
              "- Koşul bazlı tam liste: `egitimbitimikosusu/kosul_ozeti.csv`", ""]
        with open(os.path.join(root, "kosul_ozeti.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["kosul", "ilk_basari_turu", "son5_basari"] + [f"tur_{t}" for t in T])
            for k in keys:
                w.writerow([k, "" if first[k] is None else first[k], round(last5[k], 3)] +
                           [int(next((e["success"] for e in eps[t] if e["kosul"] == k), 0)) for t in T])
    text = open(md_path, encoding="utf-8").read()
    head = text.split("## 7. Sonuçlar")[0].rstrip() + "\n\n"
    write_text(md_path, head + "\n".join(L) + "\n")


# ---------------------------------------------------------------------- #
# Ana akis                                                               #
# ---------------------------------------------------------------------- #
def _train_finished(runs_dir: str, name: str) -> bool:
    st = read_json(os.path.join(runs_dir, name, "state.json"), {})
    return int(st.get("completed_iterations", 0)) >= TRAIN_ITERATIONS and os.path.exists(
        os.path.join(runs_dir, name, "global", f"model_iter_{TEACHER_ITER:04d}.pt"))


def _train_running() -> bool:
    try:
        out = subprocess.run(["pgrep", "-f", "train.py"], capture_output=True, text=True).stdout
        return bool(out.strip())
    except Exception:
        return False


def wait_for_training(runs_dir: str, log, poll: int = 600) -> None:
    said = None
    while True:
        done = [n for n in TEACHER_RUNS if _train_finished(runs_dir, n)]
        running = _train_running()
        if len(done) == len(TEACHER_RUNS) and not running:
            log("Bekleme bitti: 3 tohum 25/25 tamam, train.py calismiyor.")
            return
        msg = f"Bekleniyor: biten tohum {len(done)}/3 ({', '.join(done) or '-'}), train.py {'calisiyor' if running else 'yok'}"
        if msg != said:
            log(msg + f" (her {poll // 60} dk kontrol)")
            said = msg
        time.sleep(poll)


def run(project: str, workers: int, wait_poll: int = 600, skip_wait: bool = False) -> None:
    runs_dir = os.path.join(project, "runs")
    root = os.path.join(project, ROOT_NAME)
    md_path = os.path.join(root, "TEK_HAFIZADA_BIRLESTIRILIP_AYNI_ORTAMI_30_KERE_KOSTURMANIN_SONUCLARI.md")
    ensure_dir(root)
    log = Log(os.path.join(root, "kosu.log"))
    caf = None
    try:
        if not skip_wait:
            wait_for_training(runs_dir, log, wait_poll)
        caf = _start_caffeinate()
        teacher_paths = [os.path.join(runs_dir, n, "global", f"model_iter_{TEACHER_ITER:04d}.pt") for n in TEACHER_RUNS]
        for p in teacher_paths:
            if not os.path.exists(p):
                raise SystemExit(f"Ogretmen modeli yok: {p}")
        state_path = os.path.join(root, "durum.json")
        state = read_json(state_path, {"tours": [], "runs": []})
        state["runs"].append({"started": time.strftime("%Y-%m-%d %H:%M:%S"), "workers": workers})
        write_json(state_path, state)
        if not os.path.exists(os.path.join(root, "ogretmenler.json")):
            write_json(os.path.join(root, "ogretmenler.json"), [
                {"run": n, "iteration": TEACHER_ITER, "path": os.path.relpath(p, project), "sha256": _sha_file(p)}
                for n, p in zip(TEACHER_RUNS, teacher_paths)])
        write_json(os.path.join(root, "config.json"), {
            "teacher_runs": TEACHER_RUNS, "teacher_iteration": TEACHER_ITER, "post_master_seed": POST_MASTER,
            "grid": {"uavs": POST_UAVS, "goals": POST_GOALS, "thresholds": POST_THRESHOLDS,
                     "envs": "4 (duvar x yavas bolge)", "visits": ["tek", "coklu"], "grounds": ["yok", "var"]},
            "tours": TOURS, "epsilon": EPSILON, "global_updates_per_tour": GLOBAL_UPDATES,
            "replay_window": REPLAY_WINDOW, "local_learning": False,
            "distill": {"world_base": DISTILL_BASE, "episodes": DISTILL_EPISODES, "val_index": DISTILL_VAL_INDEX,
                        "cap": DISTILL_CAP, "updates": DISTILL_UPDATES, "batch": DISTILL_BATCH},
            "seeds": "tum tohumlar _seed(POST_MASTER|TRAIN_MASTER, etiket, tur, kosul) ile turetilir",
            "code_sha256": code_hashes(project)})

        # 1) Damitma
        student_path = os.path.join(root, "model", "damitilmis.pt")
        dist_root = os.path.join(root, "damitma")
        if not os.path.exists(student_path):
            conds = all_conditions()
            dpaths = RunPaths(dist_root)
            for val in (False, True):
                t = 1 if val else 0
                todo = [c for c in conds if not os.path.exists(dpaths.it(t, c.folder, "episodes.parquet"))]
                if todo:
                    log(f"Damitma verisi ({'dogrulama' if val else 'ogrenme'}): {len(todo)} kosul...")
                    t0 = time.time()
                    with _Pool(max_workers=workers, initializer=_worker_init_post) as ex:
                        futs = [ex.submit(distill_collect, dist_root, c.key, teacher_paths, val) for c in todo]
                        n = 0
                        last = time.time()
                        for f in futs:
                            f.result()
                            n += 1
                            if time.time() - last > 300:
                                last = time.time()
                                el = time.time() - t0
                                log(f"  {n}/{len(todo)} kosul, {el / 60:.0f} dk, kalan ~{el / n * (len(todo) - n) / 60:.0f} dk")
            info = distill_train(dist_root, teacher_paths, student_path + ".tmp", workers, log)
            os.replace(student_path + ".tmp", student_path)
            write_json(os.path.join(root, "model", "damitma.json"), {**info, "sha256": _sha_file(student_path)})
            log(f"Damitma bitti: dogrulama karar uyumu %{_pct(info['final'].get('val_action_agreement', float('nan')))}")
        distill = read_json(os.path.join(root, "model", "damitma.json"), {})

        # 2) Dunyalar
        make_worlds(root, workers, log)

        # 3) 30 tur
        conds = post_conditions()
        widx = post_world_index(conds)
        kosu = RunPaths(os.path.join(root, "kosu"))
        tcfg = TrainerConfig(name="egitimbitimikosusu", seed=0, master_seed=POST_MASTER, uavs=POST_UAVS,
                             goals=POST_GOALS, thresholds=POST_THRESHOLDS, iterations_total=TOURS,
                             iterations_per_run=TOURS, workers=workers, episodes_per_condition=1,
                             global_updates=GLOBAL_UPDATES, replay_window=REPLAY_WINDOW,
                             eps_start=EPSILON, eps_end=EPSILON, rebalanced=True,
                             agent=load_checkpoint(student_path, with_optimizer=False)[0].cfg.to_dict())
        write_json(kosu.config, asdict(tcfg))
        if not os.path.exists(kosu.latest):
            learner, _ = load_checkpoint(student_path, with_optimizer=False)
            save_checkpoint(kosu.latest, learner, {"iteration": -1, "source": "damitilmis.pt"})
        order = sorted(conds, key=lambda c: -c.cost_hint())
        for t in range(TOURS):
            if any(h["tour"] == t for h in state["tours"]):
                continue
            it0 = time.time()
            model_before = _sha_file(kosu.latest)[:16]
            plan = {"iteration": t, "episodes": 1, "budget_scale": 0.0, "global_updates": GLOBAL_UPDATES,
                    "epsilon": EPSILON, "planned_at": time.strftime("%Y-%m-%d %H:%M:%S")}
            write_json(kosu.it(t, "plan.json"), plan)
            todo = [c for c in order if not os.path.exists(kosu.it(t, c.folder, "episodes.parquet"))]
            log(f"=== Tur {t}/{TOURS - 1}: {len(todo)} kosul, e {EPSILON} ===")
            if todo:
                with _Pool(max_workers=workers, initializer=_worker_init_post) as ex:
                    pending = {ex.submit(tour_collect, kosu.root, t, c.key, widx[c.key]) for c in todo}
                    n, last, tc0 = 0, time.time(), time.time()
                    while pending:
                        done, pending = wait(pending, timeout=60, return_when=FIRST_COMPLETED)
                        for f in done:
                            f.result()
                            n += 1
                        if time.time() - last > 300 or not pending:
                            last = time.time()
                            el = time.time() - tc0
                            log(f"  toplama {n}/{len(todo)}, {el / 60:.1f} dk, kalan ~{el / max(n, 1) * (len(todo) - n) / 60:.0f} dk")
            gpath = kosu.it(t, "global.json")
            g = read_json(gpath)
            if g is None:
                _, ex_ = load_checkpoint(kosu.latest, with_optimizer=False)
                g = ex_["global"] if (ex_.get("iteration") == t and ex_.get("global")) else \
                    global_phase(kosu, tcfg, t, GLOBAL_UPDATES, log)
                write_json(gpath, g)
            old_t = t - REPLAY_WINDOW + 1
            if old_t >= 0:
                for c in conds:
                    p = kosu.it(old_t, c.folder, "transitions.npz")
                    if os.path.exists(p):
                        os.remove(p)
            rows = aggregate_iteration(kosu, tcfg, t)
            old = read_parquet(kosu.progress) if os.path.exists(kosu.progress) else []
            write_parquet(kosu.progress, [r for r in old if r["iteration"] != t] + rows)
            write_text(kosu.it(t, "ozet.md"), iteration_report(t, rows, plan, g))
            eps = export_tour(root, kosu, conds, t)
            model_path = os.path.join(root, "model", f"tur_{t:02d}.pt")
            ensure_dir(os.path.dirname(model_path))
            import shutil
            shutil.copyfile(kosu.model(t), model_path)
            succ = float(np.mean([e["success"] for e in eps])) if eps else float("nan")
            state["tours"] = [h for h in state["tours"] if h["tour"] != t] + [{
                "tour": t, "episodes": len(eps), "success": succ,
                "model_sha256_before": model_before, "model_sha256_after": _sha_file(model_path)[:16],
                "weights_sha256": g.get("weights_sha256"), "wall_seconds": time.time() - it0,
                "finished": time.strftime("%Y-%m-%d %H:%M:%S")}]
            write_json(state_path, state)
            try:
                from tools.ilerleme_tablosu import build
                build(kosu.root, quiet=True)
            except Exception as e:  # noqa: BLE001
                log(f"  uyari: ilerleme tablosu yazilamadi ({e!r})")
            final_report(root, md_path, state, distill)
            log(f"=== Tur {t} bitti: basari %{_pct(succ)}, {(time.time() - it0) / 60:.0f} dk ===")
        log(f"Tamamlandi: {TOURS} tur. Sonuclar: {md_path}")
    except KeyboardInterrupt:
        log("Durduruldu (Ctrl+C). Ayni komutla kaldigi yerden devam eder.")
        raise SystemExit(130)
    finally:
        if caf is not None:
            caf.terminate()
