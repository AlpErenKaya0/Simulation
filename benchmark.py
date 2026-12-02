"""
Bilimsel performans degerlendirmesi (benchmark).

Proje kokunden calistir:
    python benchmark.py                          # varsayilan tam deney (N=1000)
    python benchmark.py --episodes 2000 --workers 9
    python benchmark.py --uavs 2 3 --goals 10 --envs serbest duvar
    python benchmark.py --report-only            # sadece tablolari yeniden uret

Deney tasarimi
==============
Faktorler (tam faktoriyel):
  * Ortam     : serbest (engel/ruzgar yok), duvar, ruzgar, duvar_ruzgar
  * Algoritma : dqn             -> ortama ozel egitilmis model
                dqn_base        -> engelsiz ortamda egitilmis model (genelleme)
                greedy_distance, connectivity_current -> klasik taban cizgiler
  * Drone sayisi (varsayilan 2, 3, 5, 10) x hedef sayisi (1, 10, 100)
  * Yer istasyonu: off / on (istege bagli)

ORTAK DUNYA (herkes ayni kosulda test edilir)
---------------------------------------------
Her bolum numarasi k icin, yalnizca (--seed, k) ile belirlenen TEK bir dunya
uretilir:
    duvarlar, ruzgar bolgeleri, yer istasyonu noktasi,
    WORLD_UAVS drone baslangic noktasi (sirali), WORLD_GOALS hedef (sirali).
Her hucre bu dunyanin ON EKINI kullanir:
    3 drone'lu deney  = dunyanin 1., 2., 3. drone'u
    5 drone'lu deney  = ayni ilk 3 drone + 4. ve 5. drone
    10 hedefli deney  = 100 hedefin ilk 10'u
Ortamlar ayni dunyanin katmanlarini acip kapatir: 'ruzgar' ortamindaki
ruzgar bolgeleri ile 'duvar_ruzgar' ortamindakiler birebir aynidir;
'duvar' ile 'duvar_ruzgar'daki duvarlar birebir aynidir. Drone ve hedef
noktalari ortamdan, drone/hedef sayisindan ve algoritmadan BAGIMSIZDIR.

Duvarlar once (yalnizca yer istasyonu noktasindan uzak), drone ve hedefler
sonra (duvarlardan uzak) uretilir; boylece hicbir katman drone/hedef
sayisina bagli degildir. Drone'lar zincirleme yerlestirilir (her yeni drone
mevcut bir drone'a 0.3-0.9 x comm_thr uzakta), bu yuzden her on ek bagli
bir agdir.

Kanit: her ham kayitta dunyanin parmak izi (world_hash, SHA-1) bulunur.
Rapor, ayni bolum numarasinda TUM hucrelerin ayni parmak izini kullandigini
dogrular ve sonucu tablolara yazar. scenarios.csv her dunyayi listeler.

Tum hucreler AYNI N bolumu (0..N-1) calistirir; ayni adim siniri, hiz,
haberlesme esigi ve bitis kurallari tum algoritmalara uygulanir. Taban
algoritmalar deterministiktir, DQN epsilon=0 ile degerlendirilir; yani ayni
komut her zaman ayni sonucu verir (tekrarlanabilirlik).

Bolum bitisi (her algoritma icin ayni):
  all_goals_visited    -> %100 tamamlandi (basari)
  network_disconnected -> tamamlanamadi (haberlesme grafi koptu)
  timeout              -> tamamlanamadi (--max-steps adimda bitmedi)

Metrikler
---------
  Basari %          %100 tamamlanan bolum orani (Wilson %95 GA)
  Tamamlanamadi %   1 - basari = kopma % + zaman asimi %
  Kapsama %         ziyaret edilen hedef / toplam hedef (bolum ortalamasi)
  Tamamlama (adim)  yalnizca basarili bolumlerde bitis suresi
  Zaman verimliligi 100 adimda ziyaret edilen hedef sayisi
  Yol verimliligi   ziyaret edilen hedef basina tum drone'larin toplam yolu (px)
  Odul / ceza       ajanin odul fonksiyonu (reinforcementagent.step_reward)
                    tum algoritmalar icin ayni sekilde hesaplanir.
                    Ceza/adim = (adim maliyeti + kopma cezasi + marj cezasi)/adim
  Duvar temasi      hareketi duvarla kesilen drone-adim sayisi
  Ruzgar maruziyeti drone-adimlarinin ruzgar bolgesinde gecen orani
  Riskli adim       en zayif halka > %90 comm_thr olan adim orani

Ciktilar (--out):
  raw/...csv        ham bolum kayitlari (kesilirse kaldigi yerden devam eder)
  scenarios.csv     her bolum numarasinin dunyasi (parmak izi dahil)
  episodes.csv.gz   tum ham kayitlar
  summary.csv       hucre ozetleri (ortalama, std, %95 GA)
  tests.csv         eslestirilmis testler (McNemar, Wilcoxon, Holm)
  tables.md / tables.tex  makale tablolari
"""

from __future__ import annotations

import argparse
import csv
import glob
import gzip
import hashlib
import itertools
import json
import math
import os
import random
import sys
import time
from collections import defaultdict
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np

CANVAS_W = 960
CANVAS_H = 760
BORDER = 40
MIN_GOAL_SEP = 50.0
MIN_GOAL_UAV_SEP = 20.0
UAV_LINK_FACTOR = (0.3, 0.9)  # yeni drone, mevcut bir drone'a bu kadar x comm_thr
WORLD_UAVS_MIN = 10
WORLD_GOALS_MIN = 100

ENVS = ("serbest", "duvar", "ruzgar", "duvar_ruzgar")
ENV_LABELS = {
    "serbest": "Serbest",
    "duvar": "Duvarlı",
    "ruzgar": "Rüzgârlı",
    "duvar_ruzgar": "Duvar+Rüzgâr",
}
ENV_FLAGS = {  # (walls, zones)
    "serbest": (False, False),
    "duvar": (True, False),
    "ruzgar": (False, True),
    "duvar_ruzgar": (True, True),
}
DQN_ALGOS = ("dqn", "dqn_base")
ALGO_LABELS = {
    "dqn": "DQN (ortama özel)",
    "dqn_base": "DQN (temel model)",
    "greedy_distance": "Greedy",
    "connectivity_current": "Bağlantı-korumalı",
}

FIELDS = [
    "env", "algo", "uavs", "goals", "ground", "episode", "world_seed", "world_hash",
    "end", "success", "disconnect", "timeout", "visited", "coverage", "steps",
    "path_total", "reward_total", "r_step", "r_visit", "r_success",
    "r_disconnect", "r_margin", "penalty_total", "wall_hits", "wall_stalls",
    "zone_steps", "uav_steps", "risk_steps", "max_link", "n_walls", "n_zones",
    "role_changes", "rounds", "wall_time_s",
]
SCENARIO_FIELDS = [
    "episode", "world_seed", "world_hash", "n_walls", "n_zones",
    "ground_x", "ground_y", "uavs_xy", "goals_xy", "walls", "zones",
]


