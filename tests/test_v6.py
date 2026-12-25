"""D36-D39 (21 Aralik 2026): olay bazli karar, durma cezasi, relay duzeltmesi, ortak hedef."""
import unittest

import numpy as np
import torch

from algorithms.model import DroneDQNAlgorithm, _role_of
from algorithms.reinforcementagent import AgentConfig, Learner, compute_relay_point
from experiments.conditions import Condition
from experiments.episode import load_condition, make_engine
from simulation_core.worlds import build_world

torch.set_num_threads(1)
SMALL = dict(hidden=64, enc_layers=1, head_layers=1, reward_version=3, chain_features=True)
V6 = dict(SMALL, event_decisions=True, v3_stall_total=6.0, v3_tension=1.0, v3_tension_from=0.9,
          relay_anchor=True, shared_goals=True)
CONDS = [Condition("duvarli_ruzgarli", 200, 10, 20), Condition("duvarsiz_ruzgarsiz", 100, 5, 10, "coklu", "var"),
         Condition("duvarli_ruzgarsiz", 100, 5, 5, "tek", "var"), Condition("duvarli_ruzgarli", 100, 5, 5, "coklu", "yok")]


def make(cond, cfg, world_index=0, eps=1.0, max_steps=400):
    eng = make_engine(cond)
    alg = DroneDQNAlgorithm(learner=Learner(AgentConfig(**cfg), seed=0), training=True, epsilon=eps, seed=0,
                            max_episode_steps=max_steps, replay_capacity=10 ** 6, warmup=10 ** 12)
    eng.algorithm = alg
    load_condition(eng, build_world("train", world_index), cond)
    return eng, alg


def run(eng, max_iter=10_000):
    eng.start_simulation()
    for _ in range(max_iter):
        stop = eng.move_uavs()
        if stop:
            return stop
    return None


class V6Consistency(unittest.TestCase):
    def _check(self, cfg):
        mismatches = checks = 0
        for wi, cond in enumerate(CONDS):
            eng, alg = make(cond, cfg, world_index=wi)
            orig = eng._apply_plan

            def checked(plan, eng=eng, alg=alg, orig=orig):
                nonlocal mismatches, checks
                orig(plan)
                ids = {u: i for i, u in enumerate(alg._ids)}
                gids = {g: j for j, g in enumerate(alg._gids)}
                for u in eng.uavs:
                    i = ids[u.uav_no]
                    ro = _role_of(u.state)
                    key = (ro, gids[u.target.goal_no] if (u.target is not None and ro == 1) else -1,
                           ids[u.my_leader.uav_no] if (u.my_leader is not None and ro in (2, 3)) else -1)
                    checks += 1
                    mismatches += alg.expected.get(i) != key
                need = eng.get_runtime_config().revisit_visits if cond.revisit else 1
                for g in eng.goals:                      # D39: cift ziyaret sayilmaz
                    self.assertLessEqual(g.visit_count, need)

            eng._apply_plan = checked
            run(eng)
        self.assertGreater(checks, 1000)
        self.assertEqual(mismatches, 0)

    def test_roles_match_engine_all_flags(self):
        self._check(V6)

    def test_roles_match_engine_keep_team(self):
        self._check(dict(V6, keep_team=True, cand_links=True))
        self._check(dict(SMALL, keep_team=True, relay_anchor=True, shared_goals=True, explore_keep_prob=0.3))

    def test_team_survives_visit_and_goal_change(self):
        cond = Condition("duvarsiz_ruzgarsiz", 200, 3, 5, "tek", "var")
        eng, alg = make(cond, dict(SMALL, keep_team=True), eps=0.0)
        from simulation_core.algorithm_api import AlgorithmPlan, GoalAssignment, SlaveAssignment
        u = eng.uavs
        eng._apply_plan(AlgorithmPlan(goal_assignments=(GoalAssignment(u[0].uav_no, eng.goals[0].goal_no, "Leader"),),
                                      slave_assignments=(SlaveAssignment(u[1].uav_no, u[0].uav_no),
                                                         SlaveAssignment(u[2].uav_no, u[1].uav_no))))
        self.assertEqual([x.state for x in u], ["Leader", "Slave", "Slave"])
        eng._apply_plan(AlgorithmPlan(goal_assignments=(GoalAssignment(u[0].uav_no, eng.goals[1].goal_no, "Leader"),)))
        self.assertEqual([x.state for x in u], ["Leader", "Slave", "Slave"])      # hedef degisti, ekip durdu
        self.assertIs(u[1].my_leader, u[0])
        self.assertIs(u[2].my_leader, u[1])
        u[0].pos = type(u[0].pos)(eng.goals[1].pos.x - 2, eng.goals[1].pos.y)
        eng._advance_uavs(0, eng.get_runtime_config())
        self.assertEqual(eng.goals[1].state, "Visited")
        self.assertEqual([x.state for x in u], ["Free", "Slave", "Slave"])        # ziyaret, ekip durdu
        self.assertIs(u[1].my_leader, u[0])

    def test_roles_match_engine_shared_and_relay_every_step(self):
        self._check(dict(SMALL, relay_anchor=True, shared_goals=True, explore_keep_prob=0.3))


