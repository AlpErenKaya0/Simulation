"""
Paylasilan (parameter sharing) DQN ajani — mimari v2 (bkz. docs/MIMARI_V2.md).

- Tek global ag, tum drone'lar, tum ortamlar, tum esikler (D1).
- Her adimda karar (D6): her drone her adim bir aday secer; "keep" daima var.
- Odul ayristirmasi (D7, D8): ag her odul bileseni icin ayri Q basi uretir
  (ziyaret, basari, kopma, adim, degisim). Toplam Q = baslarin toplami; eylem
  toplam Q ile secilir; her bas kendi bileseninin hedefiyle egitilir.
- Ag MLP'dir (D9); derinlik/genislik AgentConfig'ten gelir.
- Davranis kurali yok. Yalnizca yapisal gecerlilik maskesi var: Visited /
  baskasina atanmis hedefe atama yok, kendine lider olma yok, takip dongusu yok,
  motorun plan uygulama sirasiyla celisen atama yok.

Bu modul motordan bagimsizdir: girdi bir Snapshot'tir (ham durum). Ayni
Snapshot'tan ayni gozlem ve ayni aday listesi deterministik olarak uretilir;
global ogrenici diske yazilmis ham durumlardan ozellikleri yeniden hesaplar.
"""

from __future__ import annotations

import copy
import math
import os
import random
from dataclasses import asdict, dataclass, fields
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

# ====================================================================== #
# Yapilandirma                                                           #
# ====================================================================== #

OBSERVATION_VERSION = 9

ROLES = ("Free", "Leader", "Slave", "Relay")
ROLE_INDEX = {r: i for i, r in enumerate(ROLES)}
FREE, LEADER, SLAVE, RELAY = range(4)

KINDS = ("keep", "free", "leader", "slave", "relay")
KEEP, KFREE, KLEADER, KSLAVE, KRELAY = range(5)
# engine._apply_plan isleme sirasi: free_uav_ids -> goal -> relay -> slave
APPLY_STAGE = {KFREE: 0, KLEADER: 1, KRELAY: 2, KSLAVE: 3}

COMPONENTS = ("visit", "success", "disconnect", "step", "switch")
N_COMP = len(COMPONENTS)
C_VISIT, C_SUCCESS, C_DISCONNECT, C_STEP, C_SWITCH = range(N_COMP)

CANVAS_W, CANVAS_H = 960.0, 760.0
DIAG = math.hypot(CANVAS_W, CANVAS_H)
DIST_CLIP = 10.0          # esik biriminde mesafe kirpma
TIME_CAP = 200.0          # rolde/kararda gecen adim kirpma
MAX_UAVS_NORM = 20.0
MAX_GOALS_NORM = 100.0
THR_NORM = 500.0
MARGIN_ALARM_RATIO = 0.9
GOAL_RINGS_PX = (150.0, 400.0)   # hedef histogrami halkalari (piksel)
SECTORS = 8
GOAL_DENSITY_RADIUS = 150.0
MAX_EPISODE_STEPS = 4_000


@dataclass(frozen=True)
class AgentConfig:
    # Ag (D9)
    hidden: int = 256
    enc_layers: int = 2
    head_layers: int = 2
    # Ogrenme
    lr: float = 3e-4
    weight_decay: float = 1e-4
    gamma: float = 0.995          # ortam adimi basina; gecis indirimi gamma^k
    batch_size: int = 64
    tau: float = 0.005            # Polyak
    grad_clip: float = 10.0
    # Odul (D7)
    reward_visit: float = 1.0
    reward_success: float = 5.0
    step_cost: float = 0.002
    disconnect_base: float = 2.0
    switch_cost: float = 0.02
    # Karar ve kesif
    keep_chunk: int = 10          # "keep" gecisleri en fazla bu kadar adimda bir kapanir
    explore_keep_prob: float = 0.95
    # Gozlem / aday
    k_uavs: int = 6
    k_goals: int = 8
    max_goal_candidates: int = 24
    obs_version: int = OBSERVATION_VERSION

    @property
    def obs_dim(self) -> int:
        return 10 + 13 + 4 + 2 + self.k_uavs * 14 + self.k_goals * 8 + SECTORS * 3 + SECTORS * 2

    @property
    def cand_dim(self) -> int:
        return 24

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict) -> "AgentConfig":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


# ====================================================================== #
# Odul                                                                   #
# ====================================================================== #