@dataclass(frozen=True)
class Cell:
    env: str
    algo: str
    uavs: int
    goals: int
    ground: str  # "off" | "on"

    @property
    def path(self) -> str:
        return os.path.join(self.env, self.algo, f"u{self.uavs}_g{self.goals}_ground-{self.ground}")


# ====================================================================== #
# Ortak dunya                                                            #
# ====================================================================== #

@dataclass(frozen=True)
class World:
    episode: int
    seed: int
    anchor: Tuple[float, float]           # yer istasyonu noktasi
    uavs: Tuple[Tuple[float, float], ...]   # sirali; on ekleri kullanilir
    goals: Tuple[Tuple[float, float], ...]  # sirali; on ekleri kullanilir
    walls: tuple
    zones: tuple

    @property
    def fingerprint(self) -> str:
        payload = json.dumps(
            {
                "a": self.anchor,
                "u": self.uavs,
                "g": self.goals,
                "w": [(w.x1, w.y1, w.x2, w.y2) for w in self.walls],
                "z": [(z.x, z.y, z.radius) for z in self.zones],
            },
            sort_keys=True,
        )
        return hashlib.sha1(payload.encode()).hexdigest()[:16]


def world_seed(base: int, episode: int) -> int:
    # Yalnizca (seed, bolum) -> drone/hedef sayisindan, ortamdan, algoritmadan bagimsiz.
    return (base * 1_000_003 + 17) * 10_000_019 + episode


def _inside(x: float, y: float) -> bool:
    return BORDER <= x <= CANVAS_W - BORDER and BORDER <= y <= CANVAS_H - BORDER


def build_world(args: dict, episode: int) -> World:
    from simulation_core.slow_zones import SlowZoneConfig, generate_slow_zones
    from simulation_core.walls import WallConfig, generate_walls, point_segment_distance

    seed = world_seed(args["seed"], episode)
    # Her katman icin ayri rastgele akisi: biri degisse digerleri degismez.
    r_anchor = random.Random(seed * 7 + 1)
    r_wall = random.Random(seed * 7 + 2)
    r_zone = random.Random(seed * 7 + 3)
    r_uav = random.Random(seed * 7 + 4)
    r_goal = random.Random(seed * 7 + 5)
    thr = args["comm_thr"]

    anchor = (
        float(round(r_anchor.uniform(0.3 * CANVAS_W, 0.7 * CANVAS_W))),
        float(round(r_anchor.uniform(0.3 * CANVAS_H, 0.7 * CANVAS_H))),
    )
    wall_cfg = WallConfig(
        enabled=True,
        count_min=args["wall_count"][0], count_max=args["wall_count"][1],
        length_min=args["wall_length"][0], length_max=args["wall_length"][1],
        canvas_width=CANVAS_W, canvas_height=CANVAS_H, regenerate_on_start=False,
    )
    zone_cfg = SlowZoneConfig(
        enabled=True,
        count_min=args["zone_count"][0], count_max=args["zone_count"][1],
        radius_min=args["zone_radius"][0], radius_max=args["zone_radius"][1],
        speed_factor=args["zone_factor"],
        canvas_width=CANVAS_W, canvas_height=CANVAS_H, regenerate_on_start=False,
    )
    walls = tuple(generate_walls(r_wall, wall_cfg, [anchor]))
    zones = tuple(generate_slow_zones(r_zone, zone_cfg))
    clear = wall_cfg.clearance

    def wall_free(x: float, y: float) -> bool:
        return all(
            point_segment_distance((x, y), (w.x1, w.y1), (w.x2, w.y2)) >= clear for w in walls
        )

    uavs: List[Tuple[float, float]] = []
    for i in range(args["world_uavs"]):
        # Ilk drone yer istasyonu noktasina, sonrakiler mevcut bir drone'a baglanir.
        anchors = [anchor] if i == 0 else uavs
        p = None
        for _ in range(5000):
            ax, ay = r_uav.choice(anchors)
            ang = r_uav.uniform(0.0, 2.0 * math.pi)
            rr = r_uav.uniform(UAV_LINK_FACTOR[0] * thr, UAV_LINK_FACTOR[1] * thr)
            x, y = round(ax + rr * math.cos(ang)), round(ay + rr * math.sin(ang))
            if _inside(x, y) and wall_free(x, y):
                p = (float(x), float(y))
                break
        if p is None:
            raise RuntimeError(f"Dunya {episode}: drone {i + 1} yerlestirilemedi")
        uavs.append(p)

    goals: List[Tuple[float, float]] = []
    sep = MIN_GOAL_SEP
    while len(goals) < args["world_goals"]:
        placed = False
        for _ in range(4000):
            x = round(r_goal.uniform(BORDER, CANVAS_W - BORDER))
            y = round(r_goal.uniform(BORDER, CANVAS_H - BORDER))
            if (
                wall_free(x, y)
                and all(math.hypot(x - gx, y - gy) >= sep for gx, gy in goals)
                and all(math.hypot(x - ux, y - uy) >= MIN_GOAL_UAV_SEP for ux, uy in uavs)
                and math.hypot(x - anchor[0], y - anchor[1]) >= MIN_GOAL_UAV_SEP
            ):
                goals.append((float(x), float(y)))
                placed = True
                break
        if not placed:
            sep *= 0.8  # yalnizca sonraki hedefleri etkiler; on ekler korunur

    return World(episode, seed, anchor, tuple(uavs), tuple(goals), walls, zones)


def apply_world(engine, world: World, cell: Cell) -> None:
    """Dunyanin bu hucreye dusen on ekini motora yukler."""
    walls_on, zones_on = ENV_FLAGS[cell.env]
    env = engine.environment
    env.reset()
    if cell.ground == "on":
        engine.generate_ground(int(world.anchor[0]), int(world.anchor[1]))
    for x, y in world.uavs[: cell.uavs]:
        engine.add_uav(int(x), int(y))
    for x, y in world.goals[: cell.goals]:
        engine.add_goal(int(x), int(y))
    engine.walls = list(world.walls) if walls_on else []
    engine.slow_zones = list(world.zones) if zones_on else []


# ====================================================================== #
# Isci sureci                                                            #
# ====================================================================== #

_W: Dict[str, object] = {}


def _worker_init(threads: int) -> None:
    import torch

    torch.set_num_threads(max(1, threads))