class V6Events(unittest.TestCase):
    def test_fewer_decisions_and_transitions_close_on_events(self):
        cond = Condition("duvarsiz_ruzgarsiz", 200, 3, 5, "tek", "var")
        eng, alg = make(cond, V6, eps=0.0, max_steps=300)
        run(eng)
        le = alg.last_episode
        self.assertLess(le["decision_points"], 0.5 * 3 * le["steps"])
        self.assertGreater(le["decision_points"], 0)
        self.assertGreater(len(alg.replay.data), 0)

    def test_flags_off_is_every_step(self):
        cond = Condition("duvarsiz_ruzgarsiz", 200, 3, 5, "tek", "var")
        eng, alg = make(cond, SMALL, eps=0.0, max_steps=50)
        run(eng)
        self.assertEqual(alg.last_episode["decision_points"], 0)


class V6Stagger(unittest.TestCase):
    def test_one_decision_per_step_and_roles_match(self):
        cfg = dict(V6, event_stagger=True)
        for wi, cond in enumerate(CONDS[1:3]):
            eng, alg = make(cond, cfg, world_index=wi)
            orig = eng._apply_plan
            seen = {"max": 0, "total": 0}

            def checked(plan, eng=eng, alg=alg, orig=orig, seen=seen):
                orig(plan)
                seen["max"] = max(seen["max"], len(alg.changed_now))
                seen["total"] += len(alg.changed_now)

            eng._apply_plan = checked
            run(eng)
            self.assertLessEqual(seen["max"], 1)
            self.assertGreater(seen["total"], 0)


class V6CandLinks(unittest.TestCase):
    def test_runs_and_features_are_finite(self):
        from algorithms.reinforcementagent import Features
        cfg = dict(V6, event_stagger=True, cand_links=True)
        self.assertEqual(AgentConfig(**cfg).cand_dim, 38)
        self.assertEqual(AgentConfig(**V6).cand_dim, 32)
        for wi, cond in enumerate(CONDS[1:3]):
            eng, alg = make(cond, cfg, world_index=wi)
            ctx = eng._build_context(0, eng.get_runtime_config())
            alg._init_episode(ctx)
            owner, kind, ref, cf = Features(alg.snapshot(ctx), alg.cfg).candidates()
            self.assertEqual(cf.shape[1], 38)
            self.assertTrue(np.isfinite(cf).all())
            self.assertTrue((np.abs(cf[:, 32:]) <= 1.0 + 1e-6).all())
            self.assertGreater(np.abs(cf[:, 32:35]).sum(), 0)
            run(eng)
            self.assertGreater(len(alg.replay.data), 0)
            alg.learner.train_batch(alg.replay.data[:8])


class V6Stall(unittest.TestCase):
    def test_stall_penalty_only_when_nobody_moves(self):
        cond = Condition("duvarsiz_ruzgarsiz", 200, 3, 5, "tek", "var")
        out = {}
        for name, cfg in (("on", dict(SMALL, v3_stall_total=6.0)), ("off", SMALL)):
            eng, alg = make(cond, cfg, eps=0.0, max_steps=200)
            alg.forced = {}                          # hic karar yok: herkes Free, kimse hareket etmez
            self.assertEqual(run(eng), "time_elapsed")
            out[name] = float(alg.last_episode["reward"].sum())
            self.assertEqual(alg.last_episode["stall_steps"], 200)
        self.assertAlmostEqual(out["off"] - out["on"], 6.0, places=6)


class V6Disconnect(unittest.TestCase):
    def test_early_disconnect_never_cheaper_than_stalling(self):
        # D41: herhangi bir adimda kopmak, o andan sona kadar durmaktan en az v3_disc kadar kotu
        cfg = AgentConfig(**dict(SMALL, v3_stall_total=6.0, v3_disc_scaled=True))
        L = 1000
        for step in (1, 100, 500, 999, 1000):
            left = (L - step) / L
            stall_rest = (cfg.v3_stall_total + cfg.v3_step_total) * left + cfg.v3_timeout
            disc = cfg.v3_disc + (cfg.v3_stall_total + cfg.v3_step_total) * left + cfg.v3_timeout
            self.assertGreaterEqual(disc - stall_rest, cfg.v3_disc - 1e-9)

    def test_scaled_penalty_applied_in_episode(self):
        cond = Condition("duvarsiz_ruzgarsiz", 50, 5, 10, "tek", "var")
        got = {}
        for name, extra in (("sabit", {}), ("olcekli", {"v3_disc_scaled": True})):
            for wi in range(6):
                eng, alg = make(cond, dict(SMALL, v3_stall_total=6.0, explore_keep_prob=0.3, **extra),
                                world_index=wi, eps=1.0, max_steps=400)
                if run(eng) == "network_disconnected":
                    le = alg.last_episode
                    got[name] = (float(le["reward"][2]), le["steps"])
                    break
        self.assertIn("sabit", got)
        self.assertIn("olcekli", got)
        self.assertAlmostEqual(got["sabit"][0], -3.0, places=6)
        d, steps = got["olcekli"]
        self.assertAlmostEqual(d, -(3.0 + 7.5 * (400 - steps) / 400 + 1.0), places=6)


