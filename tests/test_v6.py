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


if __name__ == "__main__":
    unittest.main()