def team_reward(cfg: AgentConfig, new_visits: int, remaining: int,
                disconnected: bool, success: bool) -> np.ndarray:
    """Bir adimin TAKIM odul bilesenleri (degisim bileseni drone basina ayri)."""
    if new_visits < 0 or remaining < 0:
        raise ValueError("new_visits ve remaining negatif olamaz.")
    r = np.zeros(N_COMP, dtype=np.float64)
    r[C_STEP] = -cfg.step_cost
    r[C_VISIT] = cfg.reward_visit * new_visits
    if disconnected:
        # Kalan potansiyel oduldan buyuk olmali; yoksa erken kopma, gelecekteki
        # adim maliyetinden kacmanin yolu olur.
        r[C_DISCONNECT] = -(cfg.disconnect_base + cfg.reward_visit * remaining + cfg.reward_success)
    elif success:
        r[C_SUCCESS] = cfg.reward_success
    return r


# ====================================================================== #
# Graf yardimcilari                                                      #
# ====================================================================== #

def pairwise_distances(points: np.ndarray) -> np.ndarray:
    p = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    d = p[:, None, :] - p[None, :, :]
    return np.sqrt((d ** 2).sum(-1))


def bottleneck_edge(dist: np.ndarray) -> Tuple[float, int, int]:
    """Minimum yayilan agacin en uzun kenari (agin en zayif halkasi)."""
    n = dist.shape[0]
    if n < 2:
        return 0.0, -1, -1
    in_tree = np.zeros(n, dtype=bool)
    in_tree[0] = True
    best = dist[0].astype(np.float64).copy()
    parent = np.zeros(n, dtype=np.int64)
    worst, wa, wb = 0.0, -1, -1
    for _ in range(n - 1):
        masked = np.where(in_tree, np.inf, best)
        j = int(np.argmin(masked))
        if masked[j] > worst:
            worst, wa, wb = float(masked[j]), int(parent[j]), j
        in_tree[j] = True
        upd = (~in_tree) & (dist[j] < best)
        best[upd] = dist[j][upd]
        parent[upd] = j
    return worst, wa, wb


def articulation_points(adj: np.ndarray) -> np.ndarray:
    """Eklem noktalari (Tarjan). adj: (n,n) bool, kosegen False."""
    n = adj.shape[0]
    disc = [-1] * n
    low = [0] * n
    parent = [-1] * n
    art = np.zeros(n, dtype=bool)
    t = 0
    nbrs = [np.flatnonzero(adj[i]).tolist() for i in range(n)]
    for root in range(n):
        if disc[root] != -1:
            continue
        children = 0
        stack = [(root, iter(nbrs[root]))]
        disc[root] = low[root] = t
        t += 1
        while stack:
            u, it = stack[-1]
            advanced = False
            for v in it:
                if disc[v] == -1:
                    parent[v] = u
                    if u == root:
                        children += 1
                    disc[v] = low[v] = t
                    t += 1
                    stack.append((v, iter(nbrs[v])))
                    advanced = True
                    break
                if v != parent[u]:
                    low[u] = min(low[u], disc[v])
            if advanced:
                continue
            stack.pop()
            if stack:
                p = stack[-1][0]
                low[p] = min(low[p], low[u])
                if p != root and low[u] >= disc[p]:
                    art[p] = True
        if children > 1:
            art[root] = True
    return art


def compute_relay_point(node_pos: np.ndarray, leader_idx: int, exclude: Set[int]) -> np.ndarray:
    """Lider ile, liderin ekibi disindaki en yakin ag dugumunun orta noktasi (kural, D10)."""
    leader_pos = node_pos[leader_idx]
    best_idx, best_d = None, np.inf
    for j in range(node_pos.shape[0]):
        if j == leader_idx or j in exclude:
            continue
        d = float(np.linalg.norm(node_pos[j] - leader_pos))
        if d < best_d:
            best_idx, best_d = j, d
    if best_idx is None:
        return leader_pos.copy()
    return (leader_pos + node_pos[best_idx]) / 2.0


# ====================================================================== #
# Ham durum                                                              #
# ====================================================================== #