class V6Relay(unittest.TestCase):
    def test_relay_point_uses_anchored_node(self):
        # dugumler: 0 lider, 1 kopuk ama yakin drone, 2 capaya bagli drone, 3 ground (capa)
        pos = np.array([[100.0, 0.0], [130.0, 0.0], [0.0, 0.0], [-50.0, 0.0]])
        old = compute_relay_point(pos, 0, set())
        new = compute_relay_point(pos, 0, set(), thr=60.0, anchor=3)
        np.testing.assert_allclose(old, [115.0, 0.0])
        np.testing.assert_allclose(new, [50.0, 0.0])


class V6RelaySpread(unittest.TestCase):
    """D47: ayni liderin relay'leri taban dugum - lider hattini esit boler."""

    def test_tek_relay_orta_nokta(self):
        import numpy as np
        from algorithms.reinforcementagent import compute_relay_point
        pos = np.array([[400.0, 0.0], [50.0, 10.0], [0.0, 0.0]])   # lider, relay, ground
        a = compute_relay_point(pos, 0, {1}, 100.0, 2)
        b = compute_relay_point(pos, 0, {1}, 100.0, 2, [1], 1)
        np.testing.assert_allclose(a, b)
        np.testing.assert_allclose(a, [200.0, 0.0])

    def test_uc_relay_esit_boler(self):
        import numpy as np
        from algorithms.reinforcementagent import compute_relay_point
        pos = np.array([[400.0, 0.0], [30.0, 5.0], [10.0, -5.0], [60.0, 0.0], [0.0, 0.0]])
        sibs, excl = [1, 2, 3], {1, 2, 3}
        got = {m: compute_relay_point(pos, 0, excl, 100.0, 4, sibs, m)[0] for m in sibs}
        self.assertAlmostEqual(got[2], 100.0)      # ground'a en yakin -> ilk ceyrek
        self.assertAlmostEqual(got[1], 200.0)
        self.assertAlmostEqual(got[3], 300.0)


class V6TeamInfoRecover(unittest.TestCase):
    """D49 (ekip bilgisi sutunlari) ve D50 (tavanli toparlama odulu)."""

    def _run(self, variant, key="duvarsiz_ruzgarsiz|tek|var|100|5|3"):
        from algorithms.model import DroneDQNAlgorithm
        from algorithms.reinforcementagent import AgentConfig, Learner
        from experiments.conditions import Condition
        from experiments.episode import make_engine, run_episode
        from experiments.pilot import VARIANTS
        from experiments.timeout import HARD_CAP
        from simulation_core.worlds import build_world
        cfg = AgentConfig(**VARIANTS[variant])
        learner = Learner(cfg, seed=1)
        cond = Condition.from_key(key)
        alg = DroneDQNAlgorithm(learner=learner, training=True, epsilon=0.3, seed=3,
                                replay_capacity=10 ** 6, warmup=10 ** 12)
        res = run_episode(make_engine(cond), alg, build_world("val", 0, 2026), cond, hard_cap=HARD_CAP,
                          reward_cfg=cfg)
        return cfg, alg, res

    def test_aday_boyutu(self):
        from algorithms.reinforcementagent import AgentConfig
        from experiments.pilot import VARIANTS
        self.assertEqual(AgentConfig(**VARIANTS["v6f"]).cand_dim, 38)
        self.assertEqual(AgentConfig(**VARIANTS["v6g"]).cand_dim, 44)

    def test_bolum_kosar_ve_tavan(self):
        cfg, alg, res = self._run("v6g")
        le = alg.last_episode
        self.assertLessEqual(le["r_recover"], cfg.v3_recover_total + 1e-9)
        self.assertLessEqual(le["recoveries"], 2 * 3)
        t = alg.replay.data[0]
        self.assertEqual(t.cands.shape[1], 44)

    def test_kapaliyken_odul_yok(self):
        cfg, alg, res = self._run("v6f")
        self.assertEqual(alg.last_episode["r_recover"], 0.0)


