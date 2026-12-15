"""
Ortak bolum kosucusu: egitim, benchmark ve GUI ayni kodu kullanir (D16).

Bir bolum = (dunya, kosul, algoritma). Bitis her algoritma icin ayni kuralla
belirlenir:
    network_disconnected : haberlesme grafi koptu (MST en uzun kenari > esik;
                           ground varsa graf drone'lar + ground'dur)
    all_goals_visited    : tum hedefler gereken sayida (tek: 1, coklu:
                           REVISIT_VISITS) kopmadan ziyaret edildi  (BASARI)
    timeout              : bolumun zaman sinirinda bitmedi. Sinir bolume ozgudur:
                           experiments/timeout.py (D22) dunya + kosuldan hesaplar,
                           ayni bolumde tum algoritmalar icin aynidir.
    budget_cut           : (yalnizca egitim) iterasyonun adim butcesi doldu; bolum
                           yarida kesildi. Basari/kopma/zaman asimi oranlarina
                           GIRMEZ; ogrenmede bootstrap'li kesmedir (D23).

Zaman adim saatiyle islenir (SimulationConfig.clock = "step"): coklu ziyaret
bekleme suresi gercek saate degil adim sayisina baglidir; sonuc deterministiktir.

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
    AgentConfig, bottleneck_edge, pairwise_distances, switch_penalty, team_reward,
)
from experiments.conditions import Condition
from experiments.timeout import HARD_CAP, episode_limit
from simulation_core.config import SimulationConfig
from simulation_core.engine import SimulationEngine
from simulation_core.slow_zones import speed_factor_at
from simulation_core.worlds import WorldSpec, load_into_engine  # noqa: F401

UAV_SPEED = 5.0
ROLE_CODE = {"Free": 0, "Leader": 1, "Ground_Leader": 1, "Slave": 2, "Relay": 3}


def sim_config(cond: Condition) -> SimulationConfig:
    if cond.revisit:
        return SimulationConfig(
            target_eval_mode="revisit", uav_speed=UAV_SPEED, clock="step",
            threshold1=float(cond.cooldown), threshold2=float(3 * cond.cooldown),
            revisit_visits=cond.visits_required,
        )
    return SimulationConfig(target_eval_mode="single_visit", uav_speed=UAV_SPEED, clock="step")


def make_engine(cond: Condition) -> SimulationEngine:
    eng = SimulationEngine(comm_thr=cond.thr)
    config = sim_config(cond)
    eng.set_config_provider(lambda: config)
    return eng


def load_condition(engine: SimulationEngine, world: WorldSpec, cond: Condition) -> None:
    load_into_engine(engine, world, uavs=cond.uavs, goals=cond.goals, thr=cond.thr,
                     walls=cond.walls, zones=cond.zones, ground=cond.has_ground)


def remaining_visits(goals, required: int) -> int:
    return sum(max(0, required - g.visit_count) for g in goals)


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
    hard_cap: int = HARD_CAP,
    cut_at: Optional[int] = None,
    reward_cfg: Optional[AgentConfig] = None,
    keep_trajectory: bool = False,
    extra: Optional[Dict] = None,
) -> EpisodeResult:
    """Bir bolum. Zaman siniri bolume ozgudur (D22); cut_at verilirse bolum o
    adimda egitim butcesi nedeniyle kesilir (D23)."""
    cfg = reward_cfg or AgentConfig()
    limit, ref_steps = episode_limit(world, cond, hard_cap)
    engine.algorithm = algorithm
    if hasattr(algorithm, "reset"):
        algorithm.reset()
    if hasattr(algorithm, "max_episode_steps"):
        algorithm.max_episode_steps = limit
    if hasattr(algorithm, "cut_steps"):
        algorithm.cut_steps = cut_at if (cut_at is not None and cut_at < limit) else None
    max_steps = limit if cut_at is None else min(limit, int(cut_at))
    if engine.get_runtime_config() != sim_config(cond):
        raise ValueError("Motor bu kosul icin kurulmamis (make_engine(cond) kullanin).")
    load_condition(engine, world, cond)
    env = engine.environment
    thr = float(cond.thr)
    K = cond.visits_required
    total_needed = K * len(env.goals)
    ground = (np.array([[env.ground.pos.x, env.ground.pos.y]], dtype=np.float64)
              if env.ground is not None else None)
    zones = engine.slow_zones
    zfactor = engine.slow_zone_config.speed_factor if engine.slow_zone_config else 1.0

    def snap() -> np.ndarray:
        return np.array([[u.pos.x, u.pos.y] for u in env.uavs], dtype=np.float64)

    R = np.zeros(N_COMP)
    path_total = 0.0
    zone_steps = risk_steps = prev_done = steps = changes = 0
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

        nodes = cur if ground is None else np.vstack([cur, ground])
        b, ia, ib = bottleneck_edge(pairwise_distances(nodes))
        ratio = b / thr
        disconnected = ratio > 1.0
        max_link = max(max_link, ratio)
        risk_steps += ratio > MARGIN_ALARM_RATIO

        # ziyaret birimi: gereken ziyaretlerden yapilanlar (tek modda hedef sayisi)
        remaining = remaining_visits(env.goals, K)
        done_now = total_needed - remaining
        new_visits = max(0, done_now - prev_done)
        prev_done = done_now
        success = remaining == 0 and not disconnected

        n_changes = len(getattr(engine, "last_plan_changes", ()))
        changes += n_changes
        R += team_reward(cfg, new_visits, remaining, disconnected, success, steps_left=limit - steps,
                         total_visits=total_needed, limit=limit, timeout=steps >= limit)
        R[C_SWITCH] -= switch_penalty(cfg, limit) * n_changes

        if disconnected:
            end = "network_disconnected"
            # Nerede koptu: en zayif halkanin iki ucu (drone no ve konum).
            # drone no 1..N; ground = 0
            na, nb = (0 if ia >= cond.uavs else ia + 1), (0 if ib >= cond.uavs else ib + 1)
            disc = {
                "disc_step": steps, "disc_drone_a": na, "disc_drone_b": nb,
                "disc_ax": float(nodes[ia, 0]), "disc_ay": float(nodes[ia, 1]),
                "disc_bx": float(nodes[ib, 0]), "disc_by": float(nodes[ib, 1]),
                "disc_length": float(b),
            }
            break
        if success:
            end = "all_goals_visited"
            break
        if stop is not None and stop not in ("time_elapsed", "budget_cut"):
            break
    if end == "timeout" and steps < limit:
        end = "budget_cut"
    engine.stop_simulation()
    elapsed = time.perf_counter() - t0

    done_visits = total_needed - remaining_visits(env.goals, K)
    goals_done = sum(1 for g in env.goals if g.visit_count >= K)
    hits = sum(engine.wall_hits.values())
    stalls = sum(engine.wall_stalls.values())
    row = {
        "env": cond.env, "visit": cond.visit, "ground": cond.ground,
        "thr": cond.thr, "uavs": cond.uavs, "goals": cond.goals,
        "walls": cond.walls, "zones": cond.zones, "visits_required": K,
        "world_split": world.split, "world_index": world.index,
        "world_hash": world.fingerprint, "layout_hash": world.layout_fingerprint(cond.thr, cond.uavs),
        "goal_hash": world.goal_fingerprint(cond.uavs, cond.thr, cond.has_ground),
        "max_steps": limit, "ref_steps": ref_steps, "time_used": steps / max(limit, 1),
        "end": end, "success": int(end == "all_goals_visited"), "cut": int(end == "budget_cut"),
        "disconnect": int(end == "network_disconnected"), "timeout": int(end == "timeout"),
        # visited = yapilan (gerekli) ziyaret sayisi; coverage = visited / gereken
        "visited": done_visits, "goals_done": goals_done,
        "coverage": done_visits / max(total_needed, 1), "steps": steps,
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