def _make_engine(env_name: str, args: dict):
    from simulation_core.config import SimulationConfig
    from simulation_core.engine import SimulationEngine
    from simulation_core.slow_zones import SlowZoneConfig
    from simulation_core.walls import WallConfig, movement_blocked, slide_movement

    class BenchEngine(SimulationEngine):
        """Duvar temaslarini sayan motor (hareket mantigi engine._step ile ayni)."""

        wall_hits = 0
        wall_stalls = 0

        def _step(self, uav, target_pos, move):
            if self.walls:
                start = (uav.pos.x, uav.pos.y)
                nxt = uav.get_next_position(target_pos)
                end = (nxt.x, nxt.y)
                if movement_blocked(self.walls, start, end):
                    self.wall_hits += 1
                    sx, sy = slide_movement(self.walls, start, end)
                    if (sx, sy) == start:
                        self.wall_stalls += 1
                    uav.pos = type(uav.pos)(sx, sy)
                    return
            move()

    walls, zones = ENV_FLAGS[env_name]
    engine = BenchEngine(comm_thr=args["comm_thr"])
    speed = args["speed"]
    engine.set_config_provider(
        lambda: SimulationConfig(target_eval_mode="single_visit", uav_speed=speed)
    )
    # Katmanlar dunyadan gelir (apply_world); config yalnizca etkiyi acar.
    if zones:
        engine.set_slow_zone_config(SlowZoneConfig(
            enabled=True, speed_factor=args["zone_factor"],
            canvas_width=CANVAS_W, canvas_height=CANVAS_H, regenerate_on_start=False,
        ))
    if walls:
        engine.set_wall_config(WallConfig(
            enabled=True, canvas_width=CANVAS_W, canvas_height=CANVAS_H,
            regenerate_on_start=False,
        ))
    return engine


def _make_algorithm(algo: str, env_name: str, engine, args: dict):
    """DQN: kontrol noktasindan (once *_best, yoksa *_last) yuklenir, epsilon=0."""
    if algo in DQN_ALGOS:
        from algorithms.model import algorithm_class_for
        from algorithms.reinforcementagent import SharedAgent

        walls, zones = ENV_FLAGS[env_name] if algo == "dqn" else (False, False)
        cls = algorithm_class_for(zones=zones, walls=walls)
        agent = SharedAgent(seed=args["seed"])
        loaded = cls.load_into(agent, training=False)
        if loaded is None:
            raise FileNotFoundError(f"{cls.display_name} icin kontrol noktasi yok: {cls.checkpoint_best}")
        alg = cls(max_episode_steps=args["max_steps"], seed=args["seed"], verbose=False, auto_save=False)
        alg.enable_training(False)
        alg.agent = agent
        return alg
    return engine.algorithm_registry.create(algo)


def _get_ctx(env_name: str, algo: str, args: dict):
    key = f"{env_name}|{algo}"
    if key not in _W:
        engine = _make_engine(env_name, args)
        engine.algorithm = _make_algorithm(algo, env_name, engine, args)
        _W[key] = engine
    return _W[key]


def run_episode(engine, cell: Cell, world: World, args: dict) -> dict:
    from algorithms.reinforcementagent import (
        DISCONNECT_BASE_PENALTY, MARGIN_ALARM_RATIO, MARGIN_COST, REWARD_SUCCESS,
        REWARD_VISIT, STEP_COST, USE_MARGIN_COST, bottleneck_edge,
        pairwise_distances, step_reward,
    )
    from simulation_core.slow_zones import speed_factor_at

    alg = engine.algorithm
    apply_world(engine, world, cell)
    if hasattr(alg, "last_episode"):
        alg.last_episode = None
    engine.wall_hits = 0
    engine.wall_stalls = 0

    env = engine.environment
    thr = env.comm_thr
    max_steps = args["max_steps"]
    zones = engine.slow_zones
    factor = args["zone_factor"]

    def snapshot() -> np.ndarray:
        return np.asarray([[u.pos.x, u.pos.y] for u in env.uavs], dtype=np.float64).reshape(-1, 2)

    ground_pt = (
        np.array([[env.ground.pos.x, env.ground.pos.y]], dtype=np.float64)
        if env.ground is not None else np.zeros((0, 2))
    )

    r = dict(r_step=0.0, r_visit=0.0, r_success=0.0, r_disconnect=0.0, r_margin=0.0)
    reward_check = 0.0
    path_total = 0.0
    zone_steps = risk_steps = prev_visited = steps = 0
    max_link = 0.0
    end = "timeout"

    prev = snapshot()
    t0 = time.perf_counter()
    engine.start_simulation()
    while steps < max_steps:
        stop = engine.move_uavs()
        steps += 1
        cur = snapshot()
        path_total += float(np.sqrt(((cur - prev) ** 2).sum(-1)).sum())
        prev = cur
        if zones:
            zone_steps += sum(1 for x, y in cur if speed_factor_at(zones, x, y, factor) < 1.0)

        ratio = bottleneck_edge(pairwise_distances(np.vstack([cur, ground_pt])))[0] / thr
        disconnected = ratio > 1.0  # MST en uzun kenari > thr  <=>  graf kopuk
        max_link = max(max_link, ratio)
        risk_steps += ratio > MARGIN_ALARM_RATIO

        visited = sum(1 for g in env.goals if g.state == "Visited")
        new_visits = max(0, visited - prev_visited)
        prev_visited = visited
        remaining = len(env.goals) - visited
        all_visited = remaining == 0

        # Odul bilesenleri (step_reward ile birebir ayni formul).
        r["r_step"] -= STEP_COST
        r["r_visit"] += REWARD_VISIT * new_visits
        if USE_MARGIN_COST and ratio > MARGIN_ALARM_RATIO:
            r["r_margin"] -= MARGIN_COST
        if disconnected:
            r["r_disconnect"] -= DISCONNECT_BASE_PENALTY + REWARD_VISIT * remaining + REWARD_SUCCESS
        elif all_visited:
            r["r_success"] += REWARD_SUCCESS
        reward_check += step_reward(new_visits, remaining, disconnected, all_visited, ratio)

        if disconnected:
            end = "network_disconnected"
            break
        if all_visited:
            end = "all_goals_visited"
            break
        if stop is not None:  # algoritmanin kendi adim siniri
            break
    engine.stop_simulation()
    elapsed = time.perf_counter() - t0

    reward_total = sum(r.values())
    assert abs(reward_total - reward_check) < 1e-6, "odul ayrisimi tutarsiz"
    visited = sum(1 for g in env.goals if g.state == "Visited")
    info = getattr(alg, "last_episode", None) or {}

    return {
        "env": cell.env, "algo": cell.algo, "uavs": cell.uavs, "goals": cell.goals,
        "ground": cell.ground, "episode": world.episode, "world_seed": world.seed,
        "world_hash": world.fingerprint, "end": end,
        "success": int(end == "all_goals_visited"),
        "disconnect": int(end == "network_disconnected"),
        "timeout": int(end == "timeout"),
        "visited": visited, "coverage": visited / max(len(env.goals), 1), "steps": steps,
        "path_total": round(path_total, 3), "reward_total": round(reward_total, 6),
        **{k: round(v, 6) for k, v in r.items()},
        "penalty_total": round(r["r_step"] + r["r_disconnect"] + r["r_margin"], 6),
        "wall_hits": engine.wall_hits, "wall_stalls": engine.wall_stalls,
        "zone_steps": zone_steps, "uav_steps": steps * len(env.uavs),
        "risk_steps": int(risk_steps), "max_link": round(max_link, 5),
        "n_walls": len(engine.walls), "n_zones": len(engine.slow_zones),
        "role_changes": info.get("role_changes", ""), "rounds": info.get("rounds", ""),
        "wall_time_s": round(elapsed, 5),
    }