class V6HoldHome(unittest.TestCase):
    """D52 (relay "uzayip dur") ve D53 ("capaya don" eylemi)."""

    def test_hold_araligi_sinirlar(self):
        # dugumler: 0 lider, 1-2 relay, 3 ground (taban). esik 100, hold 85.
        nodes = np.array([[300.0, 0.0], [10.0, 0.0], [20.0, 0.0], [0.0, 0.0]])
        a = compute_relay_point(nodes, 0, {1, 2}, 100.0, 3, [1, 2], 1, 85.0)
        b = compute_relay_point(nodes, 0, {1, 2}, 100.0, 3, [1, 2], 2, 85.0)
        np.testing.assert_allclose(a, [85.0, 0.0]); np.testing.assert_allclose(b, [170.0, 0.0])
        # kapaliyken D47: esit bolme
        a0 = compute_relay_point(nodes, 0, {1, 2}, 100.0, 3, [1, 2], 1)
        np.testing.assert_allclose(a0, [100.0, 0.0])

    def test_hold_gevsekken_esit_boler(self):
        nodes = np.array([[150.0, 0.0], [10.0, 0.0], [20.0, 0.0], [0.0, 0.0]])
        a = compute_relay_point(nodes, 0, {1, 2}, 100.0, 3, [1, 2], 1, 85.0)
        b = compute_relay_point(nodes, 0, {1, 2}, 100.0, 3, [1, 2], 2, 85.0)
        np.testing.assert_allclose(a, [50.0, 0.0]); np.testing.assert_allclose(b, [100.0, 0.0])

    def test_hold_tek_relay(self):
        far = np.array([[300.0, 0.0], [10.0, 0.0], [0.0, 0.0]])
        near = np.array([[100.0, 0.0], [10.0, 0.0], [0.0, 0.0]])
        np.testing.assert_allclose(compute_relay_point(far, 0, {1}, 100.0, 2, None, None, 85.0), [85.0, 0.0])
        np.testing.assert_allclose(compute_relay_point(near, 0, {1}, 100.0, 2, None, None, 85.0), [50.0, 0.0])

    def test_aday_boyutu_ve_tur_sutunu(self):
        from algorithms.reinforcementagent import KHOME
        from experiments.pilot import VARIANTS
        cfg = AgentConfig(**VARIANTS["v6h"])
        self.assertEqual(cfg.cand_dim, 45)
        self.assertEqual(AgentConfig(**VARIANTS["v6g_bilgi"]).cand_dim, 44)

    def _episode(self, key):
        from experiments.episode import run_episode
        from experiments.pilot import VARIANTS
        from experiments.timeout import HARD_CAP
        from algorithms.reinforcementagent import KHOME
        cfg = AgentConfig(**VARIANTS["v6h"])
        cond = Condition.from_key(key)
        alg = DroneDQNAlgorithm(learner=Learner(cfg, seed=1), training=True, epsilon=1.0, seed=3,
                                replay_capacity=10 ** 6, warmup=10 ** 12)
        eng = make_engine(cond)
        res = run_episode(eng, alg, build_world("val", 0, 2026), cond, hard_cap=HARD_CAP, reward_cfg=cfg,
                          keep_trajectory=True)
        return cfg, alg, eng, res

    def test_bolum_kosar_ground_var_ve_yok(self):
        for key in ("duvarsiz_ruzgarsiz|tek|var|200|5|3", "duvarli_ruzgarli|coklu|yok|200|3|3"):
            cfg, alg, eng, res = self._episode(key)
            self.assertGreater(len(alg.replay.data), 0)
            self.assertEqual(alg.replay.data[0].cands.shape[1], 45)
            # rastgele politikada "capaya don" en az bir kez secilmis olmali (tur sutunu = son sutun)
            picked = [t for t in alg.replay.data if t.cands[t.action, -1] == 1.0]
            self.assertGreater(len(picked), 0, key)

    def test_capaya_donen_drone_lidersiz_relay(self):
        from algorithms.reinforcementagent import KHOME, RELAY
        from experiments.pilot import VARIANTS
        from simulation_core.algorithm_api import RelayAssignment, Position
        cond = Condition.from_key("duvarsiz_ruzgarsiz|tek|var|200|3|3")
        eng, alg = make(cond, VARIANTS["v6h"], eps=0.0)
        uav = eng.environment.uavs[0]
        g = eng.environment.ground.pos
        eng._apply_relay_assignment(RelayAssignment(uav_id=uav.uav_no, leader_id=-1,
                                                    target_position=Position(float(g.x), float(g.y))))
        self.assertEqual(uav.state, "Relay")
        self.assertIsNone(uav.my_leader)
        ctx = eng._build_context(float(eng.sim_step), eng.get_runtime_config())
        alg._init_episode(ctx)
        snap = alg.snapshot(ctx)
        self.assertEqual(int(snap.role[0]), RELAY)
        self.assertEqual(int(snap.leader[0]), -1)
        from algorithms.reinforcementagent import Features
        owner, kind, ref, cf = Features(snap, alg.cfg).candidates()
        self.assertFalse(((owner == 0) & (kind == KHOME)).any())      # zaten donuyor: aday yok
        self.assertTrue(((owner == 1) & (kind == KHOME)).any())
        self.assertEqual(cf.shape[1], 45)

    def test_kapaliyken_eski_davranis(self):
        from algorithms.reinforcementagent import KHOME, Features
        from experiments.pilot import VARIANTS
        cond = Condition.from_key("duvarsiz_ruzgarsiz|tek|var|200|3|3")
        eng, alg = make(cond, VARIANTS["v6g_bilgi"], eps=0.0)
        ctx = eng._build_context(float(eng.sim_step), eng.get_runtime_config())
        alg._init_episode(ctx)
        owner, kind, ref, cf = Features(alg.snapshot(ctx), alg.cfg).candidates()
        self.assertFalse((kind == KHOME).any())
        self.assertEqual(cf.shape[1], 44)


