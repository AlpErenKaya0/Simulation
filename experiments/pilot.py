"""D40 (21 Aralik 2026): pilot egitici. Az sayida kosulda, SIFIRDAN, tek model; kosullar sirayla
doner (her tur `workers` bolum). Belirli araliklarla egitimde hic kullanilmayan DOGRULAMA
dunyalarinda (bolum "val") e = 0 ile olcer. Amac: bir tasarim degisikligini cok gunluk kosudan
once 1-2 gunde sinamak (docs/2_DUZELTMELER_VE_YAPILACAKLAR.md, 3.8).

    python train_pilot.py --name pilot_v6 --variant v6
    python train_pilot.py --name pilot_eski --variant eski      # ayni kosullar, bugunku yapi
Ayni komut kaldigi yerden devam eder (hafiza bos baslar).
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
import random
import signal
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Dict, List

import numpy as np

from algorithms.reinforcementagent import AgentConfig, Learner, StratifiedReplay, load_checkpoint, save_checkpoint
from experiments.butceli import group_key
from experiments.conditions import Condition
from experiments.episode import HARD_CAP
from experiments.mufredat import Log, _append_csv, _init_worker, _seed, _start_caffeinate, _weights
from experiments.storage import ensure_dir, read_json, write_json

PILOT_CONDITIONS = [
    "duvarsiz_ruzgarsiz|tek|var|100|3|3",
    "duvarli_ruzgarli|tek|var|100|5|3",
    "duvarli_ruzgarli|tek|var|200|3|10",
    "duvarsiz_ruzgarsiz|tek|var|100|5|10",
    "duvarli_ruzgarli|coklu|var|200|5|3",
    "duvarsiz_ruzgarsiz|coklu|var|100|3|3",
]

# Eski yapinin (v5) %80'e ulastigi kolay/orta kosullar: yeni yapi bunlari bozuyor mu kontrolu
KARMA_CONDITIONS = [
    "duvarsiz_ruzgarsiz|tek|yok|500|2|3",
    "duvarli_ruzgarli|tek|yok|200|3|5",
    "duvarsiz_ruzgarsiz|tek|yok|100|3|5",
    "duvarli_ruzgarli|tek|yok|100|5|5",
    "duvarli_ruzgarli|tek|var|500|3|5",
    "duvarsiz_ruzgarsiz|tek|var|200|2|5",
    "duvarsiz_ruzgarsiz|tek|var|100|2|3",
    "duvarli_ruzgarli|tek|yok|50|3|3",
]
# Kucultulmus izgara onerisi (docs/2_DUZELTMELER_VE_YAPILACAKLAR.md, 4.1): 432 kosul
KUCUK_CONDITIONS = [f"{e}|{v}|{g}|{t}|{u}|{m}"
                    for e in ("duvarsiz_ruzgarsiz", "duvarli_ruzgarsiz", "duvarsiz_ruzgarli", "duvarli_ruzgarli")
                    for v in ("tek", "coklu") for g in ("yok", "var") for t in (100, 200, 500)
                    for u in (2, 3, 5) for m in (3, 5, 10)]
# orta: kucuk izgaranin 96 kosulluk dengeli alt kumesi (2 ortam x tek/coklu x ground var/yok x esik
# 100/200/500 x drone 3/5 x hedef 3/10). Kolay cogunluk + zayif bolge birlikte: "cok liderli" girisimi olcer.
ORTA_CONDITIONS = [f"{e}|{v}|{g}|{t}|{u}|{q}" for e in ("duvarsiz_ruzgarsiz", "duvarli_ruzgarli")
                   for v in ("tek", "coklu") for g in ("var", "yok") for t in (100, 200, 500)
                   for u in (3, 5) for q in (3, 10)]
# ana (K15, 23 Aralik 2026, kullanici): esik 50 / 100 / 200 asil olcu, 500 kontrol ("neredeyse serbestken
# de kopuyor / zaman asimi yiyor mu"). 576 kosul.
ANA_CONDITIONS = [f"{e}|{v}|{g}|{t}|{u}|{m}"
                  for e in ("duvarsiz_ruzgarsiz", "duvarli_ruzgarsiz", "duvarsiz_ruzgarli", "duvarli_ruzgarli")
                  for v in ("tek", "coklu") for g in ("yok", "var") for t in (50, 100, 200, 500)
                  for u in (2, 3, 5) for m in (3, 5, 10)]
# zor35 (23 Aralik 2026): ana kumenin acilmayan kismi -- 3 ve 5 drone, esik 50 / 100 / 200 (288 kosul).
# Soru: bu hucreler, egitim yalnizca onlara verilince ogrenilebiliyor mu?
ZOR35_CONDITIONS = [c for c in ANA_CONDITIONS if c.split("|")[3] != "500" and c.split("|")[4] in ("3", "5")]
# ground5 (23 Aralik 2026): hic acilmayan hucre -- ground var, 5 drone, esik 50 / 100 / 200 (72 kosul).
GROUND5_CONDITIONS = [c for c in ZOR35_CONDITIONS if c.split("|")[2] == "var" and c.split("|")[4] == "5"]
# yok35 (24 Aralik 2026): ground yok, 3 ve 5 drone, esik 50 / 100 / 200 (144 kosul). Vaka E / F olcum hucresi.
YOK35_CONDITIONS = [c for c in ZOR35_CONDITIONS if c.split("|")[2] == "yok"]


def _temsil() -> List[str]:
    """D60 (24 Aralik 2026): 576 kosulu temsil eden 26 kosul, sifirdan egitim icin. Her (ground, esik
    50/100/200, drone 2/3/5) hucresi bir kez, 5 drone'lu hucreler iki kez; hedef sayisi, ziyaret tipi ve
    ortam donusumlu. Esik 500 icin iki kosul (kontrol satiri)."""
    envs = ("duvarli_ruzgarli", "duvarsiz_ruzgarsiz", "duvarli_ruzgarsiz", "duvarsiz_ruzgarli")
    out, i = [], 0
    for g in ("var", "yok"):
        for a, t in enumerate((50, 100, 200)):
            for b, u in enumerate((2, 3, 5)):
                m = (3, 5, 10)[(a + b + (g == "yok")) % 3]
                v = ("tek", "coklu")[(a + b + (g == "yok")) % 2]
                out.append(f"{envs[i % 4]}|{v}|{g}|{t}|{u}|{m}"); i += 1
                if u == 5:
                    m2 = {3: 10, 5: 3, 10: 5}[m]
                    out.append(f"{envs[i % 4]}|{'coklu' if v == 'tek' else 'tek'}|{g}|{t}|{u}|{m2}"); i += 1
    return out + ["duvarli_ruzgarli|coklu|var|500|5|10", "duvarsiz_ruzgarsiz|tek|yok|500|2|5"]


TEMSIL_CONDITIONS = _temsil()
CONDITION_SETS = {"temsil": TEMSIL_CONDITIONS, "yok35": YOK35_CONDITIONS, "zor": PILOT_CONDITIONS, "karma": KARMA_CONDITIONS, "kucuk": KUCUK_CONDITIONS,
                  "orta": ORTA_CONDITIONS, "ana": ANA_CONDITIONS, "zor35": ZOR35_CONDITIONS,
                  "ground5": GROUND5_CONDITIONS}

BASE = dict(reward_version=3, chain_features=True, n_step=5)
VARIANTS: Dict[str, Dict] = {
    # bugunku yapi (v5 ile ayni ajan ayarlari)
    "eski": dict(BASE),
    # v6: olay bazli karar + durma cezasi + risk potansiyeli (0.9'dan) + relay duzeltmesi + ortak hedef
    "v6": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
               relay_anchor=True, shared_goals=True),
    # v6b (D41): v6 + kalan sureyle olceklenen kopma cezasi
    "v6b": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                relay_anchor=True, shared_goals=True, v3_disc_scaled=True),
    # v6c (D42): v6b + sirali karar (ayni adimda tek drone karar verir)
    "v6c": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True),
    # v6d (D43): v6c + adaylarda rolden bagimsiz bag bilgisi
    "v6d": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True),
    # v6e (D45): v6d + ekip dagilmaz + kopmanin beklemeye gore ek bedeli 3 -> 1
    "v6e": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                keep_team=True, v3_disc=1.0),
    # D47: ayni liderin relay'leri taban dugum - lider hattini esit boler
    "v6f": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                keep_team=True, v3_disc=1.0, relay_spread=True),
    # D49 + D50: adaya ekip bilgisi + tavanli toparlama odulu
    "v6g": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True, v3_recover_total=1.0),
    # yalnizca D49 (odul ayni): hangisinin ise yaradigini ayirmak icin
    "v6g_bilgi": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                      relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                      keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True),
    # D52 + D53 (kullanici onerisi): relay "uzayip dur" + "capaya don" eylemi
    "v6h": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True, relay_hold=0.85, home_action=True),
    # D54 / D55 / D56 (kullanici, 24 Aralik): v6h + TEK degisiklik (hangisi ise yariyor ayri olculsun)
    "v6h_gergin": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                       relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                       keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True, relay_hold=0.85,
                       home_action=True, relay_tight=0.95),
    "v6h_tasima": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                       relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                       keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True, relay_hold=0.85,
                       home_action=True, v3_carry_frac=0.3),
    "v6h_yatirim": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                        relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                        keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True, relay_hold=0.85,
                        home_action=True, v3_invest_frac=0.3),
    # D58 + D59 (kullanici onayi): en gergin bag bilgisi + kalan adima bagli risk olayi (4 adim, yineleme 2)
    "v6h_bag": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                    relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                    keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True, relay_hold=0.85,
                    home_action=True, cand_tension=True, event_risk_steps=4.0, event_risk_repeat=2),
    # D58 + D59, v6g_bilgi uzerine (D52/D53 olmadan): kontrol kolu v6g_bilgi ile temiz kiyas
    "v6g_bag": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                    relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                    keep_team=True, v3_disc=1.0, relay_spread=True, cand_team=True,
                    cand_tension=True, event_risk_steps=4.0, event_risk_repeat=2),
    # D60 sifirdan iki kol: sade = v6f + capaya don; tam = + ekip bilgisi, guvenli/gergin relay, gergin bag
    # bilgisi, kalan adima bagli risk olayi. Kisiye yazilan cezalar (D55, D56) ikisinde de YOK (ortak odul).
    "s_sade": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                   relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                   keep_team=True, v3_disc=1.0, relay_spread=True, home_action=True),
    "s_tam": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                  relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                  keep_team=True, v3_disc=1.0, relay_spread=True, home_action=True, cand_team=True,
                  relay_hold=0.85, relay_tight=0.95, cand_tension=True, event_risk_steps=4.0, event_risk_repeat=2),
    # D62: s_tam + tehlike bolgesinde germe cezasi (ortak, iadesiz, toplam yarim ziyaret) + geren drone'a karar ani
    "s_tam_gerg": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                       relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                       keep_team=True, v3_disc=1.0, relay_spread=True, home_action=True, cand_team=True,
                       relay_hold=0.85, relay_tight=0.95, cand_tension=True, event_risk_steps=4.0, event_risk_repeat=2,
                       v3_stretch_frac=0.5, stretch_event=True),
    # v7 (25 Aralik 2026): bilimsel duzenli pilot. Iki kol ayni tohum, ayni butce, sifirdan.
    #   v7_ref = bugunku yapi (s_tam ile ayni ajan), sabit lr 1e-4.
    #   v7_pkt = v7_ref + D63 (degisim bedeli ekibe) + D64 (kopma bileseninde Huber esigi 10).
    # Paketin egitim duzeni parcalari (D65 oranli hafiza, D57 karisik menzil) PilotConfig'tedir.
    "v7_ref": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                   relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                   keep_team=True, v3_disc=1.0, relay_spread=True, home_action=True, cand_team=True,
                   relay_hold=0.85, relay_tight=0.95, cand_tension=True, event_risk_steps=4.0, event_risk_repeat=2,
                   lr=1e-4),
    "v7_pkt": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                   relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                   keep_team=True, v3_disc=1.0, relay_spread=True, home_action=True, cand_team=True,
                   relay_hold=0.85, relay_tight=0.95, cand_tension=True, event_risk_steps=4.0, event_risk_repeat=2,
                   lr=1e-4, switch_shared=True, disc_huber_delta=10.0),
    # v7_egt (25 Aralik 2026 01:00, kullanici): paket ama degisim bedeli KISIDE kalir (D63 kapali). Kollar arasi
    # fark yalniz egitim duzeni: D64 kopma kaybi + (PilotConfig) D65 oranli hafiza + D57 karisik menzil.
    "v7_egt": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                   relay_anchor=True, shared_goals=True, v3_disc_scaled=True, event_stagger=True, cand_links=True,
                   keep_team=True, v3_disc=1.0, relay_spread=True, home_action=True, cand_team=True,
                   relay_hold=0.85, relay_tight=0.95, cand_tension=True, event_risk_steps=4.0, event_risk_repeat=2,
                   lr=1e-4, disc_huber_delta=10.0),
    # ablasyonlar: v6'dan tek bir degisiklik kapali
    "v6_olaysiz": dict(BASE, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                       relay_anchor=True, shared_goals=True),
    "v6_durmasiz": dict(BASE, event_decisions=True, v3_tension=1.0, v3_tension_from=0.9,
                        relay_anchor=True, shared_goals=True),
    "v6_risksiz": dict(BASE, event_decisions=True, v3_stall_total=6.0, relay_anchor=True, shared_goals=True),
    "v6_relaysiz": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                        shared_goals=True),
    "v6_ortaksiz": dict(BASE, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
                        relay_anchor=True),
}


@dataclass
class PilotConfig:
    name: str
    variant: str = "v6"
    conditions: List[str] = field(default_factory=lambda: list(PILOT_CONDITIONS))
    seed: int = 0
    world_master: int = 6060          # egitim dunyalari: build_world("train", bolum_no, 6060)
    val_master: int = 2026            # dogrulama: build_world("val", i, 2026); train ve bench'ten ayri
    val_worlds: int = 10
    workers: int = 8
    episodes: int = 18_000            # toplam egitim bolumu
    eval_every: int = 600             # bu kadar bolumde bir dogrulama
    eps_start: float = 0.30
    eps_end: float = 0.05
    eps_decay_share: float = 0.4      # bolumlerin bu kadarinda dogrusal iner
    replay_capacity: int = 300_000
    warmup: int = 2000
    train_every: int = 8
    max_hours: float = 30.0
    # D44 mesafe mufredati: egitimde ground'lu hedef menzili reach_start'tan 1.0'a, bolumlerin ilk
    # reach_share kadarinda dogrusal buyur. 1.0 = mufredat yok. Dogrulama hep tam menzilde.
    reach_start: float = 1.0
    reach_share: float = 0.5
    # D46 uyarlamali mufredat: her kosulun kendi menzil seviyesi vardir; o seviyedeki son
    # reach_window egitim bolumunun reach_gate kadari basariliysa menzil reach_step artar, degilse
    # ayni menzilde tekrar eder. True iken reach_share kullanilmaz.
    reach_adaptive: bool = False
    reach_step: float = 0.05
    reach_gate: float = 0.75
    reach_window: int = 40
    focus: float = 0.0                  # D48: bolumlerin bu payi, henuz ogrenilmemis kosullara agirlikli verilir
    # D51: ogrenme hizi bolumler boyunca agent.lr'den lr_end'e dogrusal iner (0 = sabit, eski davranis).
    # Gerekce: uc kosuda tepe yaptiktan sonra gerileme goruldu.
    lr_end: float = 0.0
    # D57 (24 Aralik 2026): egitim bolumlerinin bu payi, kosulun mufredat seviyesi ne olursa olsun TAM
    # menzilde kosar (mufredat ilerlemesine sayilmaz). Tez: yakin menzilde ogrenilen iyimser deger tam
    # menzile tasiniyor; ag uzak durumlarin gercek sonucunu gormeli. 0 = kapali.
    reach_full_share: float = 0.0
    # D65: hafiza kurali. "esit" = D34 (grup basina esit kota, rezervuar). "oranli" = kota yarisi esit
    # taban + yarisi uretim payi; her grubun replay_fresh kadari en son gelenler.
    replay_mode: str = "esit"
    replay_fresh: float = 0.5
    agent: Dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Dict) -> "PilotConfig":
        return cls(**{k: v for k, v in d.items() if k in set(cls.__dataclass_fields__)})


EP = ["episode", "cond", "world_index", "epsilon", "reach", "end", "success", "disconnect", "timeout", "steps", "max_steps",
      "visited", "coverage", "decision_changes", "decision_points", "stall_steps", "seconds", "updates", "recoveries", "r_recover", "carry_leaves", "goal_drops"]
VAL = ["episode", "cond", "world_index", "end", "success", "disconnect", "timeout", "steps", "max_steps",
       "visited", "coverage", "decision_changes", "decision_points", "stall_steps", "seconds", "recoveries", "r_recover", "carry_leaves", "goal_drops"]
KEYS = ("end", "success", "disconnect", "timeout", "steps", "visited", "coverage", "max_steps", "decision_changes")


def _episode(weights_path: str, stamp: int, cond_key: str, split: str, index: int, master: int,
             epsilon: float, seed: int, training: bool, reach_scale: float = 1.0) -> Dict:
    from algorithms.model import DroneDQNAlgorithm
    from experiments.episode import make_engine, run_episode
    from simulation_core.worlds import build_world

    learner = _weights(weights_path, stamp)
    cond = Condition.from_key(cond_key)
    alg = DroneDQNAlgorithm(learner=learner, training=training, epsilon=epsilon, seed=seed,
                            replay_capacity=10 ** 7, warmup=10 ** 12)
    world = build_world(split, index, master)
    if reach_scale < 1.0:
        world = world.with_reach_scale(reach_scale)
    t0 = time.perf_counter()
    res = run_episode(make_engine(cond), alg, world, cond, hard_cap=HARD_CAP, reward_cfg=learner.cfg)
    le = alg.last_episode or {}
    row = {k: res.row[k] for k in KEYS}
    row.update(cond=cond_key, world_index=index, decision_points=int(le.get("decision_points", 0)),
               stall_steps=int(le.get("stall_steps", 0)), recoveries=int(le.get("recoveries", 0)),
               r_recover=round(float(le.get("r_recover", 0.0)), 4),
               carry_leaves=int(le.get("carry_leaves", 0)), goal_drops=int(le.get("goal_drops", 0)), seconds=round(time.perf_counter() - t0, 3))
    return {"row": row, "transitions": list(alg.replay.data) if training else []}


KOD_DOSYALARI = ("algorithms/model.py", "algorithms/reinforcementagent.py", "simulation_engine.py", "train_pilot.py")
KOD_KLASORLERI = ("experiments", "simulation_core", "simulation_app/domain")
DEFTER = ["zaman", "kosu", "olay", "varyant", "tohum", "bolum", "isci", "kod_ozeti", "ajan_ozeti", "duzen_ozeti",
          "git_commit", "git_kirli", "not"]


def code_hash(base: str = ".") -> str:
    """Egitimi etkileyen kaynak dosyalarin ozeti (kosu ortasinda kod degisikligini yakalamak icin)."""
    files = [f for f in KOD_DOSYALARI if os.path.isfile(os.path.join(base, f))]
    for d in KOD_KLASORLERI:
        dd = os.path.join(base, d)
        if os.path.isdir(dd):
            files += [os.path.join(d, f) for f in sorted(os.listdir(dd)) if f.endswith(".py")]
    h = hashlib.sha256()
    for f in sorted(files):
        h.update(f.encode())
        with open(os.path.join(base, f), "rb") as fh:
            h.update(fh.read())
    return h.hexdigest()[:16]


def _digest(d: Dict) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _git() -> tuple:
    try:
        c = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", *KOD_DOSYALARI, *KOD_KLASORLERI],
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return c, int(bool(dirty))
    except Exception:
        return "", -1


def config_guard(saved_agent: Dict, wanted_agent: Dict) -> List[str]:
    """Kayittaki ajan ayari ile config.json'daki ajan ayari arasindaki farklar (bos = ayni)."""
    keys = sorted(set(saved_agent) | set(wanted_agent))
    return [f"{k}: kayit={saved_agent.get(k)!r} config={wanted_agent.get(k)!r}" for k in keys
            if saved_agent.get(k) != wanted_agent.get(k)]


