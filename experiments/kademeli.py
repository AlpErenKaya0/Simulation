"""
Sabit butceli, kosul kosul egitim + ek egitim + gorulmemis dunyalarda test (D35, 21 Aralik 2026,
kullanici karari).

Neden (D34 / v4_40saat olcumu): 38 saatlik agirlikli ornekleme 1280 kosula ~70 bolum dusurdu,
hicbir kosul yeterince egitilmedi; basari 38 saat boyunca ~%49'da sabit kaldi.

Protokol (TEK model, TEK Q, e sabit 0.05):
  * Butce B = 240 bolum/kosul. Kaynak: asama A'da (mufredat_v3) %80'e ulasan 390 kosulun
    %90'i en fazla 240 bolumde ulasti (medyan 54, en yavas 2484).
  * Kosullar kolaydan zora (difficulty_order). Once 10 drone HARIC 960 kosul ("ana" faz),
    sonra 10 droneli 320 kosul ("on_drone" faz).
  * Her kosul B bolum egitilir (erken durma YOK). Sonra basari s = son `window` aktif bolum:
        s >= %80            -> "butcede_ulasti"
        %35 <= s < %80      -> EK EGITIM: `extra_factor` x B bolum daha, sonra yeniden olculur:
                               s >= %80 -> "ek_egitimle_ulasti", degilse "ek_egitime_ragmen_ulasamadi"
        s < %35             -> "ulasamadi"
    Ek egitim kademe.csv'de ayri sutunlarla ACIKCA kaydedilir.
  * Unutmaya karsi: her bolum `review_share` olasilikla daha once %80'e ulasmis bir kosuldan
    tekrar (asama A ile ayni oran); tekrar bolumleri butceye sayilmaz.
  * Hafiza: kosul grubu basina kotali rezervuar (StratifiedReplay, D34).
  * Ajan: D34 yapisi (odul v3, n-step 5, zincir oznitelikleri); gerginlik cezasi KAPALI
    (v4'te dusuk esikte zincir kurmayi cezalandirdigi olculdu).
  * Test: egitim bitince bench dunyalarinda (egitimde hic yok), e = 0, ogrenme yok,
    `eval_passes` tur x 1280 kosul; IKI model: ana_final.pt (960 kosul sonrasi, 10 drone
    egitimi oncesi) ve final.pt (her sey sonrasi). Boylece 10 drone egitiminin digerlerine
    etkisi ayrica gorulur.

Dunyalar: egitim build_world("train", bolum_no, 5050) -- 5050 daha once hic kullanilmadi
(2026-2028 ana_s*, 3030 mufredat_v3, 4040 v4_40saat). Test: build_world("bench", p, 2026).

Ciktilar: runs/<isim>/
    config.json, durum.json, egitim.log, soy.json
    kademe.csv       her kosul bir satir: butce sonucu, ek egitim, sonuc
    bolumler.csv     her egitim bolumu bir satir
    model/latest.pt, model/ana_final.pt, model/final.pt
    test.csv         her test bolumu (sutun model = ana_final | final)
    sonuc.md         ozet
Kesinti: Ctrl+C kaydeder; ayni komut kaldigi yerden devam eder (hafiza bos baslar, not edilir).
"""

from __future__ import annotations

import collections
import csv
import os
import random
import signal
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Dict, List

import numpy as np

from algorithms.reinforcementagent import AgentConfig, StratifiedReplay, load_checkpoint, save_checkpoint
from experiments.butceli import TEST_FIELDS, _agent_v4, _init_learner, evaluate, group_key
from experiments.conditions import ENV_LABELS, Condition, all_conditions
from experiments.mufredat import EP_FIELDS, Log, _append_csv, _init_worker, _seed, _start_caffeinate, \
    difficulty_order, play
from experiments.storage import ensure_dir, read_json, write_json, write_text