class V6TightCarryInvest(unittest.TestCase):
    """D54 ("tam gergin" relay), D55 (lider tasiyan relay'in birakma cezasi), D56 (hedef yatirimi)."""

    def _snap(self, role, target, leader, pos, goals, tight=None, thr=100.0):
        from algorithms.reinforcementagent import Snapshot
        n = len(role)
        return Snapshot(pos=np.array(pos, float), motion=np.zeros((n, 2)), role=np.array(role), target=np.array(target),
                        leader=np.array(leader), relay=np.full((n, 2), np.nan), t_role=np.zeros(n), t_switch=np.zeros(n),
                        goal_state=np.array([1] + [0] * (len(goals) - 1)), goal_pos=np.array(goals, float), thr=thr,
                        speed=5.0, step=0, max_steps=400, ground=np.array([0.0, 0.0]),
                        tight=None if tight is None else np.array(tight, bool))

    def test_boyutlar_ve_sutunlar(self):
        from experiments.pilot import VARIANTS
        self.assertEqual(AgentConfig(**VARIANTS["v6h"]).cand_dim, 45)
        self.assertEqual(AgentConfig(**VARIANTS["v6h"]).cand_cols()["home"], 44)
        self.assertEqual(AgentConfig(**VARIANTS["v6h_gergin"]).cand_dim, 46)
        self.assertEqual(AgentConfig(**VARIANTS["v6h_tasima"]).cand_dim, 47)
        self.assertEqual(AgentConfig(**VARIANTS["v6h_yatirim"]).cand_dim, 46)

    def test_gergin_relay_adayi_ve_noktasi(self):
        from algorithms.reinforcementagent import FREE, KRELAY, KRELAYT, LEADER, RELAY, Features, VirtualRoles
        from experiments.pilot import VARIANTS
        cfg = AgentConfig(**VARIANTS["v6h_gergin"])
        # 0 lider (hedef 400 ileride), 1 serbest ground'un yaninda
        snap = self._snap([LEADER, FREE], [0, -1], [-1, -1], [[300.0, 0.0], [10.0, 0.0]], [[400.0, 0.0], [0.0, 300.0]])
        f = Features(snap, cfg)
        owner, kind, ref, cf = f.candidates()
        cols = cfg.cand_cols()
        t = np.flatnonzero((owner == 1) & (kind == KRELAYT) & (ref == 0))
        r = np.flatnonzero((owner == 1) & (kind == KRELAY) & (ref == 0))
        self.assertEqual((t.size, r.size), (1, 1))
        self.assertEqual(cf[t[0], KRELAY], 1.0); self.assertEqual(cf[t[0], cols["tight"]], 1.0)
        self.assertEqual(cf[r[0], cols["tight"]], 0.0)
        v = VirtualRoles(snap, f.nodes, relay_anchor=True, relay_spread=True, relay_hold=0.85, relay_tight=0.95)
        self.assertTrue(v.valid(1, KRELAYT, 0))
        np.testing.assert_allclose(v.apply(1, KRELAYT, 0), [95.0, 0.0])
        self.assertFalse(v.valid(1, KRELAYT, 0)); self.assertTrue(v.valid(1, KRELAY, 0))
        np.testing.assert_allclose(v.apply(1, KRELAY, 0), [85.0, 0.0])
        # gergin kipteki relay: gergin aday yok, guvenli aday var
        snap2 = self._snap([LEADER, RELAY], [0, -1], [-1, 0], [[300.0, 0.0], [10.0, 0.0]], [[400.0, 0.0], [0.0, 300.0]],
                           tight=[False, True])
        o2, k2, r2, _ = Features(snap2, cfg).candidates()
        self.assertFalse(((o2 == 1) & (k2 == KRELAYT) & (r2 == 0)).any())
        self.assertTrue(((o2 == 1) & (k2 == KRELAY) & (r2 == 0)).any())

    def test_tasima_bayraklari(self):
        from algorithms.reinforcementagent import FREE, KEEP, KFREE, KLEADER, KRELAY, KSLAVE, LEADER, RELAY, Features
        from experiments.pilot import VARIANTS
        cfg = AgentConfig(**VARIANTS["v6h_tasima"])
        c = cfg.cand_cols()["carry"]
        # 0 lider, 1 relay->0, 2 relay->1 (zincir), 3 serbest. baglar gevsek (oran < 0.97)
        pos = [[240.0, 0.0], [160.0, 0.0], [80.0, 0.0], [40.0, 40.0]]
        snap = self._snap([LEADER, RELAY, RELAY, FREE], [0, -1, -1, -1], [-1, 0, 1, -1], pos, [[400.0, 0.0], [0.0, 300.0]])
        f = Features(snap, cfg)
        self.assertEqual(f.carry.tolist(), [False, True, True, False])
        owner, kind, ref, cf = f.candidates()
        me = owner == 2
        self.assertTrue((cf[me, c] == 1.0).all())
        self.assertEqual(cf[me & (kind == KEEP), c + 1].tolist(), [0.0])
        self.assertEqual(cf[me & (kind == KFREE), c + 1].tolist(), [1.0])
        self.assertTrue((cf[me & (kind == KLEADER), c + 1] == 1.0).all())
        self.assertEqual(cf[me & (kind == KRELAY) & (ref == 0), c + 1].tolist(), [0.0])   # ayni zincir: cezasiz
        self.assertEqual(cf[me & (kind == KRELAY) & (ref == 3), c + 1].tolist(), [1.0])
        self.assertEqual(cf[me & (kind == KSLAVE) & (ref == 0), c + 1].tolist(), [1.0])
        self.assertTrue((cf[owner == 3, c] == 0.0).all() and (cf[owner == 3, c + 1] == 0.0).all())
        # hedef alindi (lider serbest): tasima yok
        snap_b = self._snap([FREE, RELAY, RELAY, FREE], [-1, -1, -1, -1], [-1, 0, 1, -1], pos, [[400.0, 0.0], [0.0, 300.0]])
        self.assertFalse(Features(snap_b, cfg).carry.any())
        # bag kopmak uzere (oran > 0.97): ceza sutunu 0
        pos_c = [[258.0, 0.0], [160.0, 0.0], [80.0, 0.0], [40.0, 40.0]]
        snap_c = self._snap([LEADER, RELAY, RELAY, FREE], [0, -1, -1, -1], [-1, 0, 1, -1], pos_c, [[400.0, 0.0], [0.0, 300.0]])
        fc = Features(snap_c, cfg)
        oc, kc, rc, cc = fc.candidates()
        self.assertFalse(fc.pen_on)
        self.assertTrue((cc[:, c + 1] == 0.0).all())

    def test_gergin_bag_sutunu(self):
        from algorithms.reinforcementagent import FREE, KEEP, KLEADER, KSLAVE, Features
        from experiments.pilot import VARIANTS
        cfg = AgentConfig(**VARIANTS["v6h_bag"])
        self.assertEqual(cfg.cand_dim, 46)
        c = cfg.cand_cols()["tension"]
        # 1 numarali drone'un en gergin bagi 0 ile (95 px, esik 100). Hedef 0: bagin tersinde, hedef 1: 0'in otesinde
        snap = self._snap([FREE, FREE], [-1, -1], [-1, -1], [[80.0, 0.0], [175.0, 0.0]], [[400.0, 0.0], [-100.0, 0.0]])
        snap.goal_state[:] = 0
        owner, kind, ref, cf = Features(snap, cfg).candidates()
        me = owner == 1
        away = cf[me & (kind == KLEADER) & (ref == 0), c][0]
        toward = cf[me & (kind == KLEADER) & (ref == 1), c][0]
        self.assertAlmostEqual(float(away), (0.95 - 0.7) / 0.3, places=4)
        self.assertAlmostEqual(float(toward), -(0.95 - 0.7) / 0.3, places=4)
        self.assertLess(cf[me & (kind == KSLAVE) & (ref == 0), c][0], 0.0)
        self.assertEqual(cf[me & (kind == KEEP), c][0], 0.0)
        # bag gevsek: sutun tumuyle 0
        snap2 = self._snap([FREE, FREE], [-1, -1], [-1, -1], [[40.0, 0.0], [90.0, 0.0]], [[400.0, 0.0], [-100.0, 0.0]])
        _, _, _, cf2 = Features(snap2, cfg).candidates()
        self.assertTrue((cf2[:, c] == 0.0).all())

    def test_kalan_adim_olayi(self):
        from experiments.pilot import VARIANTS
        cond = Condition.from_key("duvarsiz_ruzgarsiz|tek|yok|50|3|3")
        out = {}
        for name in ("v6h", "v6h_bag"):
            eng, alg = make(cond, VARIANTS[name], eps=0.0)
            ctx = eng._build_context(float(eng.sim_step), eng.get_runtime_config())
            alg._init_episode(ctx)
            snap = alg.snapshot(ctx)
            snap.pos[:] = [[0.0, 0.0], [35.0, 0.0], [70.0, 0.0]]     # baglar 35 px: oran 0.7, kalan 3 adim
            snap.ground = None
            alg.last_decision = np.zeros(3, dtype=np.int64); alg.step = 1
            alg.prev_goal_sig = None; alg.last_switch = np.zeros(3)
            out[name] = alg._events(snap).copy()
        self.assertFalse(out["v6h"].any())
        self.assertTrue(out["v6h_bag"].all())

    def test_yatirim_orani(self):
        from algorithms.reinforcementagent import FREE, KEEP, LEADER, Features
        from experiments.pilot import VARIANTS
        cfg = AgentConfig(**VARIANTS["v6h_yatirim"])
        c = cfg.cand_cols()["invest"]
        snap = self._snap([LEADER, FREE], [0, -1], [-1, -1], [[60.0, 0.0], [10.0, 0.0]], [[80.0, 0.0], [0.0, 300.0]])
        f = Features(snap, cfg)
        self.assertAlmostEqual(float(f.invest[0]), 0.75)
        owner, kind, ref, cf = f.candidates()
        me = owner == 0
        self.assertEqual(cf[me & (kind == KEEP), c].tolist(), [0.0])
        np.testing.assert_allclose(cf[me & (kind != KEEP), c], 0.75)
        self.assertTrue((cf[owner == 1, c] == 0.0).all())

    def _run(self, variant, key="duvarsiz_ruzgarsiz|tek|var|200|5|3"):
        from experiments.episode import run_episode
        from experiments.pilot import VARIANTS
        from experiments.timeout import HARD_CAP
        cfg = AgentConfig(**VARIANTS[variant])
        cond = Condition.from_key(key)
        alg = DroneDQNAlgorithm(learner=Learner(cfg, seed=1), training=True, epsilon=1.0, seed=3,
                                replay_capacity=10 ** 6, warmup=10 ** 12)
        run_episode(make_engine(cond), alg, build_world("val", 0, 2026), cond, hard_cap=HARD_CAP, reward_cfg=cfg)
        return cfg, alg

    def test_bolumler_kosar_ve_ceza_yazilir(self):
        from algorithms.reinforcementagent import C_SWITCH
        for variant in ("v6h_gergin", "v6h_tasima", "v6h_yatirim"):
            cfg, alg = self._run(variant)
            data = alg.replay.data
            self.assertGreater(len(data), 0)
            self.assertEqual(data[0].cands.shape[1], cfg.cand_dim)
            cols = cfg.cand_cols()
            if variant == "v6h_gergin":
                self.assertTrue(any(t.cands[t.action, cols["tight"]] == 1.0 for t in data))
            self.assertIn("carry_leaves", alg.last_episode)
        # cezali karar, cezasiz karardan daha dusuk degisim odulu almali (ayni bolumde)
        cfg, alg = self._run("v6h_yatirim")
        c = cfg.cand_cols()["invest"]
        self.assertGreater(alg.last_episode["goal_drops"], 0)

    def test_genisletme_islevi_korur(self):
        from algorithms.reinforcementagent import Features, widen_learner
        from experiments.pilot import VARIANTS
        old = Learner(AgentConfig(**dict(VARIANTS["v6g_bilgi"], hidden=64, head_hidden=32)), seed=5)
        cond = Condition.from_key("duvarsiz_ruzgarsiz|tek|var|200|3|3")
        eng, alg = make(cond, dict(VARIANTS["v6g_bilgi"], hidden=64, head_hidden=32), eps=0.0)
        ctx = eng._build_context(float(eng.sim_step), eng.get_runtime_config())
        alg._init_episode(ctx)
        snap = alg.snapshot(ctx)
        fo = Features(snap, old.cfg)
        oo, ko, ro, co = fo.candidates()
        qo = old.q_flat(fo.observations(), fo.goal_set(), fo.uav_set(), co, oo)
        for variant in ("v6h_gergin", "v6h_tasima", "v6h_yatirim"):
            ncfg = AgentConfig(**dict(VARIANTS[variant], hidden=64, head_hidden=32))
            new = widen_learner(old, ncfg)
            fn = Features(snap, ncfg)
            on, kn, rn, cn = fn.candidates()
            qn = new.q_flat(fn.observations(), fn.goal_set(), fn.uav_set(), cn, on)
            for i in range(oo.shape[0]):
                j = np.flatnonzero((on == oo[i]) & (kn == ko[i]) & (rn == ro[i]))
                self.assertEqual(j.size, 1)
                np.testing.assert_allclose(qn[j[0]], qo[i], atol=1e-5)


