import unittest

import numpy as np
import torch

from algorithms.model import DroneDQNAlgorithm, _role_of
from algorithms.reinforcementagent import (
    N_COMP, AgentConfig, Features, Learner, Snapshot,
)
from experiments.conditions import Condition
from simulation_core.config import SimulationConfig
from simulation_core.engine import SimulationEngine
from simulation_core.worlds import build_world, load_into_engine

torch.set_num_threads(1)
CFG = AgentConfig(hidden=64, enc_layers=1, head_layers=1)


class ListRecorder:
    def __init__(self):
        self.decisions, self.transitions = [], []

    def decision(self, row):
        self.decisions.append(row)

    def transition(self, row):
        self.transitions.append(row)


def make(cond, world_index=0, eps=1.0, seed=0, learner=None, max_steps=300, keep_prob=0.6):
    eng = SimulationEngine(comm_thr=cond.thr)
    eng.set_config_provider(lambda: SimulationConfig(target_eval_mode="single_visit", uav_speed=5.0))
    cfg = AgentConfig(**{**CFG.to_dict(), "explore_keep_prob": keep_prob})
    alg = DroneDQNAlgorithm(learner=learner or Learner(cfg, seed=seed), training=False,
                            epsilon=eps, seed=seed, max_episode_steps=max_steps)
    eng.algorithm = alg
    w = build_world("train", world_index)
    load_into_engine(eng, w, uavs=cond.uavs, goals=cond.goals, thr=cond.thr,
                     walls=cond.walls, zones=cond.zones)
    return eng, alg


def run(eng, max_iter=10_000):
    eng.start_simulation()
    stop = None
    for _ in range(max_iter):
        stop = eng.move_uavs()
        if stop:
            break
    return stop


class VirtualRolesMatchEngine(unittest.TestCase):
    """Ajanin bekledigi roller == motorun plani uyguladiktan sonraki roller."""

    def test_random_policy_many_steps(self):
        mismatches = checks = 0
        for wi, cond in enumerate([Condition("duvarli_ruzgarli", 200, 10, 20),
                                   Condition("duvarsiz_ruzgarsiz", 100, 5, 10),
                                   Condition("duvarli_ruzgarsiz", 500, 20, 40)]):
            eng, alg = make(cond, world_index=wi, eps=1.0, keep_prob=0.3)
            orig = eng._apply_plan

            def checked(plan, eng=eng, alg=alg):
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
                    if alg.expected.get(i) != key:
                        mismatches += 1

            eng._apply_plan = checked
            run(eng)
        self.assertGreater(checks, 1000)
        self.assertEqual(mismatches, 0)


class FeatureTests(unittest.TestCase):
    def test_dims_and_pack_roundtrip(self):
        cond = Condition("duvarli_ruzgarli", 100, 5, 20)
        eng, alg = make(cond, eps=1.0)
        eng.start_simulation()
        for _ in range(30):
            eng.move_uavs()
        ctx = eng._build_context(0.0, eng.get_runtime_config())
        snap = alg.snapshot(ctx)
        f1 = Features(snap, CFG)
        o1 = f1.observations()
        _, k1, r1, c1 = f1.candidates()
        self.assertEqual(o1.shape, (5, CFG.obs_dim))
        self.assertEqual(c1.shape[1], CFG.cand_dim)
        snap2 = Snapshot.unpack(snap.pack(), snap.goal_pos, snap.thr, snap.speed, snap.max_steps)
        f2 = Features(snap2, CFG)
        _, k2, r2, c2 = f2.candidates()
        np.testing.assert_allclose(o1, f2.observations(), atol=1e-4)
        np.testing.assert_array_equal(k1, k2)
        np.testing.assert_array_equal(r1, r2)
        np.testing.assert_allclose(c1, c2, atol=1e-4)
        # Her drone'un ilk adayi keep
        owner, kind, _, _ = f1.candidates()
        for d in range(5):
            self.assertEqual(kind[np.flatnonzero(owner == d)[0]], 0)


class RecordAndReplay(unittest.TestCase):
    def test_replay_from_decision_log_is_identical(self):
        cond = Condition("duvarli_ruzgarli", 200, 5, 10)
        eng, alg = make(cond, world_index=3, eps=0.5, seed=7, keep_prob=0.7)
        rec = ListRecorder()
        alg.recorder = rec
        traj1 = []
        eng.start_simulation()
        stop = None
        while stop is None:
            stop = eng.move_uavs()
            traj1.append(tuple((u.pos.x, u.pos.y, u.state) for u in eng.uavs))
        end1 = alg.last_episode
        self.assertGreater(len(rec.decisions), 0)

        # Yeniden oynatma: politika yok, yalnizca kayitli kararlar.
        eng2, alg2 = make(cond, world_index=3, eps=0.0, seed=999)
        forced = {}
        for r in rec.decisions:
            forced.setdefault(r["step"], []).append(r)
        alg2.forced = forced
        traj2 = []
        eng2.start_simulation()
        stop2 = None
        while stop2 is None:
            stop2 = eng2.move_uavs()
            traj2.append(tuple((u.pos.x, u.pos.y, u.state) for u in eng2.uavs))
        self.assertEqual(stop, stop2)
        self.assertEqual(traj1, traj2)
        np.testing.assert_allclose(end1["reward"], alg2.last_episode["reward"])

    def test_reward_decomposition_consistent(self):
        cond = Condition("duvarsiz_ruzgarli", 100, 3, 5)
        eng, alg = make(cond, world_index=5, eps=0.3)
        rec = ListRecorder()
        alg.recorder = rec
        run(eng)
        R = alg.last_episode["reward"]
        self.assertEqual(R.shape, (N_COMP,))
        # degisim bileseni = -switch_cost x karar degisikligi sayisi
        self.assertAlmostEqual(R[4], -CFG.switch_cost * alg.last_episode["decision_changes"], places=6)
        self.assertEqual(alg.last_episode["decision_changes"], len(rec.decisions))
        # her gecis ya bootstrap'li ya da terminal
        for t in rec.transitions:
            self.assertEqual(t["done"], t["s_next"] is None)


class LearnerTests(unittest.TestCase):
    def test_local_training_runs_and_checkpoint_roundtrip(self):
        cond = Condition("duvarsiz_ruzgarsiz", 200, 3, 5)
        eng, alg = make(cond, eps=1.0)
        alg.enable_training(True)
        alg.warmup, alg.train_every = 32, 2
        for wi in range(4):
            w = build_world("train", wi)
            load_into_engine(eng, w, uavs=3, goals=5, thr=200, walls=False, zones=False)
            run(eng)
        self.assertGreater(alg.learner.updates, 0)
        import tempfile, os
        from algorithms.reinforcementagent import load_checkpoint, save_checkpoint
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.pt")
            save_checkpoint(p, alg.learner, {"iteration": 3})
            l2, extra = load_checkpoint(p)
            self.assertEqual(extra["iteration"], 3)
            for a, b in zip(alg.learner.online.parameters(), l2.online.parameters()):
                self.assertTrue(torch.equal(a, b))


if __name__ == "__main__":
    unittest.main()