@dataclass
class StageConfig:
    name: str
    init_from: str = ""
    seed: int = 0
    world_master: int = 5050
    bench_master: int = 2026
    workers: int = 8
    epsilon: float = 0.05
    budget: int = 240
    extra_factor: float = 2.0
    extra_from: float = 0.35
    pass_rate: float = 0.80
    window: int = 50
    review_share: float = 0.25
    late_uavs: int = 10               # bu drone sayisi en sona ("on_drone" faz)
    replay_capacity: int = 300_000
    warmup: int = 2000
    train_every: int = 8
    checkpoint_minutes: float = 15.0
    eval_passes: int = 10
    limit: int = 0                    # >0: her fazdan yalnizca ilk `limit` kosul (duman testi)
    agent: Dict = field(default_factory=_agent_v4)

    @classmethod
    def from_dict(cls, d: Dict) -> "StageConfig":
        names = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in d.items() if k in names})


K_FIELDS = ["sira", "faz", "cond", "env", "visit", "ground", "thr", "uavs", "goals", "butce_bolum",
            "butce_basari", "ek_bolum", "ek_basari", "sonuc", "dakika", "guncelleme"]
B_FIELDS = EP_FIELDS + ["faz", "kademe"]
T_FIELDS = ["model"] + TEST_FIELDS


def plan_order(b: StageConfig) -> List[Condition]:
    order = difficulty_order(all_conditions())
    main = [c for c in order if c.uavs != b.late_uavs]
    late = [c for c in order if c.uavs == b.late_uavs]
    if b.limit > 0:
        main, late = main[:b.limit], late[:b.limit]
    return main + late


# ---------------------------------------------------------------------- #
def _report(root: str, b: StageConfig) -> None:
    L = [f"# Sonuç: {b.name}", ""]
    kp = os.path.join(root, "kademe.csv")
    if os.path.exists(kp):
        K = list(csv.DictReader(open(kp, encoding="utf-8")))
        L += ["## Eğitim sonuçları (koşul başına)", "",
              f"_Bütçe {b.budget} bölüm; %{100 * b.extra_from:.0f}–%{100 * b.pass_rate:.0f} arası kalanlara "
              f"+{int(b.extra_factor * b.budget)} bölüm ek eğitim. Başarı = son {b.window} aktif bölüm, ε {b.epsilon}._", "",
              "| Faz | Koşul | Bütçede ulaştı | Ek eğitimle ulaştı | Ek eğitime rağmen ulaşamadı | Ulaşamadı (<%35) |",
              "|---|---|---|---|---|---|"]
        for faz in ("ana", "on_drone"):
            v = [r for r in K if r["faz"] == faz]
            if v:
                c = collections.Counter(r["sonuc"] for r in v)
                L.append(f"| {faz} | {len(v)} | {c['butcede_ulasti']} | {c['ek_egitimle_ulasti']} | "
                         f"{c['ek_egitime_ragmen_ulasamadi']} | {c['ulasamadi']} |")
        L.append("")
    tp = os.path.join(root, "test.csv")
    if os.path.exists(tp):
        rows = list(csv.DictReader(open(tp, encoding="utf-8")))
        for model in ("ana_final", "final"):
            R = [r for r in rows if r["model"] == model]
            if not R:
                continue
            n_pass = len({r["pass"] for r in R})
            L += [f"## Test: {model}.pt", "",
                  f"_Bench dünyaları (eğitimde hiç görülmedi), ε = 0, öğrenme yok; {len(R)} bölüm, {n_pass} tur._", "",
                  f"**Genel başarı %{100 * np.mean([int(r['success']) for r in R]):.1f}**, kopma "
                  f"%{100 * np.mean([int(r['disconnect']) for r in R]):.1f}, zaman aşımı "
                  f"%{100 * np.mean([int(r['timeout']) for r in R]):.1f}", ""]
            for title, keyf in (("Ortam", lambda r: ENV_LABELS.get(r["env"], r["env"])), ("Ziyaret", lambda r: r["visit"]),
                                ("Ground", lambda r: r["ground"]), ("Eşik", lambda r: int(r["thr"])),
                                ("Drone", lambda r: int(r["uavs"])), ("Hedef", lambda r: int(r["goals"])),
                                ("Eşik × hedef", lambda r: (int(r["thr"]), int(r["goals"]))),
                                ("Ground × eşik", lambda r: (r["ground"], int(r["thr"])))):
                d = collections.defaultdict(list)
                for r in R:
                    d[keyf(r)].append(r)
                L += [f"### {title}", "", "| Değer | Bölüm | Başarı % | Kopma % | Zaman aşımı % | Koşul ≥%80 |",
                      "|---|---|---|---|---|---|"]
                for k in sorted(d):
                    v = d[k]
                    per = collections.defaultdict(list)
                    for r in v:
                        per[r["cond"]].append(int(r["success"]))
                    ok = sum(1 for x in per.values() if np.mean(x) >= 0.8)
                    lab = " / ".join(map(str, k)) if isinstance(k, tuple) else str(k)
                    L.append(f"| {lab} | {len(v)} | {100 * np.mean([int(r['success']) for r in v]):.1f} | "
                             f"{100 * np.mean([int(r['disconnect']) for r in v]):.1f} | "
                             f"{100 * np.mean([int(r['timeout']) for r in v]):.1f} | {ok}/{len(per)} |")
                L.append("")
    write_text(os.path.join(root, "sonuc.md"), "\n".join(L) + "\n")


