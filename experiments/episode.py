"""
Ortak bolum kosucusu: egitim, benchmark ve GUI ayni kodu kullanir (D16).

Bir bolum = (dunya, kosul, algoritma). Bitis her algoritma icin ayni kuralla
belirlenir:
    network_disconnected : haberlesme grafi koptu (MST en uzun kenari > esik)
    all_goals_visited    : tum hedefler kopmadan ziyaret edildi  (BASARI)
    timeout              : max_steps adimda bitmedi

Odul ayrisimi ajanin odul fonksiyonuyla (team_reward + degisim maliyeti) TUM
algoritmalar icin ayni hesaplanir. Degisim sayisi motorun olcumunden gelir
(engine.last_plan_changes: plan yuzunden gorevi degisen drone'lar).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from algorithms.reinforcementagent import (
    C_DISCONNECT, C_STEP, C_SUCCESS, C_SWITCH, C_VISIT, MARGIN_ALARM_RATIO, N_COMP,
    AgentConfig, bottleneck_edge, pairwise_distances, team_reward,
)
from experiments.conditions import Condition
from simulation_core.config import SimulationConfig
from simulation_core.engine import SimulationEngine
from simulation_core.slow_zones import speed_factor_at
from simulation_core.worlds import WorldSpec, load_into_engine

UAV_SPEED = 5.0
ROLE_CODE = {"Free": 0, "Leader": 1, "Ground_Leader": 1, "Slave": 2, "Relay": 3}


def make_engine(cond: Condition) -> SimulationEngine:
    eng = SimulationEngine(comm_thr=cond.thr)
    eng.set_config_provider(lambda: SimulationConfig(target_eval_mode="single_visit", uav_speed=UAV_SPEED))
    return eng


@dataclass
class EpisodeResult:
    row: Dict
    trajectory: Optional[Dict[str, np.ndarray]] = None


def run_episode(
    engine: SimulationEngine,
    algorithm,
    world: WorldSpec,
    cond: Condition,
    *,
    max_steps: int,
    reward_cfg: Optional[AgentConfig] = None,
    keep_trajectory: bool = False,
    extra: Optional[Dict] = None,
) -> EpisodeResult:
    cfg = reward_cfg or AgentConfig()
    engine.algorithm = algorithm
    if hasattr(algorithm, "reset"):
        algorithm.reset()
    load_into_engine(engine, world, uavs=cond.uavs, goals=cond.goals, thr=cond.thr,
                     walls=cond.walls, zones=cond.zones)
    env = engine.environment
    thr = float(cond.thr)
    zones = engine.slow_zones
    zfactor = engine.slow_zone_config.speed_factor if engine.slow_zone_config else 1.0

    def snap() -> np.ndarray:
        return np.array([[u.pos.x, u.pos.y] for u in env.uavs], dtype=np.float64)

    R = np.zeros(N_COMP)
    path_total = 0.0
    zone_steps = risk_steps = prev_visited = steps = changes = 0
    max_link = 0.0
    end = "timeout"
    disc = {}
    traj_pos: List[np.ndarray] = []
    traj_role: List[np.ndarray] = []

    prev = snap()
    if keep_trajectory:
        traj_pos.append(prev.astype(np.float16))
        traj_role.append(np.array([ROLE_CODE.get(u.state, 0) for u in env.uavs], np.int8))
    t0 = time.perf_counter()
    engine.start_simulation()
    while steps < max_steps:
        stop = engine.move_uavs()
        steps += 1
        cur = snap()
        path_total += float(np.sqrt(((cur - prev) ** 2).sum(-1)).sum())
        prev = cur
        if keep_trajectory:
            traj_pos.append(cur.astype(np.float16))
            traj_role.append(np.array([ROLE_CODE.get(u.state, 0) for u in env.uavs], np.int8))
        if zones:
            zone_steps += sum(1 for x, y in cur if speed_factor_at(zones, x, y, zfactor) < 1.0)

        b, ia, ib = bottleneck_edge(pairwise_distances(cur))
        ratio = b / thr
        disconnected = ratio > 1.0
        max_link = max(max_link, ratio)
        risk_steps += ratio > MARGIN_ALARM_RATIO

        visited = sum(1 for g in env.goals if g.state == "Visited")
        new_visits = max(0, visited - prev_visited)
        prev_visited = visited
        remaining = len(env.goals) - visited
        success = remaining == 0 and not disconnected

        n_changes = len(getattr(engine, "last_plan_changes", ()))
        changes += n_changes
        R += team_reward(cfg, new_visits, remaining, disconnected, success)
        R[C_SWITCH] -= cfg.switch_cost * n_changes

        if disconnected:
            end = "network_disconnected"
            # Nerede koptu: en zayif halkanin iki ucu (drone no ve konum).
            disc = {
                "disc_step": steps, "disc_drone_a": ia + 1, "disc_drone_b": ib + 1,
                "disc_ax": float(cur[ia, 0]), "disc_ay": float(cur[ia, 1]),
                "disc_bx": float(cur[ib, 0]), "disc_by": float(cur[ib, 1]),
                "disc_length": float(b),
            }
            break
        if success:
            end = "all_goals_visited"
            break
        if stop is not None and stop not in ("time_elapsed",):
            break
    engine.stop_simulation()
    elapsed = time.perf_counter() - t0

    visited = sum(1 for g in env.goals if g.state == "Visited")
    hits = sum(engine.wall_hits.values())
    stalls = sum(engine.wall_stalls.values())
    row = {
        "env": cond.env, "thr": cond.thr, "uavs": cond.uavs, "goals": cond.goals,
        "walls": cond.walls, "zones": cond.zones,
        "world_split": world.split, "world_index": world.index,
        "world_hash": world.fingerprint, "layout_hash": world.layout_fingerprint(cond.thr),
        "end": end, "success": int(end == "all_goals_visited"),
        "disconnect": int(end == "network_disconnected"), "timeout": int(end == "timeout"),
        "visited": visited, "coverage": visited / max(len(env.goals), 1), "steps": steps,
        "path_total": round(path_total, 3),
        "r_visit": float(R[C_VISIT]), "r_success": float(R[C_SUCCESS]),
        "r_disconnect": float(R[C_DISCONNECT]), "r_step": float(R[C_STEP]),
        "r_switch": float(R[C_SWITCH]), "reward_total": float(R.sum()),
        "penalty_total": float(R[C_DISCONNECT] + R[C_STEP] + R[C_SWITCH]),
        "decision_changes": changes, "wall_hits": hits, "wall_stalls": stalls,
        "zone_steps": zone_steps, "uav_steps": steps * cond.uavs,
        "risk_steps": int(risk_steps), "max_link": round(max_link, 5),
        "wall_time_s": round(elapsed, 4), "ms_per_step": round(1000.0 * elapsed / max(steps, 1), 4),
        # kopma yoksa: -1 / NaN (Parquet semasi dosyalar arasinda ayni kalsin)
        "disc_step": -1, "disc_drone_a": -1, "disc_drone_b": -1, "disc_ax": float("nan"),
        "disc_ay": float("nan"), "disc_bx": float("nan"), "disc_by": float("nan"),
        "disc_length": float("nan"),
    }
    row.update(disc)
    if extra:
        row.update(extra)
    traj = None
    if keep_trajectory:
        traj = {"pos": np.stack(traj_pos), "role": np.stack(traj_role)}
    return EpisodeResult(row=row, trajectory=traj)
