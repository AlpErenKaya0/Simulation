"""
Paylasilan (parameter sharing) DQN ajani — mimari v2 (bkz. docs/MIMARI_V2.md).

- Tek global ag, tum drone'lar, tum ortamlar, tum esikler (D1).
- Her adimda karar (D6): her drone her adim bir aday secer; "keep" daima var.
- Odul ayristirmasi (D7, D8): ag her odul bileseni icin ayri Q basi uretir
  (ziyaret, basari, kopma, adim, degisim). Toplam Q = baslarin toplami; eylem
  toplam Q ile secilir; her bas kendi bileseninin hedefiyle egitilir.
- Ag MLP'dir (D9); derinlik/genislik AgentConfig'ten gelir. Tum hedefler ve
  tum drone'lar ayri ayri gorulur (D20): her hedef/drone ortak bir MLP'den
  (phi) gecer, ortalama ve maksimum ile havuzlanir (Deep Sets; attention yok).
- Ground varsa ag grafinin bir dugumudur (D19); coklu ziyarette hedef basina
  kalan ziyaret ve bekleme suresi gozleme girer (D18).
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

OBSERVATION_VERSION = 12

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
MAX_VISITS_NORM = 300.0   # en fazla hedef x en fazla ziyaret
COOLDOWN_NORM = 200.0
THR_NORM = 500.0
MARGIN_ALARM_RATIO = 0.9
GOAL_RINGS_PX = (150.0, 400.0)   # hedef histogrami halkalari (piksel)
SECTORS = 8
GOAL_DENSITY_RADIUS = 150.0
MAX_EPISODE_STEPS = 12_000   # D22: experiments.training.DEFAULT_MAX_STEPS ile ayni
GROUND_REACH_F = 0.8     # experiments.conditions.GROUND_REACH
GOAL_SET_DIM = 11
UAV_SET_DIM = 15


@dataclass(frozen=True)
class AgentConfig:
    # Ag (D9): gozlem yolu `hidden`, aday/puanlama yolu `head_hidden` genisliginde
    hidden: int = 256
    head_hidden: int = 128
    enc_layers: int = 2
    head_layers: int = 2
    # Ogrenme
    lr: float = 3e-4
    weight_decay: float = 1e-4
    gamma: float = 0.9995         # ortam adimi basina; gecis indirimi gamma^k (D27, P1)
    batch_size: int = 64
    tau: float = 0.005            # Polyak
    grad_clip: float = 10.0
    # Odul (D7, D24): GOREVE GORE NORMALIZE. V = gereken toplam ziyaret,
    # L = bolumun zaman siniri. Tum kosullarda ayni olcek:
    #   ziyaret  : reward_visit * (yeni ziyaret / V)   (gorevin tamami = reward_visit)
    #   basari   : reward_success
    #   adim     : -step_cost / L                       (sinirin tamami = step_cost)
    #   degisim  : -switch_steps * step_cost / L        (bir degisim = switch_steps adim)
    #   zaman asimi: -timeout_penalty * kalan/V           (bitirilmeyen is kadar; D27)
    #   kopma    : -(disconnect_base + reward_visit * kalan/V + reward_success
    #                + step_cost * kalan_adim / L)
    #   => kopma = (simdiden zaman asimina kadar beklemenin bedeli) - (disconnect_base
    #      + reward_success + (reward_visit - timeout_penalty) * kalan/V): her zaman
    #      en az disconnect_base + reward_success kadar kotu.
    reward_visit: float = 2.0
    timeout_penalty: float = 1.0
    reward_success: float = 1.0
    step_cost: float = 0.5
    disconnect_base: float = 1.0
    switch_steps: float = 10.0
    # Karar ve kesif
    keep_chunk: int = 10          # "keep" gecisleri en fazla bu kadar adimda bir kapanir
    # Kesifte "koru" olasiligi: 0.99 -> rastgele degisiklikler arasi ortalama
    # 100 adim; lider hedefine varabilir (0.95'te ~20 adim, ziyaret neredeyse yoktu).
    explore_keep_prob: float = 0.99
    # Kume kodlayicilari (D20): tum hedefler / tum drone'lar
    set_hidden: int = 128
    set_layers: int = 2
    # Gozlem / aday
    k_uavs: int = 6
    k_goals: int = 8
    max_goal_candidates: int = 0      # 0 = tum serbest hedefler aday (D20)
    obs_version: int = OBSERVATION_VERSION

    @property
    def obs_dim(self) -> int:
        return 14 + 13 + 4 + 2 + 5 + self.k_uavs * 14 + self.k_goals * 10 + SECTORS * 3 + SECTORS * 2

    @property
    def cand_dim(self) -> int:
        return 32

    def to_dict(self) -> Dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict) -> "AgentConfig":
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})


# ====================================================================== #
# Odul                                                                   #
# ====================================================================== #

def switch_penalty(cfg: AgentConfig, limit: int) -> float:
    """Bir karar degisikliginin maliyeti (pozitif sayi): switch_steps adimlik sure."""
    return cfg.switch_steps * cfg.step_cost / max(int(limit), 1)


def team_reward(cfg: AgentConfig, new_visits: int, remaining: int,
                disconnected: bool, success: bool, steps_left: int = 0,
                total_visits: int = 1, limit: int = 1, timeout: bool = False) -> np.ndarray:
    """Bir adimin TAKIM odul bilesenleri (degisim bileseni drone basina ayri).

    Gorevin buyuklugune gore normalize (D24): ziyaretler V'ye, sure L'ye bolunur;
    her kosulda gorevin tamami ayni olcektedir (en kotu kopma ~ -3.5).
    Kopma cezasi = taban + kaybedilen ziyaret payi + basari + KALAN SURENIN adim
    cezasi; boylece kopmak, zaman asimina kadar beklemekten HICBIR durumda
    daha ucuz degildir (erken kopma adim cezasindan kacis yolu olamaz).

    D27 (P1): zaman asimi artik bedava degil: bitirilmeyen is kadar ceza
    (-timeout_penalty * kalan/V, adim bileseninde). Oyalanmak, hedefe gitmekten
    pahali olur; kopma yine beklemekten en az 2 puan kotudur."""
    if new_visits < 0 or remaining < 0:
        raise ValueError("new_visits ve remaining negatif olamaz.")
    V = max(int(total_visits), 1)
    L = max(int(limit), 1)
    r = np.zeros(N_COMP, dtype=np.float64)
    r[C_STEP] = -cfg.step_cost / L
    r[C_VISIT] = cfg.reward_visit * new_visits / V
    if disconnected:
        r[C_DISCONNECT] = -(cfg.disconnect_base + cfg.reward_visit * remaining / V + cfg.reward_success
                            + cfg.step_cost * max(0, int(steps_left)) / L)
    elif success:
        r[C_SUCCESS] = cfg.reward_success
    elif timeout:
        r[C_STEP] -= cfg.timeout_penalty * remaining / V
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
    goal_need: Optional[np.ndarray] = None   # (M,) kalan ziyaret; None -> Visited degilse 1
    goal_cool: Optional[np.ndarray] = None   # (M,) yeniden serbest olmaya kalan adim
    ground: Optional[np.ndarray] = None      # (2,) yer istasyonu; None -> yok
    visits_required: int = 1
    cooldown: int = 0

    def __post_init__(self) -> None:
        m = self.goal_pos.shape[0]
        if self.goal_need is None:
            self.goal_need = (np.asarray(self.goal_state) != 2).astype(np.int64)
        if self.goal_cool is None:
            self.goal_cool = np.zeros(m)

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
            "goal_need": np.asarray(self.goal_need).astype(np.int8),
            "goal_cool": np.minimum(np.asarray(self.goal_cool), 32000).astype(np.int16),
            "step": np.int32(self.step),
        }

    @classmethod
    def unpack(cls, d: Dict, goal_pos: np.ndarray, thr: float, speed: float, max_steps: int,
               ground: Optional[np.ndarray] = None, visits_required: int = 1,
               cooldown: int = 0) -> "Snapshot":
        return cls(
            pos=np.asarray(d["pos"], np.float64), motion=np.asarray(d["motion"], np.float64),
            role=np.asarray(d["role"], np.int64), target=np.asarray(d["target"], np.int64),
            leader=np.asarray(d["leader"], np.int64), relay=np.asarray(d["relay"], np.float64),
            t_role=np.asarray(d["t_role"], np.float64), t_switch=np.asarray(d["t_switch"], np.float64),
            goal_state=np.asarray(d["goal_state"], np.int64),
            goal_pos=np.asarray(goal_pos, np.float64),
            thr=float(thr), speed=float(speed), step=int(d["step"]), max_steps=int(max_steps),
            goal_need=np.asarray(d["goal_need"], np.int64), goal_cool=np.asarray(d["goal_cool"], np.float64),
            ground=None if ground is None else np.asarray(ground, np.float64).reshape(2),
            visits_required=int(visits_required), cooldown=int(cooldown),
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
    """Bir Snapshot icin gozlem, kumeler ve adaylar. Ortak hesaplar bir kez yapilir.

    Ag dugumleri: drone'lar (0..N-1) ve ground varsa N. Baglanti (darbogaz,
    eklem noktalari) bu dugumler uzerinden hesaplanir."""

    def __init__(self, snap: Snapshot, cfg: AgentConfig) -> None:
        self.s = snap
        self.cfg = cfg
        n, m, thr = snap.n, snap.m, max(snap.thr, 1e-6)
        self.thr = thr
        self.has_ground = snap.ground is not None
        self.nodes = np.vstack([snap.pos, snap.ground[None, :]]) if self.has_ground else snap.pos
        self.dist_nn = pairwise_distances(self.nodes)
        self.dist_uu = self.dist_nn[:n, :n]
        b, a, c = bottleneck_edge(self.dist_nn)
        self.ratio = b / thr
        self.bott_nodes = {a, c}
        nn_ = self.nodes.shape[0]
        adj = (self.dist_nn <= thr) & ~np.eye(nn_, dtype=bool)
        connected = self.ratio <= 1.0
        art = articulation_points(adj) if (connected and nn_ > 2) else np.zeros(nn_, bool)
        self.articulation = art[:n]
        self.reach = GROUND_REACH_F * n * thr
        self.d_ground = (np.hypot(*(snap.pos - snap.ground[None, :]).T) if self.has_ground
                         else np.zeros(n))

        gp = snap.goal_pos
        self.K = max(int(snap.visits_required), 1)
        self.C = max(int(snap.cooldown), 1)
        self.need = np.asarray(snap.goal_need, dtype=np.int64)
        self.cool = np.asarray(snap.goal_cool, dtype=np.float64)
        self.pending = self.need > 0                       # hala ziyaret gerektiren
        self.unvisited = self.pending                      # (geri uyum)
        self.free_goal = (snap.goal_state == 0) & self.pending
        dgu = gp[:, None, :] - snap.pos[None, :, :]
        self.dist_gu = np.sqrt((dgu ** 2).sum(-1)) if m else np.zeros((0, n))   # (M,N)
        self.dist_gn = (np.hstack([self.dist_gu, np.hypot(*(gp - snap.ground[None, :]).T)[:, None]])
                        if (self.has_ground and m) else self.dist_gu)          # (M, dugum)
        self.g_ground = self.dist_gn[:, n] if (self.has_ground and m) else np.zeros(m)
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
        # hedef-hedef: en yakin diger bekleyen hedef, yogunluk
        if m:
            dgg = pairwise_distances(gp)
            np.fill_diagonal(dgg, np.inf)
            masked = np.where(self.pending[None, :], dgg, np.inf)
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
        follows = (snap.role == SLAVE) | (snap.role == RELAY)
        self.follower_of = np.where(follows, snap.leader, -1)
        self.followers = np.array([int((self.follower_of == v).sum()) for v in range(n)]) if n else np.zeros(0, int)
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

    def _goal_flags(self, g: np.ndarray) -> np.ndarray:
        """(..., 5): serbest, atanmis, bekliyor (cooldown), kalan ziyaret/K, kalan bekleme/C."""
        st = self.s.goal_state[g]
        return np.stack([
            (st == 0).astype(float), (st == 1).astype(float),
            ((st == 2) & self.pending[g]).astype(float),
            self.need[g] / self.K, np.minimum(self.cool[g] / self.C, 1.0),
        ], axis=-1)

    # ------------------------------------------------------------------ #
    def observations(self, drones: Optional[Sequence[int]] = None) -> np.ndarray:
        s, cfg, thr = self.s, self.cfg, self.thr
        n, m = s.n, s.m
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        k = drones.shape[0]
        remaining = int(self.need.sum())
        needed = self.K * m

        glob = np.array([
            (needed - remaining) / needed if needed else 1.0,
            remaining / MAX_VISITS_NORM,
            math.log1p(remaining) / math.log1p(MAX_VISITS_NORM),
            n / MAX_UAVS_NORM,
            thr / THR_NORM,
            math.log(max(thr, 1.0) / 50.0) / math.log(10.0),
            min(self.ratio, 3.0) / 3.0,
            float(self.ratio > MARGIN_ALARM_RATIO),
            s.step / s.max_steps if s.max_steps else 0.0,
            min(s.speed / thr, 1.0),
            float(s.visits_required > 1),
            s.visits_required / 3.0,
            min(s.cooldown / COOLDOWN_NORM, 1.0),
            float(self.has_ground),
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

        # ground: goreli konum + ulasim sinirina oran
        if self.has_ground:
            gb = _rel_block(me, np.repeat(s.ground[None, :], k, 0), np.ones(k, bool), thr)
            gr = np.minimum(self.d_ground[drones] / max(self.reach, 1e-6), 2.0)[:, None] / 2.0
            out.append(np.hstack([gb, gr]))
        else:
            out.append(np.zeros((k, 5)))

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
                blk[:, 8] = self.follower_of[v] == drones
                blk[:, 9] = self.follower_of[drones] == v
                blk[:, 10:14] = _rel_block(me, self.cur_point[v], self.cur_valid[v], thr)
                ublk[:, col] = blk
        out.append(ublk.reshape(k, -1))

        # en yakin K bekleyen hedef
        KG = cfg.k_goals
        gblk = np.zeros((k, KG, 10))
        n_pend = int(self.pending.sum())
        if m and n_pend:
            dg = self.dist_gu[:, drones].T.copy()           # (k,M)
            dg[:, ~self.pending] = np.inf
            order = np.argsort(dg, axis=1)[:, : min(KG, n_pend)]
            for col in range(order.shape[1]):
                g = order[:, col]
                blk = np.zeros((k, 10))
                blk[:, 0:4] = _rel_block(me, s.goal_pos[g], np.ones(k, bool), thr)
                blk[:, 4] = s.goal_state[g] == 1
                blk[:, 5] = (s.role[drones] == LEADER) & (s.target[drones] == g)
                other = np.where(self.g_near1[g] == drones, self.g_d2[g], self.g_d1[g])
                blk[:, 6] = np.minimum(other / thr, DIST_CLIP) / DIST_CLIP
                blk[:, 7] = self.g_near1[g] == drones
                blk[:, 8] = self.need[g] / self.K
                blk[:, 9] = np.minimum(self.cool[g] / self.C, 1.0)
                gblk[:, col] = blk
        out.append(gblk.reshape(k, -1))

        # kutupsal histogramlar: tum bekleyen hedefler ve tum drone'lar
        ghist = np.zeros((k, SECTORS * 3))
        if m and n_pend:
            gi = np.flatnonzero(self.pending)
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
    def goal_set(self, drones: Optional[Sequence[int]] = None) -> np.ndarray:
        """TUM bekleyen hedefler, her drone'a gore: (k, P, GOAL_SET_DIM). P = 0 olabilir."""
        s, thr = self.s, self.thr
        drones = np.arange(s.n) if drones is None else np.asarray(drones, dtype=int)
        k = drones.shape[0]
        gi = np.flatnonzero(self.pending)
        P = gi.shape[0]
        out = np.zeros((k, P, GOAL_SET_DIM))
        if P == 0:
            return out.astype(np.float32)
        me = s.pos[drones]
        dv = s.goal_pos[gi][None, :, :] - me[:, None, :]            # (k,P,2)
        dist = np.hypot(dv[..., 0], dv[..., 1])
        out[..., 0] = dv[..., 0] / DIAG
        out[..., 1] = dv[..., 1] / DIAG
        out[..., 2] = np.minimum(dist / thr, DIST_CLIP) / DIST_CLIP
        out[..., 3:8] = self._goal_flags(gi)[None, :, :]
        out[..., 8] = ((s.role[drones] == LEADER)[:, None] & (s.target[drones][:, None] == gi[None, :]))
        other = np.where(self.g_near1[gi][None, :] == drones[:, None], self.g_d2[gi][None, :], self.g_d1[gi][None, :])
        out[..., 9] = np.minimum(other / thr, DIST_CLIP) / DIST_CLIP
        out[..., 10] = (np.minimum(self.g_ground[gi] / thr, DIST_CLIP) / DIST_CLIP)[None, :] if self.has_ground else 0.0
        return np.nan_to_num(out).astype(np.float32)

    def uav_set(self, drones: Optional[Sequence[int]] = None) -> np.ndarray:
        """TUM diger drone'lar, her drone'a gore: (k, N-1, UAV_SET_DIM)."""
        s, thr = self.s, self.thr
        n = s.n
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        k = drones.shape[0]
        if n < 2:
            return np.zeros((k, 0, UAV_SET_DIM), np.float32)
        others = np.array([[v for v in range(n) if v != d] for d in drones], dtype=int)   # (k,N-1)
        me = s.pos[drones][:, None, :]
        dv = s.pos[others] - me
        dist = np.hypot(dv[..., 0], dv[..., 1])
        out = np.zeros((k, n - 1, UAV_SET_DIM))
        out[..., 0] = dv[..., 0] / DIAG
        out[..., 1] = dv[..., 1] / DIAG
        out[..., 2] = np.minimum(dist / thr, DIST_CLIP) / DIST_CLIP
        out[..., 3:7] = np.eye(4)[s.role[others]]
        out[..., 7] = self.follower_of[others] == drones[:, None]
        out[..., 8] = self.follower_of[drones][:, None] == others
        cp = self.cur_point[others] - me
        cd = np.hypot(cp[..., 0], cp[..., 1])
        valid = self.cur_valid[others]
        out[..., 9] = valid
        out[..., 10] = np.where(valid, cp[..., 0] / DIAG, 0.0)
        out[..., 11] = np.where(valid, cp[..., 1] / DIAG, 0.0)
        out[..., 12] = np.where(valid, np.minimum(cd / thr, DIST_CLIP) / DIST_CLIP, 0.0)
        out[..., 13] = self.articulation[others]
        out[..., 14] = np.isin(others, list(self.bott_nodes))
        return np.nan_to_num(out).astype(np.float32)

    # ------------------------------------------------------------------ #
    def candidates(self, drones: Optional[Sequence[int]] = None):
        """Adaylar. Doner: owner (R,), kind (R,), ref (R,), feats (R, cand_dim).
        Her drone'un ilk adayi daima keep'tir. Lider adaylari: TUM serbest hedefler
        (max_goal_candidates > 0 ise en yakin o kadari)."""
        s, cfg = self.s, self.cfg
        n, m = s.n, s.m
        drones = np.arange(n) if drones is None else np.asarray(drones, dtype=int)
        owner: List[int] = []
        kind: List[int] = []
        ref: List[int] = []
        L = cfg.max_goal_candidates
        free_idx = np.flatnonzero(self.free_goal)
        for d in drones:
            d = int(d)
            owner.append(d); kind.append(KEEP); ref.append(-1)
            if s.role[d] != FREE:
                owner.append(d); kind.append(KFREE); ref.append(-1)
            if m and free_idx.size:
                gs = free_idx
                if s.role[d] == LEADER and 0 <= s.target[d] < m:
                    gs = gs[gs != s.target[d]]
                if L > 0 and gs.size > L:
                    gs = gs[np.argsort(self.dist_gu[gs, d], kind="stable")[:L]]
                if gs.size:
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
        n = s.n
        R = owner.shape[0]
        f = np.zeros((R, 32))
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
            f[k_lead, 24] = self.need[g] / self.K
            if self.has_ground:
                f[k_lead, 25] = np.minimum(self.g_ground[g] / thr, DIST_CLIP) / DIST_CLIP
                f[k_lead, 26] = np.minimum(self.g_ground[g] / max(self.reach, 1e-6), 2.0) / 2.0
            # hedefte iken ekibim (ben + takipcilerim) disindaki en yakin ag dugumu:
            # bu mesafe esigi asarsa oraya gitmek agi koparir.
            nn_ = self.nodes.shape[0]
            team = np.zeros((o.shape[0], nn_), dtype=bool)
            team[np.arange(o.shape[0]), o] = True
            team[:, :n] |= self.follower_of[None, :] == o[:, None]
            dg = np.where(team, np.inf, self.dist_gn[g])
            f[k_lead, 27] = np.minimum(dg.min(axis=1) / thr, DIST_CLIP) / DIST_CLIP
        if k_ur.any():
            v = ref[k_ur]
            o = owner[k_ur]
            f[k_ur, 13:17] = np.eye(4)[s.role[v]]
            f[k_ur, 17] = self.follower_of[v] == o
            f[k_ur, 18] = np.minimum(self.followers[v], 4) / 4.0
            f[k_ur, 19:23] = _rel_block(me[k_ur], self.cur_point[v], self.cur_valid[v], thr)
        f[k_keep, 23] = np.minimum(s.t_role[owner[k_keep]], TIME_CAP) / TIME_CAP
        f[:, 28] = np.minimum(self.followers[owner], 4) / 4.0
        f[:, 29] = self.articulation[owner]
        f[:, 30] = float(self.has_ground)
        f[:, 31] = float(s.visits_required > 1)
        return np.nan_to_num(f).astype(np.float32)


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