def run(p: PilotConfig, runs_dir: str = "runs", allow_code_change: bool = False) -> None:
    import torch

    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    root = os.path.join(runs_dir, p.name)
    ensure_dir(os.path.join(root, "model"))
    log = Log(os.path.join(root, "egitim.log"))
    cfg_path = os.path.join(root, "config.json")
    if os.path.exists(cfg_path):
        saved = PilotConfig.from_dict(read_json(cfg_path))
        saved.workers = p.workers
        p = saved
    else:
        p.agent = AgentConfig(**VARIANTS[p.variant]).to_dict()
    write_json(cfg_path, asdict(p))
    agent = AgentConfig.from_dict(p.agent)
    state_path = os.path.join(root, "durum.json")
    state = read_json(state_path, {"episode": 0, "round": 0, "train_seconds": 0.0, "next_eval": 0, "done": False})
    latest = os.path.join(root, "model", "latest.pt")
    kod = code_hash()
    surum_path = os.path.join(root, "surum.json")
    if os.path.exists(latest):
        learner, _ = load_checkpoint(latest, with_optimizer=True)
        # Ayar korumasi (25 Aralik 2026): iscilerin kullandigi ajan ayari KAYITTAN gelir. config.json elle
        # degistirilip kayittan devam edilirse yeni ayar sessizce uygulanmaz (sifir_s_tam_gerg hatasi).
        diff = config_guard(learner.cfg.to_dict(), agent.to_dict())
        if diff:
            log("HATA: kayittaki ajan ayari config.json ile ayni degil; egitim baslatilmadi:\n  " + "\n  ".join(diff))
            raise SystemExit(2)
        eski = read_json(surum_path, {}).get("kod_ozeti")
        if eski and eski != kod and not allow_code_change:
            log(f"HATA: kod kosu basladigindan beri degisti ({eski} -> {kod}); egitim baslatilmadi. "
                "Bilerek devam icin --kod-degisikligine-izin.")
            raise SystemExit(3)
    else:
        learner = Learner(agent, seed=_seed(p.seed, "init"))
        write_json(os.path.join(root, "soy.json"), {"init": None, "note": "sifirdan (rastgele baslangic)"})
    weights_path = os.path.join(root, "model", "oyuncu.pt")
    replay = StratifiedReplay(p.replay_capacity, seed=_seed(p.seed, "replay", state["round"]),
                              mode=p.replay_mode, fresh=p.replay_fresh)
    commit, dirty = _git()
    surum = read_json(surum_path, {})
    if not surum:
        write_json(surum_path, {"kod_ozeti": kod, "git_commit": commit, "git_kirli": dirty,
                                "ajan_ozeti": _digest(agent.to_dict())})
    duzen = {k: v for k, v in asdict(p).items() if k not in ("agent", "name", "workers")}
    _append_csv(os.path.join(runs_dir, "defter.csv"), DEFTER, [{
        "zaman": time.strftime("%Y-%m-%d %H:%M:%S"), "kosu": p.name,
        "olay": "devam" if state["episode"] else "basladi", "varyant": p.variant, "tohum": p.seed,
        "bolum": state["episode"], "isci": p.workers, "kod_ozeti": kod, "ajan_ozeti": _digest(agent.to_dict()),
        "duzen_ozeti": _digest(duzen), "git_commit": commit, "git_kirli": dirty,
        "not": "hafiza bos basliyor" if state["episode"] else ""}])
    rng = random.Random(_seed(p.seed, "central", state["round"]))
    signal.signal(signal.SIGTERM, lambda *a: (_ for _ in ()).throw(KeyboardInterrupt()))
    caf = _start_caffeinate()
    log(f"Basladi: varyant {p.variant}, {len(p.conditions)} kosul, bolum {state['episode']}/{p.episodes}, "
        f"{p.workers} isci, olay {agent.event_decisions}, durma {agent.v3_stall_total}, "
        f"risk {agent.v3_tension}@{agent.v3_tension_from}, relay {agent.relay_anchor}, ortak {agent.shared_goals}, "
        f"lr {agent.lr}, degisim ortak {agent.switch_shared}, kopma huber {agent.disc_huber_delta}, "
        f"hafiza {p.replay_mode}/{p.replay_capacity}, tam menzil payi {p.reach_full_share}, kod {kod}. "
        + ("Uyku engeli etkin." if caf else "UYARI: caffeinate yok."))

    def eps_at(ep: int) -> float:
        span = max(1.0, p.eps_decay_share * p.episodes)
        return max(p.eps_end, p.eps_start - (p.eps_start - p.eps_end) * ep / span)

    if p.reach_adaptive:
        state.setdefault("reach", {c: p.reach_start for c in p.conditions})
        state.setdefault("reach_recent", {c: [] for c in p.conditions})

    def reach_at(ep: int, cond: str = "") -> float:
        if p.reach_adaptive:
            return float(state["reach"].get(cond, 1.0)) if cond else float(np.mean(list(state["reach"].values())))
        span = max(1.0, p.reach_share * p.episodes)
        return min(1.0, p.reach_start + (1.0 - p.reach_start) * ep / span)

    def reach_update(cond: str, used: float, success: int) -> None:
        if not p.reach_adaptive or abs(used - state["reach"][cond]) > 1e-9:
            return                                  # eski seviyeden kalan bolum sayilmaz
        rec = state["reach_recent"][cond]
        rec.append(int(success))
        del rec[:-p.reach_window]
        if len(rec) >= p.reach_window and np.mean(rec) >= p.reach_gate and state["reach"][cond] < 1.0:
            state["reach"][cond] = round(min(1.0, state["reach"][cond] + p.reach_step), 4)
            state["reach_recent"][cond] = []
            log(f"  MENZIL {cond}: {used:.2f} -> {state['reach'][cond]:.2f} (bolum {state['episode']})")

    def save() -> None:
        save_checkpoint(latest + ".new", learner, {"episode": state["episode"]})
        os.replace(latest + ".new", latest)
        write_json(state_path, state)

    def validate(ex) -> None:
        stamp = 10 ** 9 + state["episode"]
        save_checkpoint(weights_path, learner, {"round": stamp}, with_optimizer=False)
        # her dogrulamanin modeli saklanir: en iyi model val ile secilir, bench ile raporlanir
        shutil.copyfile(weights_path, os.path.join(root, "model", f"val_{state['episode']:07d}.pt"))
        jobs = [(c, i) for c in p.conditions for i in range(p.val_worlds)]
        futs = [ex.submit(_episode, weights_path, stamp, c, "val", i, p.val_master, 0.0, 0, False) for c, i in jobs]
        rows = [{**f.result()["row"], "episode": state["episode"]} for f in futs]
        _append_csv(os.path.join(root, "val.csv"), VAL, rows)
        parts = []
        for c in p.conditions:
            rs = [r for r in rows if r["cond"] == c]
            parts.append(f"{100 * np.mean([r['success'] for r in rs]):.0f}")
        steps = max(1, sum(r["steps"] for r in rows))
        log(f"  DOGRULAMA bolum {state['episode']}: basari %{100 * np.mean([r['success'] for r in rows]):.1f} "
            f"(kosullar: {'/'.join(parts)}), kopma %{100 * np.mean([r['disconnect'] for r in rows]):.0f}, "
            f"zaman asimi %{100 * np.mean([r['timeout'] for r in rows]):.0f}, "
            f"hareketsiz adim %{100 * sum(r['stall_steps'] for r in rows) / steps:.0f}")
        sz = replay.sizes()
        if sz:                                          # hafizanin ici: 5 drone'lu ground'lu gruplarin payi
            tot = max(1, sum(sz.values()))
            zor = sum(v for k, v in sz.items() if k.split("|")[1] == "var" and k.split("|")[3] == "5")
            log(f"  HAFIZA bolum {state['episode']}: {tot} gecis, {len(sz)} grup, en kucuk grup %{100 * min(sz.values()) / tot:.1f}, "
                f"en buyuk %{100 * max(sz.values()) / tot:.1f}, ground var + 5 drone gruplari %{100 * zor / tot:.1f}")

    t_seg = time.time()
    try:
        with ProcessPoolExecutor(max_workers=p.workers, initializer=_init_worker) as ex:
            last_log = last_ck = time.time()
            win: List[Dict] = []
            while state["episode"] < p.episodes and not state["done"]:
                if state["episode"] >= state["next_eval"]:
                    validate(ex)
                    state["next_eval"] = state["episode"] + p.eval_every
                    save()
                stamp = state["round"]
                save_checkpoint(weights_path, learner, {"round": stamp}, with_optimizer=False)
                eps = eps_at(state["episode"])
                jobs = [(state["episode"] + i, p.conditions[(state["episode"] + i) % len(p.conditions)])
                        for i in range(p.workers)]
                if p.focus > 0 and p.reach_adaptive:
                    # D48: agirlik = (1 - son basari) + (1 - menzil); ogrenilen kosul az, ogrenilmeyen cok tekrar edilir
                    pick = random.Random(_seed(p.seed, "focus", state["episode"]))
                    wts = []
                    for c in p.conditions:
                        rec = state["reach_recent"].get(c, [])
                        # D61: menzil mufredati yalniz ground'lu hedefleri etkiler (worlds.goal_layout); ground
                        # yok kosullari bastan beri tam menzildedir, menzil terimi onlar icin 0 sayilir.
                        reach = 1.0 if Condition.from_key(c).ground == "yok" else state["reach"][c]
                        wts.append(0.05 + (1.0 - (float(np.mean(rec)) if rec else 0.5)) + (1.0 - reach))
                    jobs = [(g, pick.choices(p.conditions, weights=wts)[0] if pick.random() < p.focus else c)
                            for g, c in jobs]
                used = {g: reach_at(state["episode"], key) for g, key in jobs}
                if p.reach_full_share > 0:
                    for g, _ in jobs:
                        if random.Random(_seed(p.seed, "full", g)).random() < p.reach_full_share:
                            used[g] = 1.0
                futs = [ex.submit(_episode, weights_path, stamp, key, "train", g, p.world_master, eps,
                                  _seed(p.seed, "explore", g), True, used[g])
                        for g, key in jobs]
                rows, new_t = [], 0
                for (g, key), f in zip(jobs, futs):
                    out = f.result()
                    cc = Condition.from_key(key)
                    for t in out["transitions"]:
                        replay.append(t, group_key(cc))
                    new_t += len(out["transitions"])
                    rows.append({**out["row"], "episode": g, "epsilon": round(eps, 4), "reach": round(used[g], 3)})
                    reach_update(key, used[g], int(out["row"]["success"]))
                n_upd = new_t // p.train_every if len(replay) >= max(p.warmup, agent.batch_size) else 0
                if p.lr_end > 0:
                    frac = min(1.0, state["episode"] / max(1, p.episodes))
                    for gp in learner.optimizer.param_groups:
                        gp["lr"] = agent.lr + (p.lr_end - agent.lr) * frac
                for _ in range(n_upd):
                    learner.train_batch(replay.sample(agent.batch_size, rng))
                for r in rows:
                    r["updates"] = learner.updates
                _append_csv(os.path.join(root, "bolumler.csv"), EP, rows)
                win = (win + rows)[-240:]
                state["episode"] += p.workers
                state["round"] += 1
                now = time.time()
                el = state["train_seconds"] + (now - t_seg)
                if now - last_log > 300:
                    last_log = now
                    st = max(1, sum(r["steps"] for r in win))
                    log(f"  {el / 3600:.2f} sa, bolum {state['episode']}/{p.episodes} "
                        f"({3600 * state['episode'] / max(el, 1):.0f} bolum/sa), e {eps:.3f}, "
                        f"menzil {reach_at(state['episode']):.2f}, son {len(win)}: "
                        f"basari %{100 * np.mean([r['success'] for r in win]):.0f}, "
                        f"kopma %{100 * np.mean([r['disconnect'] for r in win]):.0f}, "
                        f"karar/drone-adim {sum(r['decision_points'] for r in win) / st:.3f}, "
                        f"hafiza {len(replay)}, guncelleme {learner.updates}")
                if now - last_ck > 900:
                    last_ck = now
                    state["train_seconds"], t_seg = el, now
                    save()
                if el > 3600 * p.max_hours:
                    log(f"Sure siniri ({p.max_hours} sa) doldu.")
                    break
            state["train_seconds"] += time.time() - t_seg
            t_seg = time.time()
            validate(ex)
            state["done"] = True
            save()
            save_checkpoint(os.path.join(root, "model", "final.pt"), learner, {"episode": state["episode"]},
                            with_optimizer=False)
            log("Bitti.")
    except KeyboardInterrupt:
        state["train_seconds"] += time.time() - t_seg
        save()
        log("Durduruldu. Ayni komutla kaldigi yerden devam eder.")
        raise SystemExit(130)
    finally:
        if caf is not None:
            caf.terminate()