@dataclass
class Snapshot:
    """Bir adimin ham durumu. Gozlem ve adaylar YALNIZCA bundan uretilir."""
    pos: np.ndarray          # (N,2) float
    motion: np.ndarray       # (N,2) son adimin gerceklesen yer degistirmesi
    role: np.ndarray         # (N,) int  FREE/LEADER/SLAVE/RELAY
    target: np.ndarray       # (N,) int  hedef indeksi ya da -1
    leader: np.ndarray       # (N,) int  drone indeksi ya da -1
    relay: np.ndarray        # (N,2) relay noktasi; yoksa nan
    t_role: np.ndarray       # (N,) rolde gecen adim
    t_switch: np.ndarray     # (N,) son kendi karar degisikliginden beri gecen adim
    goal_state: np.ndarray   # (M,) int 0 Free, 1 Assigned, 2 Visited
    goal_pos: np.ndarray     # (M,2)
    thr: float
    speed: float
    step: int
    max_steps: int

    @property
    def n(self) -> int:
        return int(self.pos.shape[0])

    @property
    def m(self) -> int:
        return int(self.goal_pos.shape[0])

    def pack(self) -> Dict[str, np.ndarray]:
        """Diske yazilacak kompakt bicim (hedef konumlari dunyadan gelir, yazilmaz)."""
        return {
            "pos": self.pos.astype(np.float32), "motion": self.motion.astype(np.float32),
            "role": self.role.astype(np.int8), "target": self.target.astype(np.int16),
            "leader": self.leader.astype(np.int16), "relay": self.relay.astype(np.float32),
            "t_role": np.minimum(self.t_role, 32000).astype(np.int16),
            "t_switch": np.minimum(self.t_switch, 32000).astype(np.int16),
            "goal_state": self.goal_state.astype(np.int8),
            "step": np.int32(self.step),
        }

    @classmethod
    def unpack(cls, d: Dict, goal_pos: np.ndarray, thr: float, speed: float, max_steps: int) -> "Snapshot":
        return cls(
            pos=np.asarray(d["pos"], np.float64), motion=np.asarray(d["motion"], np.float64),
            role=np.asarray(d["role"], np.int64), target=np.asarray(d["target"], np.int64),
            leader=np.asarray(d["leader"], np.int64), relay=np.asarray(d["relay"], np.float64),
            t_role=np.asarray(d["t_role"], np.float64), t_switch=np.asarray(d["t_switch"], np.float64),
            goal_state=np.asarray(d["goal_state"], np.int64),
            goal_pos=np.asarray(goal_pos, np.float64),
            thr=float(thr), speed=float(speed), step=int(d["step"]), max_steps=int(max_steps),
        )


def _rel_block(origin: np.ndarray, point: np.ndarray, valid: np.ndarray, thr: float) -> np.ndarray:
    """[var mi, dx/DIAG, dy/DIAG, min(mesafe/thr, 10)/10]; origin/point (...,2)."""
    d = point - origin
    dist = np.hypot(d[..., 0], d[..., 1])
    out = np.stack([
        np.ones_like(dist), d[..., 0] / DIAG, d[..., 1] / DIAG,
        np.minimum(dist / thr, DIST_CLIP) / DIST_CLIP,
    ], axis=-1)
    out = np.where(valid[..., None], out, 0.0)
    return np.nan_to_num(out, nan=0.0)


# ====================================================================== #
# Ozellik cikarimi (vektorel)                                            #
# ====================================================================== #