class SetEncoder(nn.Module):
    """Deep Sets: her eleman ayni MLP'den (phi) gecer; maskeli ortalama ve
    maksimum birlestirilir. Sira ve eleman sayisindan bagimsizdir (D20)."""

    def __init__(self, inp: int, hidden: int, layers: int) -> None:
        super().__init__()
        self.phi = _mlp(inp, hidden, layers)
        self.out_dim = 2 * hidden

    def forward(self, x: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        """x (B,S,F), mask (B,S) bool -> (B, 2H). Bos kume -> sifir."""
        if x.shape[1] == 0:
            return x.new_zeros((x.shape[0], self.out_dim))
        h = self.phi(x)
        m = mask.unsqueeze(-1)
        cnt = m.sum(1).clamp(min=1).to(h.dtype)
        mean = (h * m).sum(1) / cnt
        mx = h.masked_fill(~m, float("-inf")).max(1).values
        mx = torch.where(torch.isfinite(mx), mx, torch.zeros_like(mx))
        return torch.cat([mean, mx], dim=-1)


class DecomposedQNet(nn.Module):
    """Q_c(gozlem, hedef kumesi, drone kumesi, aday), c = odul bileseni.
    Toplam Q = sum_c Q_c.

    Puanlama basinin ilk katmani ayristirilmistir: W[o; c] = W_o o + W_c c.
    Matematiksel olarak birlestirme (concat) ile aynidir; ama W_o o drone
    basina BIR KEZ hesaplanir, aday basina yalnizca W_c c eklenir (tum hedefler
    aday oldugunda maliyet aday sayisiyla dogrusal ve kucuk kalir)."""

    def __init__(self, cfg: AgentConfig) -> None:
        super().__init__()
        H, HH = cfg.hidden, cfg.head_hidden
        self.goal_enc = SetEncoder(GOAL_SET_DIM, cfg.set_hidden, cfg.set_layers)
        self.uav_enc = SetEncoder(UAV_SET_DIM, cfg.set_hidden, cfg.set_layers)
        self.obs_enc = _mlp(cfg.obs_dim + self.goal_enc.out_dim + self.uav_enc.out_dim, H, cfg.enc_layers)
        self.cand_enc = _mlp(cfg.cand_dim, HH, cfg.enc_layers)
        self.obs_proj = nn.Linear(H, HH)
        self.cand_proj = nn.Linear(HH, HH, bias=False)
        self.head_norm = nn.LayerNorm(HH)
        rest: List[nn.Module] = []
        for _ in range(max(0, cfg.head_layers - 1)):
            rest += [nn.Linear(HH, HH), nn.LayerNorm(HH), nn.ReLU()]
        self.head = nn.Sequential(*rest, nn.Linear(HH, N_COMP))

    def encode(self, obs, gset, gmask, uset, umask) -> torch.Tensor:
        """Drone basina baglam -> puanlama uzayina izdusum (B, HH)."""
        h = self.obs_enc(torch.cat([obs, self.goal_enc(gset, gmask), self.uav_enc(uset, umask)], dim=-1))
        return self.obs_proj(h)

    def _score(self, o: torch.Tensor, cands: torch.Tensor) -> torch.Tensor:
        return self.head(F.relu(self.head_norm(o + self.cand_proj(self.cand_enc(cands)))))

    def forward(self, obs, gset, gmask, uset, umask, cands) -> torch.Tensor:
        """obs (B,O), gset (B,P,Fg), uset (B,U,Fu), cands (B,C,F) -> (B,C,N_COMP)."""
        return self._score(self.encode(obs, gset, gmask, uset, umask).unsqueeze(1), cands)

    def forward_flat(self, obs, gset, gmask, uset, umask, cands, owner) -> torch.Tensor:
        """obs (K,O) ..., cands (R,F), owner (R,) satir indeksi -> (R,N_COMP)."""
        return self._score(self.encode(obs, gset, gmask, uset, umask)[owner], cands)


# ====================================================================== #
# Gecis ve replay                                                        #
# ====================================================================== #

@dataclass
class Transition:
    obs: np.ndarray            # (O,) float16
    gset: np.ndarray           # (P,Fg) float16
    uset: np.ndarray           # (U,Fu) float16
    cands: np.ndarray          # (C,F) float16
    action: int
    reward: np.ndarray         # (N_COMP,) gamma^i ile indirimli toplam
    discount: float            # gamma^k
    done: bool                 # yalnizca gercek terminal (kopma/basari)
    next_obs: Optional[np.ndarray]
    next_gset: Optional[np.ndarray]
    next_uset: Optional[np.ndarray]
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


def _pad(arrs: Sequence[Optional[np.ndarray]], dim: int) -> Tuple[np.ndarray, np.ndarray]:
    """Degisken uzunluklu (S_i, dim) dizileri -> (B, Smax, dim) ve maske (B, Smax)."""
    b = len(arrs)
    smax = max([a.shape[0] for a in arrs if a is not None] + [1])
    x = np.zeros((b, smax, dim), np.float32)
    m = np.zeros((b, smax), bool)
    for i, a in enumerate(arrs):
        if a is None or a.shape[0] == 0:
            continue
        x[i, : a.shape[0]] = a
        m[i, : a.shape[0]] = True
    return x, m


def collate(batch: Sequence[Transition], cfg: AgentConfig):
    b = len(batch)
    obs = np.stack([t.obs for t in batch]).astype(np.float32)
    gset, gmask = _pad([t.gset for t in batch], GOAL_SET_DIM)
    uset, umask = _pad([t.uset for t in batch], UAV_SET_DIM)
    cands, cmask = _pad([t.cands for t in batch], cfg.cand_dim)
    actions = np.array([t.action for t in batch], np.int64)
    rewards = np.stack([t.reward for t in batch]).astype(np.float32)
    disc = np.array([t.discount for t in batch], np.float32)
    live = [not (t.done or t.next_obs is None or t.next_cands is None) for t in batch]
    dones = np.array([0.0 if l else 1.0 for l in live], np.float32)
    nobs = np.zeros((b, cfg.obs_dim), np.float32)
    for i, t in enumerate(batch):
        if live[i]:
            nobs[i] = t.next_obs
    ngset, ngmask = _pad([t.next_gset if l else None for t, l in zip(batch, live)], GOAL_SET_DIM)
    nuset, numask = _pad([t.next_uset if l else None for t, l in zip(batch, live)], UAV_SET_DIM)
    ncands, nmask = _pad([t.next_cands if l else None for t, l in zip(batch, live)], cfg.cand_dim)
    nmask[~np.array(live), 0] = True     # kukla aday; (1 - done) ile sifirlanir
    return tuple(torch.as_tensor(x) for x in (
        obs, gset, gmask, uset, umask, cands, actions, rewards, disc, dones,
        nobs, ngset, ngmask, nuset, numask, ncands, nmask))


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
    def q_flat(self, obs: np.ndarray, gset: np.ndarray, uset: np.ndarray, cands: np.ndarray,
               owner_row: np.ndarray) -> np.ndarray:
        """Bir adimdaki tum drone'lar: obs (K,O), gset (K,P,Fg), uset (K,U,Fu) esit boyutlu."""
        k = obs.shape[0]
        gmask = np.ones((k, gset.shape[1]), bool)
        umask = np.ones((k, uset.shape[1]), bool)
        q = self.online.forward_flat(torch.as_tensor(obs), torch.as_tensor(gset), torch.as_tensor(gmask),
                                     torch.as_tensor(uset), torch.as_tensor(umask),
                                     torch.as_tensor(cands), torch.as_tensor(owner_row))
        return q.numpy().astype(np.float64)

    def train_batch(self, batch: Sequence[Transition]) -> float:
        cfg = self.cfg
        (obs, gset, gmask, uset, umask, cands, actions, rewards, disc, dones,
         nobs, ngset, ngmask, nuset, numask, ncands, nmask) = collate(batch, cfg)
        q = self.online(obs, gset, gmask, uset, umask, cands)              # (B,C,K)
        idx = actions.view(-1, 1, 1).expand(-1, 1, N_COMP)
        q_a = q.gather(1, idx).squeeze(1)                                  # (B,K)
        with torch.no_grad():
            nq_online = self.online(nobs, ngset, ngmask, nuset, numask, ncands).sum(-1)
            nq_online = nq_online.masked_fill(~nmask, float("-inf"))
            a_star = nq_online.argmax(dim=1)                               # toplam Q'ya gore (D8)
            nq_t = self.target(nobs, ngset, ngmask, nuset, numask, ncands)
            nq = nq_t.gather(1, a_star.view(-1, 1, 1).expand(-1, 1, N_COMP)).squeeze(1)
            y = rewards + (disc * (1.0 - dones)).unsqueeze(1) * nq
        per = F.smooth_l1_loss(q_a, y, reduction="none").mean(0)            # bilesen basina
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
