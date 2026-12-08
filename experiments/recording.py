"""
Kosul basina kayit (D14): bolum ozetleri, karar degisiklikleri, gecisler, ornek
yorungeler. Alan kontrolu:

- Bolum ozeti: bolum basina 1 satir (Parquet, zstd).
- Karar kaydi: yalnizca drone'un kararini DEGISTIRDIGI anlar (keep yazilmaz).
  Dunya + bu kayit ile bolum birebir yeniden oynatilabilir (tools/replay.py).
- Gecisler: global ogrenici icin ham durumlar (ozellik degil). Kosul basina
  iterasyonda en fazla `cap` gecis tutulur (deterministik rezervuar ornekleme);
  boylece kosullar veride esit agirlikta kalir ve disk/RAM sinirli olur.
- Yorunge: bolumlerin ~%1'inde her adimin konumu (float16) ve rolu (int8).
"""

from __future__ import annotations

import hashlib
import os
import random
from typing import Dict, List, Optional

import numpy as np

from experiments.storage import ensure_dir, write_parquet

SNAP_FIELDS = ("pos", "motion", "role", "target", "leader", "relay", "t_role", "t_switch", "goal_state",
               "goal_need", "goal_cool", "step")


def trajectory_selected(iteration: int, cond_key: str, episode: int, rate: float) -> bool:
    if rate <= 0:
        return False
    h = int.from_bytes(hashlib.sha256(f"traj|{iteration}|{cond_key}|{episode}".encode()).digest()[:4], "big")
    return (h % 10_000) < rate * 10_000


class ConditionRecorder:
    def __init__(self, cap: int, seed: int) -> None:
        self.cap = int(cap)
        self.rng = random.Random(seed)
        self.decisions: List[Dict] = []
        self.episodes: List[Dict] = []
        self.trans: List[Dict] = []
        self.seen = 0
        self.trajectories: Dict[str, np.ndarray] = {}
        self.ctx: Dict = {}

    # --- algoritmanin cagirdigi kancalar --- #
    def decision(self, row: Dict) -> None:
        self.decisions.append({**self.ctx, **row})

    def transition(self, rec: Dict) -> None:
        rec = {**rec, "world_index": self.ctx.get("world_index", -1), "episode": self.ctx.get("episode", -1)}
        self.seen += 1
        if len(self.trans) < self.cap:
            self.trans.append(rec)
        else:
            j = self.rng.randrange(self.seen)        # Algoritma R
            if j < self.cap:
                self.trans[j] = rec

    # --- kosucunun cagirdigi --- #
    def begin_episode(self, **ctx) -> None:
        self.ctx = dict(ctx)

    def end_episode(self, row: Dict, trajectory: Optional[Dict[str, np.ndarray]] = None) -> None:
        self.episodes.append(row)
        if trajectory is not None:
            e = self.ctx.get("episode", len(self.episodes) - 1)
            self.trajectories[f"ep{e:04d}_pos"] = trajectory["pos"]
            self.trajectories[f"ep{e:04d}_role"] = trajectory["role"]

    # --- yazim --- #
    def write(self, folder: str) -> Dict[str, int]:
        ensure_dir(folder)
        if self.decisions:
            write_parquet(os.path.join(folder, "decisions.parquet"), self.decisions, float32=True)
        if self.trans:
            save_transitions(os.path.join(folder, "transitions.npz"), self.trans)
        if self.trajectories:
            tmp = os.path.join(folder, "trajectories.tmp.npz")
            np.savez_compressed(tmp, **self.trajectories)
            os.replace(tmp, os.path.join(folder, "trajectories.npz"))
        # episodes.parquet EN SON yazilir: kosulun tamamlandigi isaretidir.
        write_parquet(os.path.join(folder, "episodes.parquet"), self.episodes)
        return {"episodes": len(self.episodes), "decisions": len(self.decisions),
                "transitions_kept": len(self.trans), "transitions_seen": self.seen}


def save_transitions(path: str, trans: List[Dict]) -> None:
    T = len(trans)
    out: Dict[str, np.ndarray] = {
        "drone": np.array([t["drone"] for t in trans], np.int16),
        "kind": np.array([t["kind"] for t in trans], np.int8),
        "ref": np.array([t["ref"] for t in trans], np.int16),
        "reward": np.stack([t["reward"] for t in trans]).astype(np.float32),
        "discount": np.array([t["discount"] for t in trans], np.float32),
        "done": np.array([t["done"] for t in trans], bool),
        "world_index": np.array([t["world_index"] for t in trans], np.int32),
        "episode": np.array([t["episode"] for t in trans], np.int32),
        "limit": np.array([t.get("limit", 0) for t in trans], np.int32),
    }
    for f in SNAP_FIELDS:
        out["s_" + f] = np.stack([np.asarray(t["s"][f]) for t in trans])
        ref = np.asarray(trans[0]["s"][f])
        out["n_" + f] = np.stack([
            np.asarray(t["s_next"][f]) if t["s_next"] is not None else np.zeros_like(ref)
            for t in trans
        ])
    tmp = path[:-4] + ".tmp.npz"
    np.savez_compressed(tmp, **out)
    os.replace(tmp, path)


def load_transitions(path: str) -> Dict[str, np.ndarray]:
    with np.load(path) as z:
        return {k: z[k] for k in z.files}