class Features:
    """Bir Snapshot icin gozlem ve adaylar. Ortak hesaplar bir kez yapilir."""

    def __init__(self, snap: Snapshot, cfg: AgentConfig) -> None:
        self.s = snap
        self.cfg = cfg
        n, m, thr = snap.n, snap.m, max(snap.thr, 1e-6)
        self.thr = thr
        self.dist_uu = pairwise_distances(snap.pos)
        b, a, c = bottleneck_edge(self.dist_uu)
        self.ratio = b / thr
        self.bott_nodes = {a, c}
        adj = (self.dist_uu <= thr) & ~np.eye(n, dtype=bool)
        connected = self.ratio <= 1.0
        self.articulation = articulation_points(adj) if (connected and n > 2) else np.zeros(n, bool)

        gp = snap.goal_pos
        self.unvisited = snap.goal_state != 2
        self.free_goal = snap.goal_state == 0
        dgu = gp[:, None, :] - snap.pos[None, :, :]
        self.dist_gu = np.sqrt((dgu ** 2).sum(-1)) if m else np.zeros((0, n))   # (M,N)
        # her hedefe en yakin iki drone (bir drone haric en yakin icin)
        if n >= 2 and m:
            order = np.argsort(self.dist_gu, axis=1)
            self.g_near1 = order[:, 0]
            self.g_d1 = self.dist_gu[np.arange(m), order[:, 0]]
            self.g_d2 = self.dist_gu[np.arange(m), order[:, 1]]
        elif m:
            self.g_near1 = np.zeros(m, int)
            self.g_d1 = self.dist_gu[:, 0]
            self.g_d2 = np.full(m, np.inf)
        # hedef-hedef: en yakin diger ziyaret edilmemis hedef, yogunluk
        if m:
            dgg = pairwise_distances(gp)
            np.fill_diagonal(dgg, np.inf)
            masked = np.where(self.unvisited[None, :], dgg, np.inf)
            self.g_nearest_other = masked.min(axis=1)
            self.g_density = (masked < GOAL_DENSITY_RADIUS).sum(axis=1)
        # takip zinciri: anc[v, x] = x, v'nin (kendisi dahil) lider zincirinde mi
        anc = np.zeros((n, n), dtype=bool)
        for v in range(n):
            x, seen = v, 0
            while x >= 0 and not anc[v, x] and seen <= n:
                anc[v, x] = True
                x = int(snap.leader[x]) if snap.role[x] in (SLAVE, RELAY) else -1
                seen += 1
        self.anc = anc
        self.followers = np.array([
            int(((snap.role == SLAVE) | (snap.role == RELAY))[snap.leader == v].sum()) for v in range(n)
        ]) if n else np.zeros(0, int)
        self.cur_point, self.cur_valid = self._current_points()

    # ------------------------------------------------------------------ #
    def _current_points(self) -> Tuple[np.ndarray, np.ndarray]:
        s = self.s
        n = s.n
        pt = np.zeros((n, 2))
        ok = np.zeros(n, dtype=bool)
        for i in range(n):
            r = s.role[i]
            if r == LEADER and 0 <= s.target[i] < s.m:
                pt[i], ok[i] = s.goal_pos[s.target[i]], True
            elif r == SLAVE and s.leader[i] >= 0:
                pt[i], ok[i] = s.pos[s.leader[i]], True
            elif r == RELAY:
                if not np.isnan(s.relay[i]).any():
                    pt[i], ok[i] = s.relay[i], True
                elif s.leader[i] >= 0:
                    pt[i], ok[i] = s.pos[s.leader[i]], True
        return pt, ok

    # ------------------------------------------------------------------ #
    def observations(self, drones: Optional[Sequence[int]] = None) -> np.ndarray:
        s, cfg, thr = self.s, self.cfg, self.thr
        n, m = s.n, s.m
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        k = drones.shape[0]
        remaining = int(self.unvisited.sum())
        visited = m - remaining

        glob = np.array([
            visited / m if m else 1.0,
            remaining / MAX_GOALS_NORM,
            math.log1p(remaining) / math.log1p(MAX_GOALS_NORM),
            n / MAX_UAVS_NORM,
            thr / THR_NORM,
            math.log(max(thr, 1.0) / 50.0) / math.log(10.0),
            min(self.ratio, 3.0) / 3.0,
            float(self.ratio > MARGIN_ALARM_RATIO),
            s.step / s.max_steps if s.max_steps else 0.0,
            min(s.speed / thr, 1.0),
        ])
        out = [np.repeat(glob[None, :], k, axis=0)]

        role1h = np.eye(4)[s.role[drones]]
        sp = max(s.speed, 1e-6)
        mot = np.clip(s.motion[drones] / sp, -1.0, 1.0)
        d_uu = self.dist_uu[drones].copy()
        d_uu[np.arange(k), drones] = np.inf
        near = d_uu.min(axis=1) if n > 1 else np.full(k, np.inf)
        near = np.minimum(near / thr, DIST_CLIP) / DIST_CLIP
        selfb = np.column_stack([
            role1h,
            np.minimum(s.t_role[drones], TIME_CAP) / TIME_CAP,
            np.minimum(s.t_switch[drones], TIME_CAP) / TIME_CAP,
            mot,
            near,
            np.array([float(i in self.bott_nodes) for i in drones]),
            self.articulation[drones].astype(float),
            s.pos[drones, 0] / CANVAS_W, s.pos[drones, 1] / CANVAS_H,
        ])
        out.append(selfb)
        me = s.pos[drones]
        out.append(_rel_block(me, self.cur_point[drones], self.cur_valid[drones], thr))

        # diger drone'larin merkezi
        if n > 1:
            tot = s.pos.sum(0)
            cen = (tot[None, :] - me) / (n - 1)
            out.append((cen - me) / DIAG)
        else:
            out.append(np.zeros((k, 2)))

        # en yakin K drone
        KU = cfg.k_uavs
        ublk = np.zeros((k, KU, 14))
        if n > 1:
            order = np.argsort(d_uu, axis=1)[:, : min(KU, n - 1)]
            for col in range(order.shape[1]):
                v = order[:, col]
                blk = np.zeros((k, 14))
                blk[:, 0:4] = _rel_block(me, s.pos[v], np.ones(k, bool), thr)
                blk[:, 4:8] = np.eye(4)[s.role[v]]
                blk[:, 8] = (s.leader[v] == drones) & np.isin(s.role[v], (SLAVE, RELAY))
                blk[:, 9] = (s.leader[drones] == v) & np.isin(s.role[drones], (SLAVE, RELAY))
                blk[:, 10:14] = _rel_block(me, self.cur_point[v], self.cur_valid[v], thr)
                ublk[:, col] = blk
        out.append(ublk.reshape(k, -1))

        # en yakin K ziyaret edilmemis hedef
        KG = cfg.k_goals
        gblk = np.zeros((k, KG, 8))
        if m and remaining:
            dg = self.dist_gu[:, drones].T.copy()           # (k,M)
            dg[:, ~self.unvisited] = np.inf
            order = np.argsort(dg, axis=1)[:, : min(KG, remaining)]
            for col in range(order.shape[1]):
                g = order[:, col]
                blk = np.zeros((k, 8))
                blk[:, 0:4] = _rel_block(me, s.goal_pos[g], np.ones(k, bool), thr)
                blk[:, 4] = s.goal_state[g] == 1
                blk[:, 5] = (s.role[drones] == LEADER) & (s.target[drones] == g)
                other = np.where(self.g_near1[g] == drones, self.g_d2[g], self.g_d1[g])
                blk[:, 6] = np.minimum(other / thr, DIST_CLIP) / DIST_CLIP
                blk[:, 7] = self.g_near1[g] == drones
                gblk[:, col] = blk
        out.append(gblk.reshape(k, -1))

        # kutupsal histogramlar: tum ziyaret edilmemis hedefler ve tum drone'lar
        ghist = np.zeros((k, SECTORS * 3))
        if m and remaining:
            gi = np.flatnonzero(self.unvisited)
            dv = s.goal_pos[gi][None, :, :] - me[:, None, :]
            ang = np.arctan2(dv[..., 1], dv[..., 0])
            sec = np.minimum(((ang + np.pi) / (2 * np.pi) * SECTORS).astype(int), SECTORS - 1)
            dist = np.hypot(dv[..., 0], dv[..., 1])
            ring = np.digitize(dist, GOAL_RINGS_PX)
            idx = ring * SECTORS + sec
            rows = np.repeat(np.arange(k), gi.shape[0])
            np.add.at(ghist, (rows, idx.ravel()), 1.0)
        out.append(np.log1p(ghist) / math.log1p(MAX_GOALS_NORM))

        uhist = np.zeros((k, SECTORS * 2))
        if n > 1:
            dv = s.pos[None, :, :] - me[:, None, :]
            ang = np.arctan2(dv[..., 1], dv[..., 0])
            sec = np.minimum(((ang + np.pi) / (2 * np.pi) * SECTORS).astype(int), SECTORS - 1)
            ring = (np.hypot(dv[..., 0], dv[..., 1]) > thr).astype(int)
            idx = ring * SECTORS + sec
            mask = np.ones((k, n), bool)
            mask[np.arange(k), drones] = False
            rows = np.repeat(np.arange(k), n).reshape(k, n)
            np.add.at(uhist, (rows[mask], idx[mask]), 1.0)
        out.append(np.log1p(uhist) / math.log1p(MAX_UAVS_NORM))

        obs = np.concatenate(out, axis=1).astype(np.float32)
        if obs.shape[1] != cfg.obs_dim:
            raise RuntimeError(f"Gozlem boyutu {obs.shape[1]} != {cfg.obs_dim}")
        return obs

    # ------------------------------------------------------------------ #
    def candidates(self, drones: Optional[Sequence[int]] = None):
        """Adaylar. Doner: owner (R,), kind (R,), ref (R,), feats (R, cand_dim).
        Her drone'un ilk adayi daima keep'tir."""
        s, cfg, thr = self.s, self.cfg, self.thr
        n, m = s.n, s.m
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        owner: List[int] = []
        kind: List[int] = []
        ref: List[int] = []
        L = cfg.max_goal_candidates
        for d in drones:
            d = int(d)
            owner.append(d); kind.append(KEEP); ref.append(-1)
            if s.role[d] != FREE:
                owner.append(d); kind.append(KFREE); ref.append(-1)
            if m:
                dg = np.where(self.free_goal, self.dist_gu[:, d], np.inf)
                if s.role[d] == LEADER and 0 <= s.target[d] < m:
                    dg[s.target[d]] = np.inf
                cnt = int(np.isfinite(dg).sum())
                if cnt:
                    gs = np.argsort(dg)[: min(L, cnt)]
                    owner += [d] * len(gs); kind += [KLEADER] * len(gs); ref += gs.tolist()
            for v in range(n):
                if v == d or self.anc[v, d]:      # kendisi ya da dongu
                    continue
                if not (s.role[d] == SLAVE and s.leader[d] == v):
                    owner.append(d); kind.append(KSLAVE); ref.append(v)
                if not (s.role[d] == RELAY and s.leader[d] == v):
                    owner.append(d); kind.append(KRELAY); ref.append(v)
        owner_a = np.asarray(owner, dtype=np.int64)
        kind_a = np.asarray(kind, dtype=np.int64)
        ref_a = np.asarray(ref, dtype=np.int64)
        return owner_a, kind_a, ref_a, self.candidate_features(owner_a, kind_a, ref_a)

    def candidate_features(self, owner: np.ndarray, kind: np.ndarray, ref: np.ndarray) -> np.ndarray:
        s, thr = self.s, self.thr
        R = owner.shape[0]
        f = np.zeros((R, 24))
        f[np.arange(R), kind] = 1.0                       # 0..4 tur
        f[:, 5] = kind != KEEP                            # degisim mi
        me = s.pos[owner]
        pt = np.zeros((R, 2))
        ok = np.zeros(R, dtype=bool)
        k_keep = kind == KEEP
        pt[k_keep], ok[k_keep] = self.cur_point[owner[k_keep]], self.cur_valid[owner[k_keep]]
        k_lead = kind == KLEADER
        pt[k_lead], ok[k_lead] = s.goal_pos[ref[k_lead]], True
        k_ur = (kind == KSLAVE) | (kind == KRELAY)
        pt[k_ur], ok[k_ur] = s.pos[ref[k_ur]], True
        f[:, 6:10] = _rel_block(me, pt, ok, thr)
        if k_lead.any():
            g = ref[k_lead]
            o = owner[k_lead]
            other = np.where(self.g_near1[g] == o, self.g_d2[g], self.g_d1[g])
            f[k_lead, 10] = np.minimum(other / thr, DIST_CLIP) / DIST_CLIP
            f[k_lead, 11] = np.minimum(self.g_nearest_other[g] / thr, DIST_CLIP) / DIST_CLIP
            f[k_lead, 12] = np.minimum(self.g_density[g], 10) / 10.0
        if k_ur.any():
            v = ref[k_ur]
            o = owner[k_ur]
            f[k_ur, 13:17] = np.eye(4)[s.role[v]]
            f[k_ur, 17] = (s.leader[v] == o) & np.isin(s.role[v], (SLAVE, RELAY))
            f[k_ur, 18] = np.minimum(self.followers[v], 4) / 4.0
            f[k_ur, 19:23] = _rel_block(me[k_ur], self.cur_point[v], self.cur_valid[v], thr)
        f[k_keep, 23] = np.minimum(s.t_role[owner[k_keep]], TIME_CAP) / TIME_CAP
        return f.astype(np.float32)