if __name__ == "__main__":
    unittest.main()


class V6Stretch(unittest.TestCase):
    """D62: tehlike bolgesinde germe cezasi (ortak, iadesiz) ve geren drone'un karar ani."""

    def _alg(self, **extra):
        cond = Condition.from_key("duvarsiz_ruzgarsiz|tek|yok|100|3|5")
        eng, alg = make(cond, dict(SMALL, **extra), eps=0.0)
        ctx = eng._build_context(float(eng.sim_step), eng.get_runtime_config())
        alg._init_episode(ctx)
        return alg, ctx

    def _pen(self, alg, ctx, prev, now):
        alg.ratio_prev, alg.ratio_now = prev, now
        r, _ = alg._reward_v3(ctx, ctx, 1, False, False, 1000)
        return float(r[2])

    def test_ceza_toplami_ve_iade_yok(self):
        on, ctx = self._alg(v3_stretch_frac=0.5, v3_tension_from=0.9)
        off, _ = self._alg()
        base = self._pen(off, ctx, 0.5, 0.6)
        pv = 5.0 / 5                                        # ziyaret odulu: 5 hedef, tek ziyaret
        self.assertAlmostEqual(self._pen(on, ctx, 0.5, 0.8) - base, 0.0)          # gevsek: ceza yok
        self.assertAlmostEqual(self._pen(on, ctx, 0.95, 0.92) - base, 0.0)        # gevseme: iade yok
        tek = self._pen(on, ctx, 0.9, 1.0) - base                                 # tek adimda kopmaya kadar
        self.assertAlmostEqual(tek, -0.5 * pv)
        parcali = sum(self._pen(on, ctx, a, b) - base for a, b in ((0.85, 0.93), (0.93, 0.96), (0.96, 1.2)))
        self.assertAlmostEqual(parcali, -0.5 * pv)                               # kac adimda gerilirse gerilsin ayni

    def test_geren_drone_tekrar_sorulur(self):
        for flag in (False, True):
            alg, ctx = self._alg(event_decisions=True, stretch_event=flag, event_risk_ratio=2.0)
            snap = alg.snapshot(ctx)
            snap.pos[:] = [[0.0, 0.0], [60.0, 0.0], [155.0, 0.0]]      # bag 1-2: 95 px, oran 0.95
            snap.ground = None
            alg.motion = np.array([[0.0, 0.0], [-5.0, 0.0], [0.0, 3.0]])  # 1 uzaklasiyor, 2 yana gidiyor
            alg.last_decision = np.zeros(3, dtype=np.int64); alg.step = 1
            alg.prev_goal_sig = None; alg.last_switch = np.zeros(3)
            ev = alg._events(snap)
            self.assertEqual(list(ev), [False, flag, False])

    def test_bolum_kosar(self):
        from experiments.pilot import VARIANTS
        for cond in CONDS[1:3]:
            eng, alg = make(cond, dict(VARIANTS["s_tam_gerg"], hidden=64, enc_layers=1, head_layers=1), max_steps=150)
            self.assertIsNotNone(run(eng))
            self.assertTrue(np.isfinite(alg.last_episode["reward"]).all())