def run_chunk(cell: Cell, start: int, stop: int, args: dict, out_path: str):
    engine = _get_ctx(cell.env, cell.algo, args)
    rows = [run_episode(engine, cell, build_world(args, ep), args) for ep in range(start, stop)]
    _atomic_csv(out_path, FIELDS, rows)
    return cell, stop - start, sum(r["wall_time_s"] for r in rows)


def scenario_rows(start: int, stop: int, args: dict) -> List[dict]:
    out = []
    for ep in range(start, stop):
        w = build_world(args, ep)
        out.append({
            "episode": ep, "world_seed": w.seed, "world_hash": w.fingerprint,
            "n_walls": len(w.walls), "n_zones": len(w.zones),
            "ground_x": w.anchor[0], "ground_y": w.anchor[1],
            "uavs_xy": json.dumps(w.uavs), "goals_xy": json.dumps(w.goals),
            "walls": json.dumps([[round(v, 2) for v in (x.x1, x.y1, x.x2, x.y2)] for x in w.walls]),
            "zones": json.dumps([[round(z.x, 2), round(z.y, 2), round(z.radius, 2)] for z in w.zones]),
        })
    return out


def _atomic_csv(path: str, fields: Sequence[str], rows: Iterable[dict]) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(fields))
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)  # yarim kalan parca hic gorunmez


# ====================================================================== #
# Istatistik                                                             #
# ====================================================================== #

Z95 = 1.959963984540054


def wilson(k: float, n: int, z: float = Z95) -> Tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def mean_ci(x: np.ndarray) -> Tuple[float, float, float, float]:
    """ortalama, std, %95 GA alt, ust (t dagilimi)."""
    x = x[~np.isnan(x)]
    n = x.size
    if n == 0:
        return (float("nan"),) * 4
    m = float(x.mean())
    if n == 1:
        return m, 0.0, m, m
    from scipy import stats

    s = float(x.std(ddof=1))
    h = float(stats.t.ppf(0.975, n - 1)) * s / math.sqrt(n)
    return m, s, m - h, m + h


def holm(pvals: Sequence[float]) -> List[float]:
    idx = [i for i, p in enumerate(pvals) if not math.isnan(p)]
    order = sorted(idx, key=lambda i: pvals[i])
    m = len(order)
    adj = [float("nan")] * len(pvals)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


# ====================================================================== #
# Veri okuma / ozet                                                      #
# ====================================================================== #

def _num(v) -> float:
    if v == "" or v is None:
        return float("nan")
    return float(v)


def load_raw(out_dir: str, n_max: Optional[int] = None) -> Dict[Cell, Dict[int, dict]]:
    data: Dict[Cell, Dict[int, dict]] = defaultdict(dict)
    for path in glob.glob(os.path.join(out_dir, "raw", "**", "ep*.csv"), recursive=True):
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                ep = int(row["episode"])
                if n_max is not None and ep >= n_max:
                    continue
                cell = Cell(row["env"], row["algo"], int(row["uavs"]), int(row["goals"]), row["ground"])
                data[cell][ep] = row
    return data


def done_episodes(out_dir: str, cell: Cell) -> set:
    """Tamamlanmis bolum numaralari (parca boyutundan bagimsiz)."""
    out = set()
    for p in glob.glob(os.path.join(out_dir, "raw", cell.path, "ep*.csv")):
        a, b = os.path.basename(p)[2:-4].split("-")
        out.update(range(int(a), int(b)))
    return out


def chunk_size(cell: Cell, base: int) -> int:
    """Agir hucrelerde kucuk parca: ilerleme sik gorunur, yuk dengelenir."""
    cost = cell.uavs * (cell.goals + 5) * (2 if cell.env != "serbest" else 1)
    return max(5, min(base, int(base * 60 / cost)))


def _col(rows: Iterable[dict], key: str) -> np.ndarray:
    return np.array([_num(r[key]) for r in rows], dtype=np.float64)


def summarize_cell(rows: List[dict]) -> Dict[str, float]:
    n = len(rows)
    s: Dict[str, float] = {"n": n}
    succ_col = _col(rows, "success")
    fail_col = 1.0 - succ_col
    for key, col in (("success", succ_col), ("fail", fail_col),
                     ("disconnect", _col(rows, "disconnect")), ("timeout", _col(rows, "timeout"))):
        k = float(col.sum())
        lo, hi = wilson(k, n)
        s[key] = k / n if n else float("nan")
        s[key + "_lo"], s[key + "_hi"] = lo, hi

    steps = _col(rows, "steps")
    visited = _col(rows, "visited")
    path = _col(rows, "path_total")
    uav_steps = _col(rows, "uav_steps")
    succ = succ_col == 1
    hits = _col(rows, "wall_hits")

    derived = {
        "coverage": _col(rows, "coverage"),
        "steps": steps,
        "steps_succ": np.where(succ, steps, np.nan),
        "throughput": 100.0 * visited / np.maximum(steps, 1),
        "path_total": path,
        "path_per_goal": np.where(visited > 0, path / np.maximum(visited, 1), np.nan),
        "reward_total": _col(rows, "reward_total"),
        "reward_per_step": _col(rows, "reward_total") / np.maximum(steps, 1),
        "penalty_total": _col(rows, "penalty_total"),
        "penalty_per_step": _col(rows, "penalty_total") / np.maximum(steps, 1),
        "r_step": _col(rows, "r_step"),
        "r_visit": _col(rows, "r_visit"),
        "r_success": _col(rows, "r_success"),
        "r_disconnect": _col(rows, "r_disconnect"),
        "wall_hits": hits,
        "wall_stall": np.where(hits > 0, _col(rows, "wall_stalls") / np.maximum(hits, 1), np.nan),
        "zone_exposure": _col(rows, "zone_steps") / np.maximum(uav_steps, 1),
        "risk_ratio": _col(rows, "risk_steps") / np.maximum(steps, 1),
        "max_link": _col(rows, "max_link"),
        "n_walls": _col(rows, "n_walls"),
        "n_zones": _col(rows, "n_zones"),
        "role_changes": _col(rows, "role_changes"),
        "ms_per_step": 1000.0 * _col(rows, "wall_time_s") / np.maximum(steps, 1),
    }
    for key, x in derived.items():
        m, sd, lo, hi = mean_ci(x)
        s[key], s[key + "_sd"], s[key + "_lo"], s[key + "_hi"] = m, sd, lo, hi
    s["steps_succ_median"] = float(np.nanmedian(derived["steps_succ"])) if succ.any() else float("nan")
    return s