# ====================================================================== #
# Ayni adimdaki kararlarin tutarliligi (motoru taklit eder)              #
# ====================================================================== #

class VirtualRoles:
    """Ayni adimda once atanan drone'un secimi, sonrakinin GECERLILIGINI etkiler.

    Motor (engine._apply_plan) atamalari ture gore isler: free -> goal -> relay
    -> slave; her atama once _free_uav cagirir (ekip dagilir, hedef birakilir).
    Bu sinif ayni mantigi sanal olarak uygular; boylece plan motorda beklenen
    rolleri uretir ve iki drone ayni hedefe ya da birbirine (dongu) yonelmez.
    """

    def __init__(self, snap: Snapshot, node_pos: np.ndarray) -> None:
        self.role = snap.role.copy()
        self.target = snap.target.copy()
        self.leader = snap.leader.copy()
        self.relay = snap.relay.copy()
        self.goal_state = snap.goal_state.copy()
        self.node_pos = node_pos
        self.released: Set[int] = set()
        self.new_kind: Dict[int, int] = {}

    def _cycle(self, d: int, v: int) -> bool:
        x, seen = v, 0
        while x >= 0 and seen <= len(self.role):
            if x == d:
                return True
            x = int(self.leader[x]) if self.role[x] in (SLAVE, RELAY) else -1
            seen += 1
        return False

    def valid(self, d: int, kind: int, ref: int) -> bool:
        if kind == KEEP:
            return True
        if kind == KFREE:
            return self.role[d] != FREE
        if kind == KLEADER:
            return (self.goal_state[ref] == 0 and ref not in self.released
                    and not (self.role[d] == LEADER and self.target[d] == ref))
        if ref == d or self._cycle(d, ref):
            return False
        if kind == KSLAVE:
            return not (self.role[d] == SLAVE and self.leader[d] == ref)
        # Bu adimda Slave olan drone'a Relay atanamaz: motor relay'i slave'den once
        # isler; liderin _free_uav'i relay'i hemen dusurur.
        return (not (self.role[d] == RELAY and self.leader[d] == ref)
                and self.new_kind.get(ref) != KSLAVE)

    def _release(self, d: int, new_kind: int) -> None:
        g = int(self.target[d])
        if g >= 0 and self.goal_state[g] == 1:
            self.goal_state[g] = 0
            self.released.add(g)
        self.target[d] = -1
        self.leader[d] = -1
        self.relay[d] = np.nan
        self.role[d] = FREE
        stage = APPLY_STAGE[new_kind]
        for x in range(len(self.role)):
            if self.role[x] not in (SLAVE, RELAY) or self.leader[x] != d:
                continue
            if x in self.new_kind and APPLY_STAGE[self.new_kind[x]] > stage:
                continue      # motor bu takipciyi liderin atamasindan SONRA isler
            self.role[x] = FREE
            self.leader[x] = -1
            self.relay[x] = np.nan

    def apply(self, d: int, kind: int, ref: int) -> Optional[np.ndarray]:
        """Atamayi uygular; relay ise relay noktasini dondurur."""
        if kind == KEEP:
            return None
        self._release(d, kind)
        point = None
        if kind == KLEADER:
            self.role[d], self.target[d] = LEADER, ref
            self.goal_state[ref] = 1
        elif kind == KSLAVE:
            self.role[d], self.leader[d] = SLAVE, ref
        elif kind == KRELAY:
            self.role[d], self.leader[d] = RELAY, ref
            exclude = {d} | {x for x in range(len(self.role))
                             if self.role[x] in (SLAVE, RELAY) and self.leader[x] == ref}
            point = compute_relay_point(self.node_pos, ref, exclude)
            self.relay[d] = point
        self.new_kind[d] = kind
        return point


