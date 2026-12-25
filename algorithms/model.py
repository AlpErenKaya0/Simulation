"""
DroneDQNAlgorithm: motor ile paylasilan ajan arasindaki kopru (mimari v2).

Her adim (D6):
  1. Motorun baglamindan ham durum (Snapshot) kurulur.
  2. Tum drone'larin gozlemi ve adaylari tek seferde cikarilir; ag tum adaylari
     tek toplu ileri gecisle puanlar (5 bilesenli Q, D8).
  3. Drone'lar en yuksek toplam Q'ya gore sirayla atanir; her drone, onceki
     drone'larin bu adimdaki secimlerinden sonra hala GECERLI olan en iyi
     adayini alir (VirtualRoles: motorun uygulama sirasini taklit eder).
  4. Yalnizca degisen drone'lar plana yazilir. Kurallar (relay orta noktasi,
     Slave'in 0.8 x esikte takibi, dinamik relay guncellemesi) aynen kalir (D10).

Ogrenme gecisleri (SMDP parcalari): bir drone'un gecisi, drone yeni bir karar
(keep disi) verdiginde ya da keep_chunk'in katlari olan adimlarda kapanir. Odul
bilesenleri gecis boyunca gamma^i ile birikir; hedefte gamma^k kullanilir.
Takim bilesenleri herkese, degisim maliyeti yalnizca degistiren drone'a yazilir.

Bitisler: kopma, basari ve bolumun zaman siniri (max_episode_steps; ajan kalan
sureyi gozleminde gorur, bu yuzden gorevin gercek sonudur) TERMINALDIR. Egitim
butcesi kesmesi (cut_steps; gorevin degil egitimin yapay siniri) terminal
degildir: sonraki durumdan bootstrap yapilir (D23).
"""

from __future__ import annotations

import random
from typing import Dict, List, Optional

import numpy as np

from algorithms.reinforcementagent import (
    C_DISCONNECT, C_STEP, C_SUCCESS, C_SWITCH, C_VISIT, DIAG, FREE, KEEP, KFREE, KHOME, KINDS, KLEADER, KRELAY, KRELAYT, KSLAVE, LEADER,
    MAX_EPISODE_STEPS, N_COMP, RELAY, ROLE_INDEX, SLAVE, AgentConfig, Features,
    Learner, ReplayBuffer, Snapshot, Transition, VirtualRoles, bottleneck_edge,
    compute_relay_point, mst_edges, pairwise_distances, switch_penalty, team_reward,
)
from simulation_core.algorithm_api import (
    AlgorithmPlan, GoalAssignment, Position, RelayAssignment, SimulationAlgorithm,
    SimulationContext, SlaveAssignment,
)

DYNAMIC_RELAY = True
RELAY_UPDATE_MIN_SHIFT = 10.0
GOAL_STATE = {"Free": 0, "Assigned": 1, "Visited": 2}


def _role_of(state: str) -> int:
    if state in ("Leader", "Ground_Leader"):
        return LEADER
    return ROLE_INDEX.get(state, FREE)