def verify_worlds(data: Dict[Cell, Dict[int, dict]]) -> Tuple[bool, int, int, List[str]]:
    """Ayni bolum numarasinda tum hucrelerin ayni dunyayi kullandigini dogrular."""
    by_ep: Dict[int, set] = defaultdict(set)
    for rows in data.values():
        for ep, row in rows.items():
            by_ep[ep].add(row["world_hash"])
    bad = [f"bolum {ep}: {sorted(h)}" for ep, h in sorted(by_ep.items()) if len(h) != 1]
    eps = [set(rows) for rows in data.values()]
    same_eps = all(e == eps[0] for e in eps) if eps else True
    return (not bad) and same_eps, len(by_ep), len(data), bad[:5]


def paired_tests(data: Dict[Cell, Dict[int, dict]], ref_algo: str) -> List[dict]:
    """Ayni dunyalarda eslestirilmis karsilastirma.
      basari  : McNemar kesin testi (uyumsuz ciftlerde binom)
      kapsama, odul/adim : Wilcoxon isaretli sira testi + rank-biserial etki"""
    from scipy import stats

    out: List[dict] = []

    def compare(kind: str, a: Cell, b: Cell) -> None:
        common = sorted(set(data[a]) & set(data[b]))
        if len(common) < 10:
            return
        ra = [data[a][e] for e in common]
        rb = [data[b][e] for e in common]
        sa, sb = _col(ra, "success"), _col(rb, "success")
        n10 = int(((sa == 1) & (sb == 0)).sum())
        n01 = int(((sa == 0) & (sb == 1)).sum())
        p_succ = stats.binomtest(n10, n10 + n01, 0.5).pvalue if (n10 + n01) > 0 else 1.0
        row = {
            "kind": kind, "env": a.env, "uavs": a.uavs, "goals": a.goals, "ground": a.ground,
            "a": f"{a.algo}@{a.env}", "b": f"{b.algo}@{b.env}", "n": len(common),
            "succ_a": float(sa.mean()), "succ_b": float(sb.mean()),
            "d_success": float(sa.mean() - sb.mean()), "succ_a_only": n10, "succ_b_only": n01,
            "p_success": p_succ,
        }
        metrics = {
            "coverage": (_col(ra, "coverage"), _col(rb, "coverage")),
            "reward_per_step": (
                _col(ra, "reward_total") / np.maximum(_col(ra, "steps"), 1),
                _col(rb, "reward_total") / np.maximum(_col(rb, "steps"), 1),
            ),
        }
        for name, (xa, xb) in metrics.items():
            d = xa - xb
            row[f"d_{name}"] = float(np.mean(d))
            nz = d[d != 0]
            if nz.size == 0:
                row[f"p_{name}"], row[f"rbc_{name}"] = 1.0, 0.0
                continue
            p = stats.wilcoxon(nz, zero_method="wilcox", alternative="two-sided").pvalue
            ranks = stats.rankdata(np.abs(nz))
            rbc = (ranks[nz > 0].sum() - ranks[nz < 0].sum()) / ranks.sum()
            row[f"p_{name}"], row[f"rbc_{name}"] = float(p), float(rbc)
        out.append(row)

    by_cfg = defaultdict(dict)
    for c in data:
        by_cfg[(c.env, c.uavs, c.goals, c.ground)][c.algo] = c
    for (env, u, g, gr), algos in sorted(by_cfg.items(), key=lambda kv: (kv[0][3], kv[0][1], kv[0][2], ENVS.index(kv[0][0]) if kv[0][0] in ENVS else 99)):
        if ref_algo not in algos:
            continue
        for other in ALGO_ORDER(algos):
            if other != ref_algo:
                compare("algoritma", algos[ref_algo], algos[other])
        base = by_cfg.get(("serbest", u, g, gr), {}).get(ref_algo)
        if env != "serbest" and base is not None:
            compare("ortam_etkisi", algos[ref_algo], base)

    for key in ("p_success", "p_coverage", "p_reward_per_step"):
        adj = holm([r.get(key, float("nan")) for r in out])
        for r, v in zip(out, adj):
            r[key + "_holm"] = v
    return out


def ALGO_ORDER(algos: Iterable[str]) -> List[str]:
    algos = list(algos)
    known = [a for a in ALGO_LABELS if a in algos]
    return known + sorted(a for a in algos if a not in ALGO_LABELS)


# ====================================================================== #
# Tablolar                                                               #
# ====================================================================== #

def _pct_ci(s, key):
    if math.isnan(s[key]):
        return "–"
    return f"{100 * s[key]:.1f} [{100 * s[key + '_lo']:.1f}, {100 * s[key + '_hi']:.1f}]"


def _ms(s, key, nd=0):
    if math.isnan(s[key]):
        return "–"
    return f"{s[key]:.{nd}f} ± {s[key + '_sd']:.{nd}f}"


def _f(v, nd=2, scale=1.0):
    return "–" if v is None or math.isnan(v) else f"{scale * v:.{nd}f}"


TABLE_COLS = [
    ("N", lambda s: f"{int(s['n'])}"),
    ("%100 Tamamlama % [95% GA]", lambda s: _pct_ci(s, "success")),
    ("Tamamlanamadı %", lambda s: _f(s["fail"], 1, 100)),
    ("↳ Kopma %", lambda s: _f(s["disconnect"], 1, 100)),
    ("↳ Zaman aşımı %", lambda s: _f(s["timeout"], 1, 100)),
    ("Kapsama %", lambda s: _f(s["coverage"], 1, 100)),
    ("Tamamlama süresi (adım)", lambda s: _ms(s, "steps_succ", 0)),
    ("Hedef/100 adım", lambda s: _f(s["throughput"], 2)),
    ("Yol/hedef (px)", lambda s: _f(s["path_per_goal"], 0)),
    ("Ödül/adım (×10³)", lambda s: _f(s["reward_per_step"], 2, 1000)),
    ("Ceza/adım (×10³)", lambda s: _f(s["penalty_per_step"], 2, 1000)),
    ("Duvar teması", lambda s: _f(s["wall_hits"], 1)),
    ("Rüzgâr maruz. %", lambda s: _f(s["zone_exposure"], 1, 100)),
    ("Riskli adım %", lambda s: _f(s["risk_ratio"], 1, 100)),
]