# ====================================================================== #
# Ag: ayristirilmis Q (decomposed)                                       #
# ====================================================================== #

def _mlp(inp: int, hidden: int, layers: int) -> nn.Sequential:
    mods: List[nn.Module] = []
    d = inp
    for _ in range(max(1, layers)):
        mods += [nn.Linear(d, hidden), nn.LayerNorm(hidden), nn.ReLU()]
        d = hidden
    return nn.Sequential(*mods)


class DecomposedQNet(nn.Module):
    """Q_c(gozlem, aday), c = odul bileseni. Toplam Q = sum_c Q_c."""

    def __init__(self, cfg: AgentConfig) -> None:
        super().__init__()
        self.obs_enc = _mlp(cfg.obs_dim, cfg.hidden, cfg.enc_layers)
        self.cand_enc = _mlp(cfg.cand_dim, cfg.hidden, cfg.enc_layers)
        self.head = nn.Sequential(_mlp(2 * cfg.hidden, cfg.hidden, cfg.head_layers),
                                  nn.Linear(cfg.hidden, N_COMP))

    def forward(self, obs: torch.Tensor, cands: torch.Tensor) -> torch.Tensor:
        """obs (B,O), cands (B,C,F) -> (B,C,N_COMP)."""
        o = self.obs_enc(obs).unsqueeze(1).expand(-1, cands.shape[1], -1)
        return self.head(torch.cat([o, self.cand_enc(cands)], dim=-1))

    def forward_flat(self, obs: torch.Tensor, cands: torch.Tensor, owner: torch.Tensor) -> torch.Tensor:
        """obs (K,O), cands (R,F), owner (R,) satir indeksi -> (R,N_COMP)."""
        o = self.obs_enc(obs)[owner]
        return self.head(torch.cat([o, self.cand_enc(cands)], dim=-1))