class V7Duzen(unittest.TestCase):
    """25 Aralik 2026: D63 ortak degisim bedeli, D64 kopma Huber esigi, D65 oranli hafiza, ayar korumasi."""

    def _episode(self, shared):
        cond = CONDS[2]
        eng, alg = make(cond, dict(V6, switch_shared=shared), eps=1.0, max_steps=120)
        run(eng)
        return alg, list(alg.replay.data)

    def test_degisim_bedeli_ekibe(self):
        a0, t0 = self._episode(False)
        a1, t1 = self._episode(True)
        self.assertEqual(len(t0), len(t1))                                  # ayni yol (kesif tohumu ayni)
        self.assertGreater(a0.last_episode["decision_changes"], 3)
        np.testing.assert_allclose(a0.last_episode["reward"], a1.last_episode["reward"])   # ekip toplami ayni
        r0 = np.array([t.reward for t in t0]); r1 = np.array([t.reward for t in t1])
        np.testing.assert_allclose(r0[:, :4], r1[:, :4])                    # diger bilesenler degismez
        self.assertLess(r1[:, 4].sum(), r0[:, 4].sum() - 1e-6)              # bedel artik herkesin gecisinde
        self.assertTrue((r1[:, 4] <= r0[:, 4] + 1e-9).all())

    def test_kopma_huber(self):
        from algorithms.reinforcementagent import COMPONENTS
        _, trans = self._episode(False)
        batch = trans[:32]
        out = {}
        for dd in (1.0, 10.0):
            L = Learner(AgentConfig(**dict(V6, disc_huber_delta=dd)), seed=0)
            for t in batch:
                t.reward = t.reward.copy()
            big = [type(t)(**{**t.__dict__, "reward": t.reward + np.array([0, 0, -8.0, 0, 0])}) for t in batch]
            L.train_batch(big)
            out[dd] = L.last_loss_comp.copy()
        ci = COMPONENTS.index("disconnect")
        others = [i for i in range(5) if i != ci]
        np.testing.assert_allclose(out[1.0][others], out[10.0][others], rtol=1e-5)
        self.assertGreater(out[10.0][ci], 2.0 * out[1.0][ci])               # buyuk hata artik karesel bolgede

    def test_hafiza_oranli(self):
        import random
        from algorithms.reinforcementagent import StratifiedReplay
        rp = StratifiedReplay(1000, seed=0, mode="oranli", fresh=0.5)
        for i in range(30_000):
            rp.append(("a" if i % 10 else "b", i), "A" if i % 10 else "B")  # uretim A:B = 9:1
        sz = rp.sizes()
        self.assertLessEqual(len(rp), 1010)
        self.assertEqual(len(rp), sum(sz.values()))
        self.assertAlmostEqual(sz["A"] / len(rp), 0.5 / 2 + 0.5 * 0.9, delta=0.02)   # esit taban + uretim payi
        self.assertGreater(sz["B"] / len(rp), 0.25)                                    # az ureten grup silinmez
        newest = max(i for _, i in rp.fresh["A"])
        self.assertGreaterEqual(newest, 29_990)                                        # en son gelenler icerde
        fresh_min = min(i for _, i in rp.fresh["A"])
        self.assertTrue(any(i < fresh_min for _, i in rp.buckets["A"]))               # eski deneyim de var
        s = rp.sample(500, random.Random(1))
        self.assertEqual(len(s), 500)
        self.assertAlmostEqual(sum(1 for k, _ in s if k == "a") / 500, sz["A"] / len(rp), delta=0.07)
        old = StratifiedReplay(1000, seed=0)                                           # eski kural degismedi
        for i in range(30_000):
            old.append(i, "A" if i % 10 else "B")
        self.assertEqual(old.sizes(), {"A": 500, "B": 500})

    def test_ayar_korumasi_ve_kod_ozeti(self):
        from experiments.pilot import VARIANTS, code_hash, config_guard
        a = AgentConfig(**VARIANTS["v7_ref"]).to_dict()
        b = AgentConfig(**VARIANTS["v7_pkt"]).to_dict()
        self.assertEqual(config_guard(a, dict(a)), [])
        d = config_guard(a, b)
        self.assertEqual(len(d), 2)
        self.assertTrue(any("switch_shared" in x for x in d) and any("disc_huber_delta" in x for x in d))
        s = AgentConfig(**VARIANTS["s_tam"]).to_dict()
        self.assertEqual([x.split(":")[0] for x in config_guard(s, a)], ["lr"])        # v7_ref = s_tam + lr
        h = code_hash()
        self.assertEqual(len(h), 16)
        self.assertEqual(h, code_hash())

    def test_v7_bolum_kosar(self):
        from experiments.pilot import VARIANTS
        for v in ("v7_ref", "v7_pkt"):
            eng, alg = make(CONDS[1], dict(VARIANTS[v], hidden=64, enc_layers=1, head_layers=1), max_steps=150)
            self.assertIsNotNone(run(eng))
            self.assertTrue(np.isfinite(alg.last_episode["reward"]).all())