class DroneDQNAlgorithm(SimulationAlgorithm):
    name = "drone_dqn"
    display_name = "Drone DQN"
    description = "Global paylasilan ag, her adimda karar, odul ayristirmali Q."

    def __init__(
        self,
        learner: Optional[Learner] = None,
        cfg: Optional[AgentConfig] = None,
        *,
        training: bool = False,
        epsilon: float = 0.0,
        seed: Optional[int] = None,
        max_episode_steps: int = MAX_EPISODE_STEPS,
        replay_capacity: int = 30_000,
        warmup: int = 500,
        train_every: int = 32,
    ) -> None:
        self.learner = learner or Learner(cfg or AgentConfig(), seed=seed)
        self.cfg = self.learner.cfg
        self.training = training
        self.epsilon = float(epsilon)
        self.rng = random.Random(seed)
        self.max_episode_steps = max_episode_steps
        self.cut_steps: Optional[int] = None      # egitim butcesi kesmesi (run_episode ayarlar)
        self.replay = ReplayBuffer(replay_capacity) if training else None
        self.warmup = warmup
        self.train_every = train_every
        self.transitions_pushed = 0
        self._nq: Dict[int, List[Transition]] = {}     # D34 n-step kuyruklari (drone basina)
        # Dis baglantilar (kayit, yeniden oynatma)
        self.recorder = None                      # .decision(dict) / .transition(dict)
        self.forced: Optional[Dict[int, List[dict]]] = None   # adim -> kayitli kararlar
        self.reset()

    # ------------------------------------------------------------------ #
    def enable_training(self, enabled: bool) -> None:
        self.training = bool(enabled)
        if self.training and self.replay is None:
            self.replay = ReplayBuffer(30_000)

    def reset(self) -> None:
        self.step = 0
        self._nq = {}
        self.goal_pos: Optional[np.ndarray] = None
        self._ids: List[int] = []
        self._gids: List[int] = []
        self.motion: Optional[np.ndarray] = None
        self.role_since: Optional[np.ndarray] = None
        self.last_switch: Optional[np.ndarray] = None
        self.relay_pts: Dict[int, np.ndarray] = {}
        self.open: Dict[int, dict] = {}
        self.expected: Dict[int, tuple] = {}
        self.changed_now: set = set()
        # D36 olay bazli karar durumu
        self.last_decision: Optional[np.ndarray] = None
        self.engine_changed: set = set()
        self.peer_changed: set = set()
        self.prev_goal_sig: Optional[bytes] = None
        self.risk_prev: set = set()
        self.risk_last: Dict[int, int] = {}
        self.pending: set = set()         # D42: karari sonraki adima ertelenen drone'lar
        self.decision_points = 0          # olcum: kac (drone, adim) karar ani
        self.stall_steps = 0              # olcum: hicbir drone'un hareket etmedigi adim
        self.tight: Optional[np.ndarray] = None   # D54: relay "tam gergin" kipinde mi
        self.extra_pen: Dict[int, float] = {}     # D55/D56: bu adimdaki karara ek ceza (ziyaret odulu birimi)
        self.carry_leaves = 0             # olcum: lider tasirken zinciri birakma sayisi
        self.goal_drops = 0               # olcum: yolun yarisindan fazlasi gidilmis hedefi birakma sayisi
        self.rec_armed = False            # D50: tehlike bolgesine girildi
        self.rec_count = 0
        self.rec_sum = 0.0
        self.ratio_now = 0.0
        self.ratio_prev = 0.0             # D62: onceki adimin gerginligi
        self.prev_visited = 0
        self.episode_reward = np.zeros(N_COMP)
        self.decision_changes = 0
        self.last_episode: Optional[dict] = None

    # ------------------------------------------------------------------ #
    # Ham durum                                                          #
    # ------------------------------------------------------------------ #
    def _init_episode(self, ctx: SimulationContext) -> None:
        self._ids = [u.id for u in ctx.uavs]
        self._gids = [g.id for g in ctx.goals]
        self.goal_pos = np.array([[g.position.x, g.position.y] for g in ctx.goals], float)
        n = len(self._ids)
        self.motion = np.zeros((n, 2))
        self.role_since = np.zeros(n)
        self.tight = np.zeros(n, dtype=bool)
        self.last_switch = np.zeros(n)

    @staticmethod
    def visit_rule(ctx: SimulationContext) -> tuple:
        """(gereken ziyaret K, bekleme C). Tek ziyaret: (1, 0)."""
        cfg = ctx.config
        if cfg.target_eval_mode == "revisit":
            return max(int(cfg.revisit_visits), 1), int(round(cfg.threshold1))
        return 1, 0

    @classmethod
    def goal_need(cls, ctx: SimulationContext) -> np.ndarray:
        K, _ = cls.visit_rule(ctx)
        if K == 1 and ctx.config.target_eval_mode != "revisit":
            return np.array([0 if g.state == "Visited" else 1 for g in ctx.goals], int)
        return np.array([max(0, K - int(g.visit_count)) for g in ctx.goals], int)

    def snapshot(self, ctx: SimulationContext) -> Snapshot:
        uidx = {uid: i for i, uid in enumerate(self._ids)}
        gidx = {gid: j for j, gid in enumerate(self._gids)}
        n = len(self._ids)
        pos = np.zeros((n, 2))
        role = np.zeros(n, int)
        target = np.full(n, -1)
        leader = np.full(n, -1)
        relay = np.full((n, 2), np.nan)
        for u in ctx.uavs:
            i = uidx[u.id]
            pos[i] = (u.position.x, u.position.y)
            r = _role_of(u.state)
            role[i] = r
            if r == LEADER and u.target_goal_id in gidx:
                target[i] = gidx[u.target_goal_id]
            if r in (SLAVE, RELAY) and u.leader_id in uidx:
                leader[i] = uidx[u.leader_id]
            if r == RELAY and u.relay_target is not None:
                relay[i] = (u.relay_target.x, u.relay_target.y)
        gstate = np.array([GOAL_STATE.get(g.state, 0) for g in ctx.goals], int)
        K, C = self.visit_rule(ctx)
        need = self.goal_need(ctx)
        cool = np.zeros(len(ctx.goals))
        if C > 0:
            for j, g in enumerate(ctx.goals):
                if g.state == "Visited" and need[j] > 0 and g.last_visited_time is not None:
                    cool[j] = max(0.0, C - (ctx.current_time - g.last_visited_time))
        speed = float(np.mean([u.speed for u in ctx.uavs])) if ctx.uavs else 1.0
        # Diske float32 yazilan alanlar burada da float32'ye yuvarlanir: ajanin
        # gordugu ile global ogrenicinin yeniden kurdugu ozellikler BIREBIR ayni olur.
        pos = pos.astype(np.float32).astype(np.float64)
        relay = relay.astype(np.float32).astype(np.float64)
        self.tight &= (role == RELAY) & (leader >= 0)      # D54: rol motorca degistiyse kip duser
        ground = (np.array([ctx.ground.position.x, ctx.ground.position.y], float)
                  if ctx.ground is not None else None)
        return Snapshot(
            pos=pos, motion=self.motion.astype(np.float32).astype(np.float64), role=role, target=target, leader=leader,
            relay=relay, t_role=self.step - self.role_since, t_switch=self.step - self.last_switch,
            goal_state=gstate, goal_pos=self.goal_pos, thr=float(ctx.comm_thr), speed=speed,
            step=self.step, max_steps=self.max_episode_steps or MAX_EPISODE_STEPS,
            goal_need=need, goal_cool=cool, ground=ground, visits_required=K, cooldown=C,
            tight=self.tight.copy(),
        )

    @staticmethod
    def _key(snap: Snapshot, i: int) -> tuple:
        return (int(snap.role[i]), int(snap.target[i]), int(snap.leader[i]))

    # ------------------------------------------------------------------ #
    # Plan                                                               #
    # ------------------------------------------------------------------ #
    # D38 / D39: motorun bu algoritma icin actigi davranislar (engine getattr ile okur)
    @property
    def relay_in_place(self) -> bool:
        return bool(getattr(self.cfg, "relay_anchor", False))

    @property
    def home_action(self) -> bool:
        return bool(getattr(self.cfg, "home_action", False))

    @property
    def keep_team(self) -> bool:
        return bool(getattr(self.cfg, "keep_team", False))

    @property
    def shared_goals(self) -> bool:
        return bool(getattr(self.cfg, "shared_goals", False))

    def _events(self, snap: Snapshot) -> np.ndarray:
        """D36: bu adimda hangi drone'lar karar verir."""
        cfg, n = self.cfg, snap.n
        if self.last_decision is None or len(self.last_decision) != n:
            self.last_decision = np.full(n, -1, dtype=np.int64)
        ev = self.last_decision < 0                                   # ilk adim
        for d in self.pending:                                        # D42: ertelenen kararlar
            if d < n:
                ev[d] = True
        self.pending = set()
        for d in self.engine_changed:                                 # gorevi motor bitirdi/degistirdi
            if d < n:
                ev[d] = True
        self.engine_changed = set()
        need = snap.goal_need if snap.goal_need is not None else np.zeros(snap.m)
        sig = (snap.goal_state == 2).tobytes() + np.asarray(need).tobytes()
        if self.prev_goal_sig is not None and sig != self.prev_goal_sig:
            ev[:] = True                                              # ziyaret / yeniden serbest
        self.prev_goal_sig = sig
        nodes = snap.pos if snap.ground is None else np.vstack([snap.pos, snap.ground[None, :]])
        thr = snap.thr if snap.thr > 0 else 1.0
        risky = set()
        k_steps = float(getattr(cfg, "event_risk_steps", 0.0))
        edges = mst_edges(pairwise_distances(nodes))
        for i, j, length in edges:
            if (length / thr > cfg.event_risk_ratio
                    or (k_steps > 0 and (thr - length) / max(snap.speed, 1e-6) <= k_steps)):   # D59
                risky |= {x for x in (i, j) if x < n}
        if getattr(cfg, "stretch_event", False) and edges and self.motion is not None and len(self.motion) == n:
            bi, bj, bl = max(edges, key=lambda e: e[2])            # D62: en gergin bagi geren drone tekrar sorulur
            if bl / thr > float(getattr(cfg, "v3_tension_from", 0.9)):
                for a, b in ((bi, bj), (bj, bi)):
                    if a < n and float(self.motion[a] @ (nodes[a] - nodes[b])) > 1e-9:
                        ev[a] = True
        for d in risky:                                               # bag risk esigini gecti
            if d not in self.risk_prev or self.step - self.risk_last.get(d, -10**9) >= cfg.event_risk_repeat:
                ev[d] = True
                self.risk_last[d] = self.step
        self.risk_prev = risky
        if self.peer_changed:                                         # baska drone karar degistirdi
            for d in range(n):
                if d not in self.peer_changed and self.step - self.last_switch[d] >= cfg.event_min_hold:
                    ev[d] = True
        self.peer_changed = set()
        ev |= (self.step - self.last_decision) >= cfg.event_max_wait  # emniyet zamanlayicisi
        return ev

    def build_plan(self, context: SimulationContext) -> AlgorithmPlan:
        if not context.uavs or not context.goals:
            return AlgorithmPlan.empty()
        if self.goal_pos is None or len(self._ids) != len(context.uavs):
            self._init_episode(context)
        if int(self.goal_need(context).sum()) == 0:
            return AlgorithmPlan.empty()

        snap = self.snapshot(context)
        ev = None
        if getattr(self.cfg, "event_decisions", False) and self.forced is None:
            ev = self._events(snap)
            if not ev.any():                       # olay yok: ag calismaz, herkes gorevini surdurur
                self.changed_now = set()
                upd = self._dynamic_relay_updates(context) if DYNAMIC_RELAY else []
                return AlgorithmPlan(relay_assignments=tuple(upd)) if upd else AlgorithmPlan.empty()
        feats = Features(snap, self.cfg)
        n = snap.n
        obs = feats.observations()
        gset = feats.goal_set()
        uset = feats.uav_set()
        owner, kind, ref, cf = feats.candidates()
        rows_of = [np.flatnonzero(owner == d) for d in range(n)]

        forced = self.forced.get(self.step, []) if self.forced is not None else None
        if forced is None:
            q = self.learner.q_flat(obs, gset, uset, cf, owner)      # (R, 5)
            qt = q.sum(1)
        else:
            q = np.zeros((owner.shape[0], N_COMP))
            qt = np.zeros(owner.shape[0])

        # --- secim (ayni adimdaki kararlar sirayla, gecerlilik denetimiyle) --- #
        virt = VirtualRoles(snap, feats.nodes, relay_anchor=self.relay_in_place,
                            shared_goals=self.shared_goals, keep_team=self.keep_team,
                            relay_spread=bool(getattr(self.cfg, "relay_spread", False)),
                            relay_hold=float(getattr(self.cfg, "relay_hold", 0.0)),
                            relay_tight=float(getattr(self.cfg, "relay_tight", 0.0)))
        chosen = np.zeros(n, dtype=int)            # satir indeksi
        explored = np.zeros(n, dtype=bool)
        relay_point: Dict[int, np.ndarray] = {}
        order_pos: Dict[int, int] = {}
        if forced is not None:
            plan_list = sorted(forced, key=lambda r: r["order"])
            forced_by = {r["drone"]: r for r in plan_list}
            sequence = [r["drone"] for r in plan_list] + [d for d in range(n) if d not in forced_by]
        else:
            best = np.array([qt[r].max() for r in rows_of])
            sequence = sorted(range(n), key=lambda d: (-best[d], d))
        if ev is not None:
            if getattr(self.cfg, "event_stagger", False) and int(ev.sum()) > 1:
                top = next(d for d in sequence if ev[d])              # D42: bu adimda yalnizca o
                self.pending = {d for d in range(n) if ev[d] and d != top}
                ev = np.zeros(n, dtype=bool)
                ev[top] = True
            self.last_decision[ev] = self.step
            self.decision_points += int(ev.sum())
        for pos_i, d in enumerate(sequence):
            rows = rows_of[d]
            pick = rows[0]                                       # keep
            if ev is not None and not ev[d]:
                chosen[d] = pick                                 # D36: olayi yok, gorevini surdurur
                continue
            if forced is not None:
                rec = forced_by.get(d)
                if rec is not None:
                    hit = rows[(kind[rows] == rec["kind"]) & (ref[rows] == rec["ref"])]
                    if hit.size == 0 or not virt.valid(d, rec["kind"], rec["ref"]):
                        raise RuntimeError(f"Yeniden oynatma uyusmadi: adim {self.step}, drone {d}")
                    pick = hit[0]
            elif self.epsilon > 0 and self.rng.random() < self.epsilon:
                explored[d] = True
                if ev is not None or self.rng.random() >= self.cfg.explore_keep_prob:
                    valid = [r for r in rows if virt.valid(d, kind[r], ref[r])]
                    pick = self.rng.choice(valid)
            else:
                for r in rows[np.argsort(-qt[rows], kind="stable")]:
                    if virt.valid(d, kind[r], ref[r]):
                        pick = r
                        break
            chosen[d] = pick
            if kind[pick] != KEEP:
                pt = virt.apply(d, int(kind[pick]), int(ref[pick]))
                if pt is not None:
                    relay_point[d] = pt
                order_pos[d] = pos_i

        # --- ogrenme gecisleri --- #
        if self.training or self.recorder is not None:
            boundary = self.cfg.keep_chunk > 0 and self.step % self.cfg.keep_chunk == 0
            packed = snap.pack()
            for d in range(n):
                if ev is not None and not ev[d]:
                    continue                                     # D36: parca yalnizca olayda kapanir/acilir
                rows = rows_of[d]
                o, c = obs[d].astype(np.float16), cf[rows].astype(np.float16)
                gs, us = gset[d].astype(np.float16), uset[d].astype(np.float16)
                act = int(chosen[d] - rows[0])
                change = kind[chosen[d]] != KEEP
                cur = self.open.get(d)
                if cur is not None and (change or boundary or ev is not None):
                    self._close(d, cur, (o, gs, us, c), packed, done=False)
                    cur = None
                if cur is None:
                    self.open[d] = {
                        "obs": o, "gset": gs, "uset": us, "cands": c, "action": act, "s": packed,
                        "kind": int(kind[chosen[d]]), "ref": int(ref[chosen[d]]),
                        "R": np.zeros(N_COMP), "disc": 1.0, "start": self.step,
                    }

        # --- kayit: karar degisiklikleri --- #
        self.changed_now = {d for d in range(n) if kind[chosen[d]] != KEEP}
        # D54: kip; D55/D56: ek ceza (ozellik sutunlariyla AYNI hesap) ve olcum sayaclari
        self.extra_pen = {}
        if self.changed_now:
            ch = np.array(sorted(self.changed_now), dtype=int)
            rows_c = chosen[ch]
            lv = feats.leave_flags(owner[rows_c], kind[rows_c], ref[rows_c])
            iv = feats.invest_flags(owner[rows_c], kind[rows_c])
            cf_, if_ = float(getattr(self.cfg, "v3_carry_frac", 0.0)), float(getattr(self.cfg, "v3_invest_frac", 0.0))
            for j, d in enumerate(ch):
                d = int(d)
                self.tight[d] = kind[chosen[d]] == KRELAYT
                self.carry_leaves += int(lv[j] > 0)
                self.goal_drops += int(iv[j] >= 0.5)
                pen = (cf_ * lv[j] + if_ * iv[j]) * float(feats.pen_on)
                if pen > 0:
                    self.extra_pen[d] = float(pen)
        if ev is not None:
            self.peer_changed = set(self.changed_now)
        for d in sorted(self.changed_now, key=lambda x: order_pos[x]):
            self.decision_changes += 1
            self.last_switch[d] = self.step
            self.role_since[d] = self.step
            if self.recorder is not None:
                r = chosen[d]
                rows = rows_of[d]
                others = rows[rows != r]
                self.recorder.decision({
                    "step": self.step, "drone": d, "order": order_pos[d],
                    "kind": int(kind[r]), "ref": int(ref[r]),
                    "explored": bool(explored[d]),
                    "q_total": float(qt[r]),
                    "q_best_other": float(qt[others].max()) if others.size else float("nan"),
                    **{f"q_{c}": float(q[r, i]) for i, c in enumerate(
                        ("visit", "success", "disconnect", "step", "switch"))},
                    "x": float(snap.pos[d, 0]), "y": float(snap.pos[d, 1]),
                    "ratio": float(feats.ratio),
                })

        # --- plan --- #
        relay_updates = self._dynamic_relay_updates(context) if DYNAMIC_RELAY else []
        goal_as, slave_as, relay_as, free_ids = [], [], [], []
        # Plan, KARAR SIRASIYLA yazilir: motor ayni turdeki atamalari tuple
        # sirasiyla isler; VirtualRoles da ayni sirayi varsayar.
        for d in sorted(self.changed_now, key=lambda x: order_pos[x]):
            uid = self._ids[d]
            k, rf = int(kind[chosen[d]]), int(ref[chosen[d]])
            if k == KFREE:
                free_ids.append(uid)
            elif k == KLEADER:
                goal_as.append(GoalAssignment(uav_id=uid, goal_id=self._gids[rf], role="Leader"))
            elif k == KSLAVE:
                slave_as.append(SlaveAssignment(uav_id=uid, leader_id=self._ids[rf]))
            elif k in (KRELAY, KRELAYT):
                p = relay_point[d]
                relay_as.append(RelayAssignment(uav_id=uid, leader_id=self._ids[rf],
                                                target_position=Position(float(p[0]), float(p[1]))))
            elif k == KHOME:                       # D53: lidersiz Relay (leader_id = -1)
                p = relay_point[d]
                relay_as.append(RelayAssignment(uav_id=uid, leader_id=-1,
                                                target_position=Position(float(p[0]), float(p[1]))))
        # Dinamik relay guncellemesi de _free_uav cagirir: bu adimda karar veren
        # relay, lideri ya da yeni takipci alan drone guncellenmez.
        changed_ids = {self._ids[d] for d in self.changed_now}
        new_leaders = {self._ids[int(ref[chosen[d]])] for d in self.changed_now
                       if kind[chosen[d]] in (KSLAVE, KRELAY, KRELAYT)}
        for upd in relay_updates:
            if upd.uav_id not in changed_ids and upd.leader_id not in changed_ids and upd.uav_id not in new_leaders:
                relay_as.append(upd)

        self.expected = {d: (int(virt.role[d]), int(virt.target[d]), int(virt.leader[d])) for d in range(n)}
        if not (goal_as or slave_as or relay_as or free_ids):
            return AlgorithmPlan.empty()
        return AlgorithmPlan(goal_assignments=tuple(goal_as), relay_assignments=tuple(relay_as),
                             slave_assignments=tuple(slave_as), free_uav_ids=tuple(free_ids))

    def _dynamic_relay_updates(self, context: SimulationContext) -> List[RelayAssignment]:
        uavs = list(context.uavs)
        index = {u.id: i for i, u in enumerate(uavs)}
        node_pos = np.array([[u.position.x, u.position.y] for u in uavs], float).reshape(-1, 2)
        if context.ground is not None:     # ground da ag dugumu (D19)
            node_pos = np.vstack([node_pos, [[context.ground.position.x, context.ground.position.y]]])
        out: List[RelayAssignment] = []
        for u in uavs:
            if u.state != "Relay" or u.leader_id not in index:
                continue
            fix = self.relay_in_place
            if not fix and any(o.state in ("Slave", "Relay") and o.leader_id == u.id for o in uavs):
                continue
            leader_id = u.leader_id
            exclude = {index[u.id]} | {index[o.id] for o in uavs
                                       if o.state in ("Slave", "Relay") and o.leader_id == leader_id}
            if fix:
                # D38: kendi alt agaci (takipcileri ve onlarin takipcileri) da aday olamaz
                grew = True
                while grew:
                    grew = False
                    for o in uavs:
                        if (o.state in ("Slave", "Relay") and o.leader_id in index
                                and index[o.leader_id] in exclude and o.leader_id != leader_id
                                and index[o.id] not in exclude):
                            exclude.add(index[o.id])
                            grew = True
                anchor = len(uavs) if context.ground is not None else None
                sb = None
                if getattr(self.cfg, "relay_spread", False):     # D47
                    sb = [index[o.id] for o in uavs if o.state == "Relay" and o.leader_id == leader_id]
                ti = self._ids.index(u.id) if u.id in self._ids else -1
                hold = (float(getattr(self.cfg, "relay_tight", 0.0))
                        if (ti >= 0 and self.tight is not None and self.tight[ti])
                        else float(getattr(self.cfg, "relay_hold", 0.0)))
                point = compute_relay_point(node_pos, index[leader_id], exclude, float(context.comm_thr), anchor,
                                            sb, index[u.id], hold * float(context.comm_thr))
            else:
                point = compute_relay_point(node_pos, index[leader_id], exclude)
            if u.relay_target is not None:
                if float(np.hypot(point[0] - u.relay_target.x, point[1] - u.relay_target.y)) < RELAY_UPDATE_MIN_SHIFT:
                    continue
            out.append(RelayAssignment(uav_id=u.id, leader_id=leader_id,
                                       target_position=Position(float(point[0]), float(point[1]))))
        return out

    # ------------------------------------------------------------------ #
    # Gecisler                                                           #
    # ------------------------------------------------------------------ #
    def _close(self, d: int, cur: dict, nxt, next_packed, done: bool) -> None:
        """nxt = (obs, gset, uset, cands) sonraki durumda bu drone icin; done ise None."""
        no, ng, nu, nc = (None, None, None, None) if (done or nxt is None) else nxt
        t = Transition(
            obs=cur["obs"], gset=cur["gset"], uset=cur["uset"], cands=cur["cands"], action=cur["action"],
            reward=cur["R"].astype(np.float32), discount=float(cur["disc"]), done=done,
            next_obs=no, next_gset=ng, next_uset=nu, next_cands=nc,
        )
        self.transitions_pushed += 1
        if self.training and self.replay is not None:
            self._push_nstep(d, t)
        if self.recorder is not None:
            self.recorder.transition({
                "drone": d, "kind": cur["kind"], "ref": cur["ref"], "action": cur["action"],
                "start": cur["start"], "s": cur["s"], "s_next": None if done else next_packed,
                "limit": int(self.max_episode_steps or MAX_EPISODE_STEPS),
                "reward": cur["R"].astype(np.float32), "discount": float(cur["disc"]), "done": done,
            })
        self.open.pop(d, None)

    # ------------------------------------------------------------------ #
    # D34: n-adimli getiri                                               #
    # ------------------------------------------------------------------ #
    @staticmethod
    def combine(seq: List[Transition]) -> Transition:
        """Ayni drone'un ardisik SMDP gecisleri -> tek gecis:
        R = R_1 + g_1 R_2 + g_1 g_2 R_3 + ... ; indirim = g_1 g_2 ... ; sonraki durum = sonuncununki."""
        R = np.zeros(N_COMP)
        disc = 1.0
        for x in seq:
            R += disc * x.reward.astype(np.float64)
            disc *= float(x.discount)
        a, z = seq[0], seq[-1]
        return Transition(obs=a.obs, gset=a.gset, uset=a.uset, cands=a.cands, action=a.action,
                          reward=R.astype(np.float32), discount=disc, done=z.done,
                          next_obs=z.next_obs, next_gset=z.next_gset, next_uset=z.next_uset,
                          next_cands=z.next_cands)

    def _emit(self, t: Transition) -> None:
        self.replay.append(t)
        if (len(self.replay) >= max(self.warmup, self.cfg.batch_size)
                and self.transitions_pushed % self.train_every == 0):
            self.learner.train_batch(self.replay.sample(self.cfg.batch_size, self.rng))

    def _push_nstep(self, d: int, t: Transition) -> None:
        n = max(1, int(getattr(self.cfg, "n_step", 1)))
        if n == 1:
            self._emit(t)
            return
        q = self._nq.setdefault(d, [])
        q.append(t)
        if t.done:                       # terminal: kuyruk sona kadar kisaltilmis getirilerle bosalir
            self._flush_drone(d)
        elif len(q) >= n:
            self._emit(self.combine(q[:n]))
            q.pop(0)

    def _flush_drone(self, d: int) -> None:
        q = self._nq.pop(d, [])
        for i in range(len(q)):
            self._emit(self.combine(q[i:]))

    def _flush_all(self) -> None:
        for d in sorted(self._nq):
            self._flush_drone(d)

    def _close_all(self, next_ctx: Optional[SimulationContext], done: bool) -> None:
        if not self.open:
            return
        if done or next_ctx is None:
            for d, cur in list(self.open.items()):
                self._close(d, cur, None, None, done=True)
            return
        snap = self.snapshot(next_ctx)
        feats = Features(snap, self.cfg)
        obs = feats.observations()
        gset = feats.goal_set()
        uset = feats.uav_set()
        owner, kind, ref, cf = feats.candidates()
        packed = snap.pack()
        for d, cur in list(self.open.items()):
            rows = np.flatnonzero(owner == d)
            self._close(d, cur, (obs[d].astype(np.float16), gset[d].astype(np.float16),
                                 uset[d].astype(np.float16), cf[rows].astype(np.float16)), packed, done=False)

    # ------------------------------------------------------------------ #
    # Adim sonu                                                          #
    # ------------------------------------------------------------------ #
    # ------------------------------------------------------------------ #
    # v3 odul (D31)                                                      #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _visitable(ctx: SimulationContext, need: np.ndarray) -> np.ndarray:
        """Su an ziyaret edilebilir hedefler: ihtiyac var ve beklemede (Visited) degil.
        Hepsi beklemedeyse ihtiyaci olanlar (yaklasma potansiyeli surekli kalsin)."""
        ok = np.array([need[j] > 0 and g.state != "Visited" for j, g in enumerate(ctx.goals)], bool)
        return ok if ok.any() else need > 0

    def _phi(self, ctx: SimulationContext, need: np.ndarray) -> float:
        ok = self._visitable(ctx, need)
        if not ok.any():
            return 0.0
        P = np.array([[u.position.x, u.position.y] for u in ctx.uavs], float)
        G = np.array([[g.position.x, g.position.y] for g in ctx.goals], float)[ok]
        dmin = float(np.min(np.linalg.norm(P[:, None, :] - G[None, :, :], axis=2)))
        phi = -self.cfg.v3_shape * dmin / DIAG
        lam = float(getattr(self.cfg, "v3_tension", 0.0))
        if lam > 0:                     # D34: gerginlik (agin en uzun gerekli halkasi / esik)
            if ctx.ground is not None:
                P = np.vstack([P, [[ctx.ground.position.x, ctx.ground.position.y]]])
            thr = ctx.comm_thr if ctx.comm_thr > 0 else 1.0
            ratio = bottleneck_edge(pairwise_distances(P))[0] / thr
            phi -= lam * max(0.0, ratio - float(getattr(self.cfg, "v3_tension_from", 0.8)))
        return phi

    def _reward_v3(self, context, next_context, K: int, disconnected: bool, success: bool, limit: int):
        cfg = self.cfg
        need0 = self.goal_need(context)
        need1 = self.goal_need(next_context)
        V = max(int(K * len(next_context.goals)), 1)
        pv = cfg.v3_visit_total / V
        timeout = self.step >= limit
        r = np.zeros(N_COMP)
        # ziyaret + en yakin hedef eki (onceki adimin suru merkezine gore)
        hit = np.flatnonzero(need1 < need0)
        if hit.size:
            cen = np.array([[u.position.x, u.position.y] for u in context.uavs], float).mean(0)
            G = np.array([[g.position.x, g.position.y] for g in context.goals], float)
            dist = np.linalg.norm(G - cen, axis=1)
            ok = self._visitable(context, need0)
            dmin = float(dist[ok].min()) if ok.any() else 0.0
            for j in hit:
                n = int(need0[j] - need1[j])
                r[C_VISIT] += n * pv * (1.0 + cfg.v3_near * dmin / max(float(dist[j]), 1e-6))
        # adim + yaklasma (potansiyel temelli: gamma * Phi' - Phi; terminalde Phi' = 0)
        terminal = disconnected or success or timeout
        r[C_STEP] = -cfg.v3_step_total / max(int(limit), 1)
        r[C_STEP] += cfg.gamma * (0.0 if terminal else self._phi(next_context, need1)) - self._phi(context, need0)
        if disconnected:
            r[C_DISCONNECT] = -cfg.v3_disc
            if getattr(cfg, "v3_disc_scaled", False):      # D41
                left = max(0, int(limit) - self.step) / max(int(limit), 1)
                r[C_DISCONNECT] -= ((float(getattr(cfg, "v3_stall_total", 0.0)) + cfg.v3_step_total) * left
                                    + cfg.v3_timeout)
        elif success:
            r[C_SUCCESS] = cfg.v3_success
        elif timeout:
            r[C_STEP] -= cfg.v3_timeout
        sf = float(getattr(cfg, "v3_stretch_frac", 0.0))
        if sf > 0:                                 # D62: tehlike bolgesinde germenin ortak, iadesiz bedeli
            frm = float(getattr(cfg, "v3_tension_from", 0.9))
            lo, hi = max(self.ratio_prev, frm), min(self.ratio_now, 1.0)
            if hi > lo:
                r[C_DISCONNECT] -= sf * pv * (hi - lo) / max(1.0 - frm, 1e-6)
        rec = float(getattr(cfg, "v3_recover_total", 0.0))
        if rec > 0:                                # D50: toparlama odulu (tavanli)
            frm = float(getattr(cfg, "v3_recover_from", 0.9))
            if self.ratio_now > frm:
                self.rec_armed = True
            elif self.rec_armed and self.ratio_now <= frm - 0.05 and not disconnected:
                self.rec_armed = False
                if self.rec_count < 2 * V:
                    self.rec_count += 1
                    pay = rec / (2 * V)
                    self.rec_sum += pay
                    r[C_DISCONNECT] += pay
        stall = float(getattr(cfg, "v3_stall_total", 0.0))
        if stall > 0 and int(need0.sum()) > 0:     # D37: kimse hareket etmediyse durma cezasi
            prev = {u.id: u.position for u in context.uavs}
            moved = any(abs(u.position.x - prev[u.id].x) + abs(u.position.y - prev[u.id].y) > 1e-6
                        for u in next_context.uavs if u.id in prev)
            if not moved:
                r[C_STEP] -= stall / max(int(limit), 1)
        return r, -cfg.v3_switch_frac * pv

    def finish_step(self, context: SimulationContext, next_context: SimulationContext) -> Optional[str]:
        if self.goal_pos is None:
            return None
        cfg = self.cfg
        prev = {u.id: u for u in context.uavs}
        for i, u in enumerate(next_context.uavs):
            p = prev.get(u.id)
            self.motion[i] = (u.position.x - p.position.x, u.position.y - p.position.y) if p else (0.0, 0.0)
        self.step += 1
        if float(np.abs(self.motion).sum()) < 1e-6:
            self.stall_steps += 1

        # ziyaret birimi = gereken ziyaretlerden yapilan (tek modda hedef sayisi)
        K, _ = self.visit_rule(next_context)
        remaining = int(self.goal_need(next_context).sum())
        visited = K * len(next_context.goals) - remaining
        new_visits = max(0, visited - self.prev_visited)
        self.prev_visited = visited
        pts = np.array([[u.position.x, u.position.y] for u in next_context.uavs], float)
        if next_context.ground is not None:
            pts = np.vstack([pts, [[next_context.ground.position.x, next_context.ground.position.y]]])
        thr = next_context.comm_thr if next_context.comm_thr > 0 else 1.0
        ratio = bottleneck_edge(pairwise_distances(pts))[0] / thr
        self.ratio_prev = self.ratio_now
        self.ratio_now = float(ratio)
        disconnected = ratio > 1.0
        success = remaining == 0 and not disconnected

        limit = self.max_episode_steps or MAX_EPISODE_STEPS
        if getattr(cfg, "reward_version", 2) == 3:
            r, sw = self._reward_v3(context, next_context, K, disconnected, success, limit)
        else:
            r = team_reward(cfg, new_visits, remaining, disconnected, success, steps_left=limit - self.step,
                            total_visits=K * len(next_context.goals), limit=limit,
                            timeout=self.step >= limit)
            sw = -switch_penalty(cfg, limit)
        pv_unit = float(getattr(cfg, "v3_visit_total", 0.0)) / max(int(K * len(next_context.goals)), 1)
        self.episode_reward += r
        self.episode_reward[C_SWITCH] += sw * len(self.changed_now) - pv_unit * sum(self.extra_pen.values())
        shared = bool(getattr(cfg, "switch_shared", False))
        for d, cur in self.open.items():
            cur["R"] += cur["disc"] * r
            if shared:                                   # D63: degisim bedeli butun ekibe
                cur["R"][C_SWITCH] += cur["disc"] * sw * len(self.changed_now)
            elif d in self.changed_now:
                cur["R"][C_SWITCH] += cur["disc"] * (sw - pv_unit * self.extra_pen.get(d, 0.0))
            cur["disc"] *= cfg.gamma
        self.changed_now = set()
        self.extra_pen = {}

        # Motorun kendi yaptigi rol degisiklikleri (ziyaret sonrasi Free vb.):
        # rol suresi sifirlanir, degisim maliyeti YAZILMAZ (drone'un karari degil).
        uidx = {uid: i for i, uid in enumerate(self._ids)}
        gidx = {gid: j for j, gid in enumerate(self._gids)}
        for u in next_context.uavs:
            i = uidx[u.id]
            ro = _role_of(u.state)
            key = (ro, gidx.get(u.target_goal_id, -1) if ro == LEADER else -1,
                   uidx.get(u.leader_id, -1) if ro in (SLAVE, RELAY) else -1)
            if self.expected.get(i) is not None and self.expected[i] != key:
                self.role_since[i] = self.step
                self.engine_changed.add(i)        # D36: gorevi motor degistirdi -> karar olayi
            self.expected[i] = key

        stop = None
        if disconnected:
            stop = "network_disconnected"
            self._close_all(None, done=True)
        elif success:
            stop = "all_goals_visited"
            self._close_all(None, done=True)
        elif self.step >= limit:
            stop = "time_elapsed"            # gorevin zaman siniri: terminal
            self._close_all(None, done=True)
        elif self.cut_steps is not None and self.step >= self.cut_steps:
            stop = "budget_cut"              # egitim butcesi: terminal degil, bootstrap
            self._close_all(next_context, done=False)
        if stop is not None:
            if self.training and self.replay is not None:
                self._flush_all()            # D34: bolum sonu (kesme dahil) n-step kuyruklari
            self.last_episode = {
                "end": stop, "steps": self.step, "visited": visited, "goals": len(next_context.goals),
                "reward": self.episode_reward.copy(), "decision_changes": self.decision_changes,
                "decision_points": self.decision_points, "stall_steps": self.stall_steps,
                "recoveries": self.rec_count, "r_recover": self.rec_sum,
                "carry_leaves": self.carry_leaves, "goal_drops": self.goal_drops,
            }
            last = self.last_episode
            self.reset()
            self.last_episode = last
        return stop


ALGORITHMS = [DroneDQNAlgorithm]