# ====================================================================== #
# Gecis ve replay                                                        #
# ====================================================================== #

@dataclass
class Transition:
    obs: np.ndarray            # (O,) float16
    cands: np.ndarray          # (C,F) float16
    action: int
    reward: np.ndarray         # (N_COMP,) gamma^i ile indirimli toplam
    discount: float            # gamma^k
    done: bool                 # yalnizca gercek terminal (kopma/basari)
    next_obs: Optional[np.ndarray]
    next_cands: Optional[np.ndarray]


class ReplayBuffer:
    def __init__(self, capacity: int) -> None:
        self.capacity = int(capacity)
        self.data: List[Transition] = []
        self.pos = 0

    def __len__(self) -> int:
        return len(self.data)

    def append(self, t: Transition) -> None:
        if len(self.data) < self.capacity:
            self.data.append(t)
        else:
            self.data[self.pos] = t
            self.pos = (self.pos + 1) % self.capacity

    def sample(self, n: int, rng: random.Random) -> List[Transition]:
        return rng.sample(self.data, n)


def collate(batch: Sequence[Transition], cfg: AgentConfig):
    b = len(batch)
    F_ = cfg.cand_dim
    obs = np.stack([t.obs for t in batch]).astype(np.float32)
    cmax = max(t.cands.shape[0] for t in batch)
    cands = np.zeros((b, cmax, F_), np.float32)
    for i, t in enumerate(batch):
        cands[i, : t.cands.shape[0]] = t.cands
    actions = np.array([t.action for t in batch], np.int64)
    rewards = np.stack([t.reward for t in batch]).astype(np.float32)
    disc = np.array([t.discount for t in batch], np.float32)
    dones = np.array([float(t.done or t.next_obs is None) for t in batch], np.float32)
    ncmax = max((t.next_cands.shape[0] if (not t.done and t.next_cands is not None) else 1) for t in batch)
    nobs = np.zeros((b, cfg.obs_dim), np.float32)
    ncands = np.zeros((b, ncmax, F_), np.float32)
    nmask = np.zeros((b, ncmax), bool)
    for i, t in enumerate(batch):
        if t.done or t.next_obs is None or t.next_cands is None:
            nmask[i, 0] = True   # kukla aday; (1 - done) ile sifirlanir
            continue
        c = t.next_cands.shape[0]
        nobs[i] = t.next_obs
        ncands[i, :c] = t.next_cands
        nmask[i, :c] = True
    return tuple(torch.as_tensor(x) for x in (obs, cands, actions, rewards, disc, dones, nobs, ncands, nmask))