# ---------------------------------------------------------------------- #
def run(b: StageConfig, runs_dir: str = "runs") -> None:
    import torch

    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    root = os.path.join(runs_dir, b.name)
    ensure_dir(os.path.join(root, "model"))
    log = Log(os.path.join(root, "egitim.log"))
    cfg_path = os.path.join(root, "config.json")
    if os.path.exists(cfg_path):
        saved = StageConfig.from_dict(read_json(cfg_path))
        saved.workers = b.workers
        b = saved
    write_json(cfg_path, asdict(b))
    agent = AgentConfig.from_dict(b.agent)
    plan = plan_order(b)
    n_main = sum(1 for c in plan if c.uavs != b.late_uavs)
    state_path = os.path.join(root, "durum.json")
    state = read_json(state_path, {"phase": "train", "cursor": 0, "kademe": "butce", "target": b.budget,
                                   "active": 0, "recent": [], "cond_t0": None, "butce_basari": None,
                                   "episode": 0, "round": 0, "passed": [], "train_seconds": 0.0,
                                   "eval_model": "ana_final", "eval_pass": 0, "runs": []})
    state["runs"].append({"started": time.strftime("%Y-%m-%d %H:%M:%S"), "cursor": state["cursor"],
                          "phase": state["phase"],
                          "note": "ilk calisma" if state["episode"] == 0 else "devam: hafiza bos basladi"})
    latest = os.path.join(root, "model", "latest.pt")
    if os.path.exists(latest):
        learner, _ = load_checkpoint(latest, with_optimizer=True)
    else:
        learner = _init_learner(b, agent, root, log)
        save_checkpoint(latest, learner, {"cursor": 0})
    if learner.cfg != agent:
        raise ValueError("Kayitli model yapilandirmasi config.json ile uyusmuyor")
    weights_path = os.path.join(root, "model", "oyuncu.pt")
    replay = StratifiedReplay(b.replay_capacity, seed=_seed(b.seed, "replay", state["round"]))
    rng = random.Random(_seed(b.seed, "central", state["round"]))
    write_json(state_path, state)

    signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    caf = _start_caffeinate()
    log(f"Basladi ({state['phase']}): {len(plan)} kosul ({n_main} ana + {len(plan) - n_main} on_drone), "
        f"sira {state['cursor']}, butce {b.budget}, ek {int(b.extra_factor * b.budget)} "
        f"(%{100 * b.extra_from:.0f}-%{100 * b.pass_rate:.0f}), tekrar %{100 * b.review_share:.0f}, "
        f"{b.workers} isci, e {b.epsilon}, n-step {agent.n_step}, gerginlik {agent.v3_tension}, "
        f"zincir {agent.chain_features}, dunyalar train/{b.world_master}. "
        + ("Uyku engeli etkin (caffeinate). KAPAGI KAPATMAYIN." if caf else "UYARI: caffeinate yok."))

    seg_box = {"t": None}

    def save(tag: str = "") -> None:
        if seg_box["t"] is not None:
            now = time.time()
            state["train_seconds"] += now - seg_box["t"]
            seg_box["t"] = now
        save_checkpoint(latest + ".new", learner, {"cursor": state["cursor"], "episode": state["episode"]})
        os.replace(latest + ".new", latest)
        write_json(state_path, state)
        if tag:
            log(tag)

    def finish_condition(c: Condition) -> None:
        """Aktif kosulun kademesi bitti: olc, karar ver, gerekirse ek egitime gec."""
        s = float(np.mean(state["recent"][-b.window:]))
        if state["kademe"] == "butce":
            state["butce_basari"] = s
            if b.extra_from <= s < b.pass_rate:
                state["kademe"] = "ek"
                state["target"] = b.budget + int(b.extra_factor * b.budget)
                log(f"  [{state['cursor'] + 1}/{len(plan)}] {c.key}: butce sonu %{100 * s:.0f} -> EK EGITIM "
                    f"(+{int(b.extra_factor * b.budget)} bolum)")
                return
            sonuc = "butcede_ulasti" if s >= b.pass_rate else "ulasamadi"
            ek_bolum, ek_basari = 0, ""
        else:
            sonuc = "ek_egitimle_ulasti" if s >= b.pass_rate else "ek_egitime_ragmen_ulasamadi"
            ek_bolum, ek_basari = state["active"] - b.budget, round(s, 3)
        if sonuc in ("butcede_ulasti", "ek_egitimle_ulasti"):
            state["passed"].append(c.key)
        faz = "ana" if state["cursor"] < n_main else "on_drone"
        _append_csv(os.path.join(root, "kademe.csv"), K_FIELDS, [{
            "sira": state["cursor"], "faz": faz, "cond": c.key, "env": c.env, "visit": c.visit,
            "ground": c.ground, "thr": c.thr, "uavs": c.uavs, "goals": c.goals, "butce_bolum": b.budget,
            "butce_basari": round(state["butce_basari"], 3), "ek_bolum": ek_bolum, "ek_basari": ek_basari,
            "sonuc": sonuc, "dakika": round((time.time() - state["cond_t0"]) / 60, 1),
            "guncelleme": learner.updates}])
        log(f"  [{state['cursor'] + 1}/{len(plan)}] {c.key}: butce %{100 * state['butce_basari']:.0f}"
            + (f", ek sonrasi %{100 * s:.0f}" if ek_bolum else "") + f" -> {sonuc}")
        state.update(cursor=state["cursor"] + 1, kademe="butce", target=b.budget, active=0, recent=[],
                     cond_t0=None, butce_basari=None)
        if state["cursor"] == n_main:
            save_checkpoint(os.path.join(root, "model", "ana_final.pt"), learner,
                            {"cursor": state["cursor"], "episode": state["episode"]}, with_optimizer=False)
            _report(root, b)
            save(f"ANA FAZ BITTI ({n_main} kosul, 10 drone haric): model/ana_final.pt kaydedildi. "
                 f"Simdi {len(plan) - n_main} kosul ({b.late_uavs} drone).")
        else:
            save()

    try:
        with ProcessPoolExecutor(max_workers=b.workers, initializer=_init_worker) as ex:
            # ---------------- egitim ---------------- #
            if state["phase"] == "train":
                seg_box["t"] = time.time()
                last_ck = last_log = time.time()
                while state["cursor"] < len(plan):
                    c = plan[state["cursor"]]
                    if state["cond_t0"] is None:
                        state["cond_t0"] = time.time()
                    stamp = state["round"]
                    save_checkpoint(weights_path, learner, {"round": stamp}, with_optimizer=False)
                    rr = random.Random(_seed(b.seed, "pick", state["round"]))
                    left = state["target"] - state["active"]
                    jobs = []
                    for i in range(b.workers):
                        gidx = state["episode"] + i
                        review = bool(state["passed"]) and (left <= 0 or rr.random() < b.review_share)
                        if review:
                            jobs.append((gidx, rr.choice(state["passed"]), True))
                        elif left > 0:
                            jobs.append((gidx, c.key, False))
                            left -= 1
                    futs = [ex.submit(play, weights_path, stamp, key, gidx, b.world_master, b.epsilon,
                                      _seed(b.seed, "explore", gidx)) for gidx, key, _ in jobs]
                    rows, new_t = [], 0
                    for (gidx, key, review), f in zip(jobs, futs):
                        out = f.result()
                        cc = Condition.from_key(key)
                        for t in out["transitions"]:
                            replay.append(t, group_key(cc))
                        new_t += len(out["transitions"])
                        if not review:
                            state["active"] += 1
                            state["recent"].append(int(out["row"]["success"]))
                            del state["recent"][:-b.window]
                        rows.append({**out["row"], "episode": gidx, "round": stamp, "stage": state["cursor"],
                                     "cond": key, "review": int(review), "env": cc.env, "visit": cc.visit,
                                     "ground": cc.ground, "thr": cc.thr, "uavs": cc.uavs, "goals": cc.goals,
                                     "world_index": gidx, "epsilon": b.epsilon,
                                     "faz": "ana" if state["cursor"] < n_main else "on_drone",
                                     "kademe": "tekrar" if review else state["kademe"]})
                    n_upd = new_t // b.train_every if len(replay) >= max(b.warmup, agent.batch_size) else 0
                    for _ in range(n_upd):
                        learner.train_batch(replay.sample(agent.batch_size, rng))
                    for r in rows:
                        r["updates"] = learner.updates
                    _append_csv(os.path.join(root, "bolumler.csv"), B_FIELDS, rows)
                    state["episode"] += b.workers
                    state["round"] += 1
                    if state["active"] >= state["target"]:
                        finish_condition(c)
                    now = time.time()
                    if now - last_log > 300:
                        last_log = now
                        el = state["train_seconds"] + (now - seg_box["t"])
                        log(f"  {el / 3600:.2f} sa, sira {state['cursor'] + 1}/{len(plan)} ({c.key}, "
                            f"{state['kademe']} {state['active']}/{state['target']}, son {len(state['recent'])} "
                            f"basari %{100 * np.mean(state['recent'] or [0]):.0f}), ulasilan {len(state['passed'])}, "
                            f"hafiza {len(replay)}, guncelleme {learner.updates}")
                    if now - last_ck > 60 * b.checkpoint_minutes:
                        last_ck = now
                        save()
                save()
                seg_box["t"] = None
                save_checkpoint(os.path.join(root, "model", "final.pt"), learner,
                                {"cursor": state["cursor"], "episode": state["episode"]}, with_optimizer=False)
                state["phase"] = "eval"
                save(f"Egitim bitti: {state['train_seconds'] / 3600:.2f} sa, {state['episode']} bolum, "
                     f"{learner.updates} guncelleme. Test basliyor (bench, e 0, {b.eval_passes} tur x 2 model).")

            # ---------------- test ---------------- #
            if state["phase"] == "eval":
                keys = [c.key for c in difficulty_order(all_conditions())] if b.limit <= 0 else [c.key for c in plan]
                for model in ("ana_final", "final"):
                    order = ("ana_final", "final")
                    if order.index(model) < order.index(state["eval_model"]):
                        continue
                    path = os.path.join(root, "model", f"{model}.pt")
                    while state["eval_pass"] < b.eval_passes:
                        p = state["eval_pass"]
                        t0 = time.time()
                        res = ex.map(evaluate, [path] * len(keys), [-1 - order.index(model)] * len(keys), keys,
                                     [p] * len(keys), [b.bench_master] * len(keys), chunksize=4)
                        rows = []
                        for key, r in zip(keys, res):
                            cc = Condition.from_key(key)
                            rows.append({**r, "model": model, "pass": p, "cond": key, "env": cc.env,
                                         "visit": cc.visit, "ground": cc.ground, "thr": cc.thr, "uavs": cc.uavs,
                                         "goals": cc.goals, "world_index": p})
                        _append_csv(os.path.join(root, "test.csv"), T_FIELDS, rows)
                        state["eval_pass"] = p + 1
                        write_json(state_path, state)
                        _report(root, b)
                        log(f"Test {model} tur {p + 1}/{b.eval_passes}: basari "
                            f"%{100 * np.mean([r['success'] for r in rows]):.1f}, {(time.time() - t0) / 60:.1f} dk")
                    if model == "ana_final":
                        state.update(eval_model="final", eval_pass=0)
                        write_json(state_path, state)
                state["phase"] = "done"
                write_json(state_path, state)
                _report(root, b)
                log(f"Bitti. Rapor: {os.path.join(root, 'sonuc.md')}")
    except KeyboardInterrupt:
        if state["phase"] == "train":
            save()
        log("Durduruldu (Ctrl+C). Ayni komutla kaldigi yerden devam eder.")
        raise SystemExit(130)
    finally:
        if caf is not None:
            caf.terminate()