OVERVIEW_COLS = [
    ("success", "%100 Tamamlama %", 1, 100),
    ("fail", "Tamamlanamadı %", 1, 100),
    ("disconnect", "↳ Kopma %", 1, 100),
    ("timeout", "↳ Zaman aşımı %", 1, 100),
    ("coverage", "Kapsama %", 1, 100),
    ("throughput", "Hedef/100 adım", 2, 1),
    ("path_per_goal", "Yol/hedef (px)", 0, 1),
    ("penalty_per_step", "Ceza/adım (×10³)", 2, 1000),
]


def _md_table(header: List[str], rows: List[List[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def _tex_escape(s: str) -> str:
    return (
        s.replace("\\", "\\textbackslash{}").replace("%", "\\%").replace("&", "\\&")
        .replace("_", "\\_").replace("#", "\\#").replace("±", "$\\pm$")
        .replace("×", "$\\times$").replace("–", "--").replace("↳ ", "")
        .replace("Δ", "$\\Delta$").replace("³", "$^3$")
    )


def _tex_table(caption: str, label: str, header: List[str], rows: List[List[str]], n_text: int = 2) -> str:
    spec = "l" * n_text + "r" * (len(header) - n_text)
    out = [
        "\\begin{table*}[t]", "\\centering", "\\scriptsize",
        f"\\caption{{{_tex_escape(caption)}}}", f"\\label{{{label}}}",
        "\\resizebox{\\textwidth}{!}{%", f"\\begin{{tabular}}{{{spec}}}", "\\toprule",
        " & ".join(_tex_escape(h) for h in header) + " \\\\", "\\midrule",
    ]
    prev_first = None
    for r in rows:
        first = r[0] if r[0] != prev_first else ""
        if prev_first is not None and r[0] != prev_first:
            out.append("\\midrule")
        prev_first = r[0]
        out.append(" & ".join(_tex_escape(c) for c in [first] + r[1:]) + " \\\\")
    out += ["\\bottomrule", "\\end{tabular}}", "\\end{table*}", ""]
    return "\n".join(out)


def _p(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    return "<0.001" if v < 1e-3 else f"{v:.3f}"


def _gs(gr: str) -> str:
    return "var" if gr == "on" else "yok"


def write_reports(out_dir: str, args: dict) -> None:
    data = load_raw(out_dir, args.get("episodes"))
    if not data:
        print("Ham veri yok.")
        return
    summaries = {c: summarize_cell(list(rows.values())) for c, rows in data.items()}
    ok, n_eps, n_cells, bad = verify_worlds(data)
    n_per_cell = sorted({len(r) for r in data.values()})

    keys = sorted({k for s in summaries.values() for k in s})
    order = lambda c: (c.ground, c.uavs, c.goals, ENVS.index(c.env) if c.env in ENVS else 99, c.algo)
    with open(os.path.join(out_dir, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["env", "algo", "uavs", "goals", "ground"] + keys)
        for c in sorted(summaries, key=order):
            w.writerow([c.env, c.algo, c.uavs, c.goals, c.ground] + [summaries[c][k] for k in keys])

    with gzip.open(os.path.join(out_dir, "episodes.csv.gz"), "wt", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for c in sorted(data, key=order):
            for ep in sorted(data[c]):
                w.writerow(data[c][ep])

    ref = "dqn" if any(c.algo == "dqn" for c in data) else ALGO_ORDER({c.algo for c in data})[0]
    tests = paired_tests(data, ref)
    if tests:
        with open(os.path.join(out_dir, "tests.csv"), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(tests[0].keys()))
            w.writeheader()
            w.writerows(tests)

    envs = [e for e in ENVS if any(c.env == e for c in data)]
    algos = ALGO_ORDER({c.algo for c in data})
    uavs = sorted({c.uavs for c in data})
    goals = sorted({c.goals for c in data})
    grounds = sorted({c.ground for c in data})
    n_txt = n_per_cell[0] if len(n_per_cell) == 1 else f"{n_per_cell[0]}–{n_per_cell[-1]}"
    max_hw = max(
        (summaries[c]["success_hi"] - summaries[c]["success_lo"]) / 2 for c in summaries
    )

    protocol = [
        f"- **Tekrar sayısı:** her hücre (ortam × algoritma × drone × hedef) **N = {n_txt}** bölüm; "
        f"toplam {sum(len(r) for r in data.values()):,} bölüm, {n_cells} hücre.",
        f"- **Ortak dünya:** bölüm *k* için tek bir dünya (seed = f({args['seed']}, k)) üretildi: "
        f"duvarlar, rüzgâr bölgeleri, yer istasyonu, {args['world_uavs']} drone ve {args['world_goals']} hedef noktası. "
        "Her hücre bu dünyanın ön ekini kullandı (3 drone = ilk 3 drone, 10 hedef = ilk 10 hedef). "
        "Ortamlar yalnızca katmanları açıp kapatır; drone/hedef konumları tüm ortam ve algoritmalarda aynıdır.",
        f"- **Doğrulama:** {n_eps} dünya × {n_cells} hücre parmak izi (SHA-1) karşılaştırıldı → "
        + ("**tüm hücreler aynı dünyaları kullandı ✓**" if ok else f"**UYUMSUZLUK ✗** {bad}"),
        f"- **Eşit koşullar:** tüm algoritmalarda adım sınırı {args['max_steps']}, hız {args['speed']}, "
        f"haberleşme eşiği {args['comm_thr']}, aynı bitiş kuralları. DQN ε=0 (keşif yok); taban algoritmalar deterministik.",
        f"- **Duvar:** {args['wall_count'][0]}–{args['wall_count'][1]} adet, uzunluk {args['wall_length'][0]:.0f}–{args['wall_length'][1]:.0f} px. "
        f"**Rüzgâr:** {args['zone_count'][0]}–{args['zone_count'][1]} bölge, yarıçap {args['zone_radius'][0]:.0f}–{args['zone_radius'][1]:.0f} px, hız çarpanı {args['zone_factor']}.",
        f"- **İstatistik:** oranlar için %95 Wilson güven aralığı (bu deneyde en geniş yarı genişlik ±{100 * max_hw:.1f} puan). "
        "Karşılaştırmalar aynı dünyalar üzerinde eşleştirilmiştir: başarı için McNemar kesin testi, "
        "kapsama ve ödül/adım için Wilcoxon işaretli sıra testi; p-değerleri Holm–Bonferroni ile düzeltildi.",
        "- **Tanımlar:** %100 Tamamlama = tüm hedefler bağlantı kopmadan ziyaret edildi. "
        "Tamamlanamadı = Kopma (haberleşme grafı koptu) + Zaman aşımı. Kapsama = ziyaret edilen / toplam hedef. "
        "Tamamlama süresi yalnız başarılı bölümlerde ort. ± std. Hedef/100 adım = zaman verimliliği; "
        "Yol/hedef = ziyaret edilen hedef başına tüm drone'ların uçtuğu yol (enerji verimliliği). "
        "Ödül/Ceza ajanın ödül fonksiyonuyla tüm algoritmalar için aynı hesaplanır; "
        "Ceza/adım = (adım maliyeti + kopma cezası)/adım.",
    ]
    md: List[str] = ["# Benchmark sonuçları", "", "## Deney protokolü", ""] + protocol + [""]
    tex: List[str] = [
        "% benchmark.py tarafindan uretildi. Gerekli paketler: booktabs, graphicx",
        "% " + " ".join(p.replace("**", "").replace("*", "") for p in protocol).replace("\n", " "),
        "",
    ]
    tno = 0

    # --- Tablo: ortam bazinda genel ozet (tum drone x hedef konfig. esit agirlikli)
    for gr in grounds:
        tno += 1
        header = ["Ortam", "Algoritma"] + [h for _, h, _, _ in OVERVIEW_COLS]
        rows = []
        for e in envs:
            for a in algos:
                cs = [summaries[c] for c in summaries if c.env == e and c.algo == a and c.ground == gr]
                if not cs:
                    continue
                rows.append([ENV_LABELS.get(e, e), ALGO_LABELS.get(a, a)] + [
                    _f(float(np.nanmean([s[k] for s in cs])) if any(not math.isnan(s[k]) for s in cs) else float("nan"), nd, sc)
                    for k, _, nd, sc in OVERVIEW_COLS
                ])
        title = (f"Ortam bazında genel özet — {len(uavs)}×{len(goals)} drone/hedef konfigürasyonunun "
                 f"eşit ağırlıklı ortalaması, konfigürasyon başına N={n_txt} (yer istasyonu: {_gs(gr)})")
        md += [f"## Tablo {tno}. {title}", "", _md_table(header, rows), ""]
        tex.append(_tex_table(title + ".", f"tab:overview_{gr}", header, rows))

    # --- Tablo: her drone x hedef konfigurasyonu icin ayri tablo
    header = ["Ortam", "Algoritma"] + [h for h, _ in TABLE_COLS]
    for gr in grounds:
        for u in uavs:
            for g in goals:
                rows = []
                for e in envs:
                    for a in algos:
                        c = Cell(e, a, u, g, gr)
                        if c in summaries:
                            rows.append([ENV_LABELS.get(e, e), ALGO_LABELS.get(a, a)] + [fn(summaries[c]) for _, fn in TABLE_COLS])
                if not rows:
                    continue
                tno += 1
                title = f"{u} drone, {g} hedef (yer istasyonu: {_gs(gr)}, N={n_txt} ortak dünya)"
                md += [f"## Tablo {tno}. {title}", "", _md_table(header, rows), ""]
                tex.append(_tex_table(f"Performans: {title}.", f"tab:u{u}g{g}{gr}", header, rows))

    # --- Matrisler: drone x hedef
    for metric, label, nd, sc in (
        ("success", "%100 tamamlama oranı (%)", 1, 100),
        ("fail", "Tamamlanamama oranı (%)", 1, 100),
        ("coverage", "Kapsama (%)", 1, 100),
        ("throughput", "Zaman verimliliği (hedef/100 adım)", 2, 1),
        ("penalty_per_step", "Adım başına ceza (×10³)", 2, 1000),
    ):
        for gr in grounds:
            h2 = ["Ortam", "Algoritma"] + [f"{u}D×{g}H" for u in uavs for g in goals]
            rows = []
            for e in envs:
                for a in algos:
                    r = [ENV_LABELS.get(e, e), ALGO_LABELS.get(a, a)]
                    vals = [summaries.get(Cell(e, a, u, g, gr)) for u in uavs for g in goals]
                    if all(v is None for v in vals):
                        continue
                    r += ["–" if v is None else _f(v[metric], nd, sc) for v in vals]
                    rows.append(r)
            tno += 1
            title = f"{label} — tüm drone×hedef konfigürasyonları (yer istasyonu: {_gs(gr)}, N={n_txt})"
            md += [f"## Tablo {tno}. {title}", "", _md_table(h2, rows), ""]
            tex.append(_tex_table(title + ".", f"tab:matrix_{metric}_{gr}", h2, rows))

    # --- Istatistiksel testler
    if tests:
        for kind, title in (
            ("algoritma", f"{ALGO_LABELS.get(ref, ref)} ile diğer algoritmaların aynı dünyalarda eşleştirilmiş karşılaştırması"),
            ("ortam_etkisi", f"Ortamın etkisi: {ALGO_LABELS.get(ref, ref)}, her ortam vs. serbest (aynı dünyalar)"),
        ):
            sel = [t for t in tests if t["kind"] == kind]
            if not sel:
                continue
            tno += 1
            h3 = ["Konfig.", "Karşılaştırma", "N", "Başarı A %", "Başarı B %", "ΔBaşarı (pp)", "p (Holm)",
                  "ΔKapsama (pp)", "p (Holm)", "r_rb", "ΔÖdül/adım (×10³)", "p (Holm)"]
            rows = [[
                f"{t['uavs']}D×{t['goals']}H" + ("/GS" if t["ground"] == "on" else ""),
                f"{t['a']} vs {t['b']}", str(t["n"]),
                f"{100 * t['succ_a']:.1f}", f"{100 * t['succ_b']:.1f}",
                f"{100 * t['d_success']:+.1f}", _p(t["p_success_holm"]),
                f"{100 * t['d_coverage']:+.1f}", _p(t["p_coverage_holm"]),
                f"{t['rbc_coverage']:+.2f}",
                f"{1000 * t['d_reward_per_step']:+.2f}", _p(t["p_reward_per_step_holm"]),
            ] for t in sel]
            md += [
                f"## Tablo {tno}. {title}", "",
                "Başarı: McNemar kesin testi; kapsama ve ödül/adım: Wilcoxon işaretli sıra testi. "
                "p-değerleri Holm–Bonferroni ile düzeltildi. r_rb: eşleştirilmiş rank-biserial etki büyüklüğü "
                "(+ → A daha iyi; |r|≥0.1 küçük, ≥0.3 orta, ≥0.5 büyük).",
                "", _md_table(h3, rows), "",
            ]
            tex.append(_tex_table(title + ".", f"tab:tests_{kind}", h3, rows))

    with open(os.path.join(out_dir, "tables.md"), "w") as f:
        f.write("\n".join(md))
    with open(os.path.join(out_dir, "tables.tex"), "w") as f:
        f.write("\n".join(tex))
    print(f"Dunya dogrulamasi: {'GECTI' if ok else 'BASARISIZ'} ({n_eps} dunya x {n_cells} hucre)")
    print(f"Raporlar: {out_dir}/tables.md, tables.tex, summary.csv, tests.csv, scenarios.csv, episodes.csv.gz")


# ====================================================================== #
# Ana akis                                                               #
# ====================================================================== #

FIXED_KEYS = ("seed", "max_steps", "comm_thr", "speed", "wall_count", "wall_length",
              "zone_count", "zone_radius", "zone_factor", "world_uavs", "world_goals")


def main() -> None:
    ap = argparse.ArgumentParser(description="Drone algoritmalari icin bilimsel benchmark (ortak dunya)")
    ap.add_argument("--envs", nargs="+", default=list(ENVS), choices=list(ENVS))
    ap.add_argument("--algorithms", nargs="+", default=["dqn", "dqn_base", "greedy_distance", "connectivity_current"])
    ap.add_argument("--uavs", nargs="+", type=int, default=[2, 3, 5, 10])
    ap.add_argument("--goals", nargs="+", type=int, default=[1, 10, 100])
    ap.add_argument("--ground", nargs="+", default=["off"], choices=["off", "on"])
    ap.add_argument("--episodes", type=int, default=1000, help="HER hucre icin bolum sayisi (ayni dunyalar)")
    ap.add_argument("--chunk", type=int, default=50, help="hafif hucrelerde parca basina bolum (agirlarda otomatik kucuk)")
    ap.add_argument("--max-steps", type=int, default=None, help="varsayilan: MAX_EPISODE_STEPS")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--comm-thr", type=float, default=200.0)
    ap.add_argument("--speed", type=float, default=5.0)
    ap.add_argument("--wall-count", type=int, nargs=2, default=(2, 4))
    ap.add_argument("--wall-length", type=float, nargs=2, default=(80.0, 250.0))
    ap.add_argument("--zone-count", type=int, nargs=2, default=(2, 4))
    ap.add_argument("--zone-radius", type=float, nargs=2, default=(60.0, 140.0))
    ap.add_argument("--zone-factor", type=float, default=0.5)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--out", default="results/benchmark")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()

    if min(a.uavs) < 1 or min(a.goals) < 1:
        sys.exit("drone ve hedef sayisi en az 1 olmali")
    if a.max_steps is None:
        from algorithms.reinforcementagent import MAX_EPISODE_STEPS

        a.max_steps = MAX_EPISODE_STEPS

    args = {
        "seed": a.seed, "max_steps": a.max_steps, "comm_thr": a.comm_thr, "speed": a.speed,
        "wall_count": list(a.wall_count), "wall_length": list(a.wall_length),
        "zone_count": list(a.zone_count), "zone_radius": list(a.zone_radius),
        "zone_factor": a.zone_factor,
        # Dunya boyutu sabit taban degerle baslar ki drone/hedef listesine bagli olmasin.
        "world_uavs": max(WORLD_UAVS_MIN, max(a.uavs)),
        "world_goals": max(WORLD_GOALS_MIN, max(a.goals)),
        "episodes": a.episodes,
    }
    os.makedirs(a.out, exist_ok=True)
    cfg_path = os.path.join(a.out, "config.json")
    if os.path.exists(cfg_path):
        with open(cfg_path) as f:
            old = json.load(f)
        diff = [k for k in FIXED_KEYS if json.dumps(old.get(k)) != json.dumps(args[k])]
        if diff and not a.report_only:
            sys.exit(f"{a.out} farkli dunya/protokol parametreleriyle olusturulmus: {diff}. Baska --out kullanin.")
        if a.report_only:
            args = {**old, "episodes": a.episodes if "--episodes" in sys.argv else old.get("episodes")}
    if a.report_only:
        write_reports(a.out, args)
        return
    with open(cfg_path, "w") as f:
        json.dump(args, f, indent=2)

    cells = [Cell(e, al, u, g, gr) for e, al, u, g, gr in itertools.product(a.envs, a.algorithms, a.uavs, a.goals, a.ground)]
    print(f"{len(cells)} hucre x {a.episodes} ortak dunya = {len(cells) * a.episodes:,} bolum | "
          f"{a.workers} isci | max_steps {a.max_steps} | dunya: {args['world_uavs']} drone, {args['world_goals']} hedef")

    tasks = []
    for c in cells:
        done = done_episodes(a.out, c)
        size = chunk_size(c, a.chunk)
        missing = [ep for ep in range(a.episodes) if ep not in done]
        # Eksik bolumleri ardisik parcalara bol.
        run: List[int] = []
        for ep in missing + [None]:
            if run and (ep is None or ep != run[-1] + 1 or len(run) >= size):
                s, e = run[0], run[-1] + 1
                tasks.append((c, s, e, os.path.join(a.out, "raw", c.path, f"ep{s:07d}-{e:07d}.csv")))
                run = []
            if ep is not None:
                run.append(ep)
    tasks.sort(key=lambda t: -(t[0].uavs * (t[0].goals + 5) * (2 if t[0].env != "serbest" else 1)))
    total = sum(e - s for _, s, e, _ in tasks)
    print(f"Calistirilacak: {len(tasks)} parca, {total:,} bolum (tamamlanmis parcalar atlandi)")

    t0 = time.time()
    with ProcessPoolExecutor(max_workers=a.workers, initializer=_worker_init, initargs=(1,)) as pool:
        # Dunya listesi (kanit icin): bolum basina bir satir.
        sc_path = os.path.join(a.out, "scenarios.csv")
        sc_futs = [pool.submit(scenario_rows, s, min(s + 500, a.episodes), args) for s in range(0, a.episodes, 500)]
        futs = [pool.submit(run_chunk, c, s, e, args, p) for c, s, e, p in tasks]
        _atomic_csv(sc_path, SCENARIO_FIELDS, [r for f in sc_futs for r in f.result()])
        print(f"Dunya listesi yazildi: {sc_path}", flush=True)
        print("Agir hucreler (10 drone, 100 hedef) once calisir; ilk dakikalarda ilerleme yavas gorunur.", flush=True)
        finished = 0
        chunks_done = 0
        pending = set(futs)
        last = time.time()
        while pending:
            done_now, pending = wait(pending, timeout=60, return_when=FIRST_COMPLETED)
            info = ""
            for fut in done_now:
                cell, n, secs = fut.result()
                finished += n
                chunks_done += 1
                info = f" | son: {cell.env}/{cell.algo}/{cell.uavs}D{cell.goals}H {secs / max(n, 1):.2f} sn/bolum"
            now = time.time()
            if not pending or now - last >= 60:
                last = now
                el = now - t0
                # Kalan sure: agir parcalar once bittigi icin bu tahmin karamsardir.
                eta = f"kalan ~{el / finished * (total - finished) / 60:.0f} dk (ust tahmin)" if finished else "kalan: hesaplaniyor"
                print(f"   [{time.strftime('%H:%M')}] {finished:,}/{total:,} bolum "
                      f"({100 * finished / max(total, 1):.1f}%) | parca {chunks_done}/{len(futs)} | "
                      f"{el / 60:.1f} dk | {eta}{info}", flush=True)

    print(f"Simulasyon bitti: {(time.time() - t0) / 60:.1f} dk")
    write_reports(a.out, args)


if __name__ == "__main__":
    main()