# ====================================================================== #
# Ogrenici                                                               #
# ====================================================================== #

class Learner:
    """Online + hedef ag + optimizer. Yerel (kosul ici) ve global ogrenmede ayni."""

    def __init__(self, cfg: AgentConfig, seed: Optional[int] = None) -> None:
        if seed is not None:
            torch.manual_seed(seed)
        self.cfg = cfg
        self.online = DecomposedQNet(cfg)
        self.target = copy.deepcopy(self.online)
        for p in self.target.parameters():
            p.requires_grad_(False)
        self.optimizer = torch.optim.AdamW(self.online.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
        self.updates = 0
        self.last_loss: Optional[float] = None
        self.last_loss_comp: Optional[np.ndarray] = None

    @torch.no_grad()
    def q_flat(self, obs: np.ndarray, cands: np.ndarray, owner_row: np.ndarray) -> np.ndarray:
        q = self.online.forward_flat(torch.as_tensor(obs), torch.as_tensor(cands),
                                     torch.as_tensor(owner_row))
        return q.numpy().astype(np.float64)

    def train_batch(self, batch: Sequence[Transition]) -> float:
        cfg = self.cfg
        obs, cands, actions, rewards, disc, dones, nobs, ncands, nmask = collate(batch, cfg)
        q = self.online(obs, cands)                                    # (B,C,K)
        idx = actions.view(-1, 1, 1).expand(-1, 1, N_COMP)
        q_a = q.gather(1, idx).squeeze(1)                              # (B,K)
        with torch.no_grad():
            nq_online = self.online(nobs, ncands).sum(-1).masked_fill(~nmask, float("-inf"))
            a_star = nq_online.argmax(dim=1)                           # toplam Q'ya gore (D8)
            nq_t = self.target(nobs, ncands)
            nq = nq_t.gather(1, a_star.view(-1, 1, 1).expand(-1, 1, N_COMP)).squeeze(1)
            y = rewards + (disc * (1.0 - dones)).unsqueeze(1) * nq
        per = F.smooth_l1_loss(q_a, y, reduction="none").mean(0)        # bilesen basina
        loss = per.sum()
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(), cfg.grad_clip)
        self.optimizer.step()
        with torch.no_grad():
            for p, tp in zip(self.online.parameters(), self.target.parameters()):
                tp.mul_(1.0 - cfg.tau).add_(p, alpha=cfg.tau)
        self.updates += 1
        self.last_loss = float(loss.item())
        self.last_loss_comp = per.detach().numpy()
        return self.last_loss

    # ------------------------------------------------------------------ #
    def state(self) -> Dict:
        return {
            "config": self.cfg.to_dict(),
            "online": self.online.state_dict(),
            "target": self.target.state_dict(),
            "optimizer": self.optimizer.state_dict(),
            "updates": self.updates,
        }

    def load_state(self, payload: Dict, with_optimizer: bool = True) -> None:
        cfg = AgentConfig.from_dict(payload["config"])
        if cfg != self.cfg:
            raise ValueError(f"Kayit yapilandirmasi farkli: {cfg} != {self.cfg}")
        self.online.load_state_dict(payload["online"])
        self.target.load_state_dict(payload["target"])
        if with_optimizer and "optimizer" in payload:
            self.optimizer.load_state_dict(payload["optimizer"])
        self.updates = int(payload.get("updates", 0))

    def copy_weights_from(self, other: "Learner") -> None:
        self.online.load_state_dict(other.online.state_dict())
        self.target.load_state_dict(other.target.state_dict())


def save_checkpoint(path: str, learner: Learner, extra: Optional[Dict] = None,
                    with_optimizer: bool = True) -> None:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    payload = learner.state()
    if not with_optimizer:
        payload.pop("optimizer", None)
    payload["observation_version"] = OBSERVATION_VERSION
    payload["extra"] = extra or {}
    tmp = path + ".tmp"
    torch.save(payload, tmp)
    os.replace(tmp, path)


def load_checkpoint(path: str, with_optimizer: bool = True) -> Tuple[Learner, Dict]:
    payload = torch.load(path, map_location="cpu", weights_only=False)
    if payload.get("observation_version") != OBSERVATION_VERSION:
        raise ValueError(f"Gozlem surumu uyumsuz: {payload.get('observation_version')}")
    learner = Learner(AgentConfig.from_dict(payload["config"]))
    learner.load_state(payload, with_optimizer=with_optimizer)
    return learner, payload.get("extra", {})
