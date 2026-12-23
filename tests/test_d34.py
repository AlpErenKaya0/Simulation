"""D34 testleri: zincir oznitelikleri, islevi koruyan genisletme, n-step, kotali hafiza, gerginlik."""
import random
import unittest

import numpy as np
import torch

from algorithms.model import DroneDQNAlgorithm
from algorithms.reinforcementagent import (
    CHAIN_DIM, N_COMP, AgentConfig, Features, Learner, ReplayBuffer, StratifiedReplay, Transition,
    chain_structure, pairwise_distances, widen_learner,
)
from experiments.conditions import Condition
from experiments.episode import load_condition, make_engine
from simulation_core.worlds import build_world

torch.set_num_threads(1)
BASE = AgentConfig(hidden=64, enc_layers=1, head_layers=1, reward_version=3)
NEW = AgentConfig(**{**BASE.to_dict(), "chain_features": True, "n_step": 3, "v3_tension": 1.0})


def snapshot_after(cond, steps=40, seed=0):
    eng = make_engine(cond)
    alg = DroneDQNAlgorithm(learner=Learner(BASE, seed=seed), training=False, epsilon=1.0, seed=seed,
                            max_episode_steps=400)
    eng.algorithm = alg
    load_condition(eng, build_world("train", 3), cond)
    eng.start_simulation()
    for _ in range(steps):
        if eng.move_uavs():
            break
    ctx = eng._build_context(float(eng.sim_step), eng.get_runtime_config())
    if alg.goal_pos is None:
        alg._init_episode(ctx)
    return alg.snapshot(ctx), ctx, alg


def tr(r, disc, done=False, tag=0.0):
    o = np.full(4, tag, np.float16)
    return Transition(obs=o, gset=o, uset=o, cands=o, action=int(tag), reward=np.full(N_COMP, r, np.float32),
                      discount=disc, done=done, next_obs=None if done else o + 1, next_gset=o, next_uset=o,
                      next_cands=o)


class ChainTests(unittest.TestCase):
    def test_line_with_ground_anchor(self):
        pts = np.array([[0, 0], [50, 0], [100, 0], [-50, 0]], float)      # 3 drone + ground (indeks 3)
        depth, pmax, up, a = chain_structure(pairwise_distances(pts), 3)
        self.assertEqual(a, 3)
        np.testing.assert_array_equal(depth, [1, 2, 3, 0])
        np.testing.assert_allclose(up, [50, 50, 50, 0])
        np.testing.assert_allclose(pmax, [50, 50, 50, 0])

    def test_center_anchor_without_ground(self):
        pts = np.array([[0, 0], [40, 0], [100, 0]], float)
        depth, pmax, up, a = chain_structure(pairwise_distances(pts), None)
        self.assertEqual(a, 1)
        np.testing.assert_array_equal(depth, [1, 0, 1])
        np.testing.assert_allclose(pmax, [40, 0, 60])

    def test_minimax_path(self):
        # 0-2 dogrudan 90, 0-1-2 halkalari 60: MST yolu en uzun halkasi kucuk olandir
        pts = np.array([[0, 0], [45, 40], [90, 0], [-10, 0]], float)
        depth, pmax, up, _ = chain_structure(pairwise_distances(pts), 3)
        self.assertLess(pmax[2], 90.0)

    def test_observation_dims(self):
        for cond in (Condition("duvarli_ruzgarli", 100, 5, 5, "tek", "var"),
                     Condition("duvarsiz_ruzgarsiz", 200, 3, 3)):
            snap, _, _ = snapshot_after(cond)
            f_old, f_new = Features(snap, BASE), Features(snap, NEW)
            o_old, o_new = f_old.observations(), f_new.observations()
            self.assertEqual(o_new.shape[1], BASE.obs_dim + CHAIN_DIM)
            np.testing.assert_array_equal(o_new[:, :BASE.obs_dim], o_old)
            self.assertTrue(((o_new[:, -CHAIN_DIM:] >= 0) & (o_new[:, -CHAIN_DIM:] <= 1)).all())


class WidenTests(unittest.TestCase):
    def test_function_preserving(self):
        old = Learner(BASE, seed=1)
        # momentler dolu olsun diye birkac guncelleme
        snap, _, _ = snapshot_after(Condition("duvarli_ruzgarli", 100, 5, 5, "tek", "var"))
        f = Features(snap, BASE)
        obs, gs, us = f.observations(), f.goal_set(), f.uav_set()
        owner, _, _, cf = f.candidates()
        new = widen_learner(old, NEW)
        fn = Features(snap, NEW)
        q_old = old.q_flat(obs, gs, us, cf, owner)
        q_new = new.q_flat(fn.observations(), fn.goal_set(), fn.uav_set(), fn.candidates()[3], owner)
        np.testing.assert_allclose(q_old, q_new, atol=1e-5)
        w = new.online.obs_enc[0].weight
        self.assertTrue(torch.all(w[:, BASE.obs_dim:BASE.obs_dim + CHAIN_DIM] == 0))
        with torch.no_grad():
            tq = new.target.obs_enc[0].weight[:, BASE.obs_dim:BASE.obs_dim + CHAIN_DIM]
        self.assertTrue(torch.all(tq == 0))

    def test_optimizer_state_carried(self):
        cond = Condition("duvarsiz_ruzgarsiz", 200, 3, 3)
        eng = make_engine(cond)
        old = Learner(BASE, seed=2)
        alg = DroneDQNAlgorithm(learner=old, training=True, epsilon=1.0, seed=0, max_episode_steps=200,
                                warmup=16, train_every=2)
        eng.algorithm = alg
        for wi in range(10):
            load_condition(eng, build_world("train", wi), cond)
            eng.start_simulation()
            for _ in range(200):
                if eng.move_uavs():
                    break
            if old.updates:
                break
        self.assertGreater(old.updates, 0)
        new = widen_learner(old, NEW)
        self.assertEqual(new.updates, old.updates)
        st = new.optimizer.state_dict()["state"]
        self.assertGreater(len(st), 0)


class NStepTests(unittest.TestCase):
    def test_combine(self):
        seq = [tr(1.0, 0.5, tag=0), tr(2.0, 0.5, tag=1), tr(4.0, 0.5, tag=2)]
        c = DroneDQNAlgorithm.combine(seq)
        np.testing.assert_allclose(c.reward, 1 + 0.5 * 2 + 0.25 * 4)
        self.assertAlmostEqual(c.discount, 0.125)
        self.assertEqual(c.action, 0)
        np.testing.assert_array_equal(c.next_obs, seq[-1].next_obs)

    def test_queue_and_terminal_flush(self):
        alg = DroneDQNAlgorithm(learner=Learner(NEW, seed=0), training=True, warmup=10 ** 9, replay_capacity=100)
        alg._push_nstep(0, tr(1.0, 0.5, tag=0))
        alg._push_nstep(0, tr(1.0, 0.5, tag=1))
        self.assertEqual(len(alg.replay), 0)
        alg._push_nstep(0, tr(1.0, 0.5, tag=2))
        self.assertEqual(len(alg.replay), 1)                  # 0..2
        alg._push_nstep(0, tr(1.0, 0.5, done=True, tag=3))  # 1..3, 2..3, 3
        out = alg.replay.data
        self.assertEqual(len(out), 4)
        self.assertEqual([t.action for t in out], [0, 1, 2, 3])
        self.assertEqual([t.done for t in out], [False, True, True, True])
        np.testing.assert_allclose(out[3].reward, 1.0)

    def test_episode_counts_match_one_step(self):
        cond = Condition("duvarsiz_ruzgarsiz", 200, 3, 3)
        counts = []
        for n in (1, 3):
            cfg = AgentConfig(**{**BASE.to_dict(), "n_step": n})
            eng = make_engine(cond)
            alg = DroneDQNAlgorithm(learner=Learner(cfg, seed=0), training=True, epsilon=1.0, seed=5,
                                    max_episode_steps=300, warmup=10 ** 9, replay_capacity=10 ** 6)
            eng.algorithm = alg
            load_condition(eng, build_world("train", 2), cond)
            eng.start_simulation()
            for _ in range(400):
                if eng.move_uavs():
                    break
            counts.append(len(alg.replay))
        self.assertEqual(counts[0], counts[1])


class StratifiedTests(unittest.TestCase):
    def test_quota_and_reservoir(self):
        r = StratifiedReplay(10, seed=0)
        for i in range(30):
            r.append(tr(i, 0.9, tag=i), "a")
        self.assertEqual(len(r), 10)
        for i in range(5):
            r.append(tr(100 + i, 0.9, tag=100 + i), "b")
        self.assertEqual(r.sizes(), {"a": 5, "b": 5})
        kept = sorted(int(t.action) for t in r.buckets["a"])
        self.assertTrue(any(k < 10 for k in kept) or len(kept) == 5)
        s = r.sample(64, random.Random(0))
        self.assertEqual(len(s), 64)

    def test_plain_buffer_unchanged(self):
        b = ReplayBuffer(3)
        for i in range(5):
            b.append(tr(i, 0.9, tag=i))
        self.assertEqual(sorted(t.action for t in b.data), [2, 3, 4])


class TensionTests(unittest.TestCase):
    def test_off_equals_v3(self):
        cond = Condition("duvarli_ruzgarli", 100, 5, 5, "tek", "var")
        _, ctx, alg = snapshot_after(cond)
        need = alg.goal_need(ctx)
        base = alg._phi(ctx, need)
        alg.cfg = NEW
        on = alg._phi(ctx, need)
        self.assertLessEqual(on, base + 1e-12)
        alg.cfg = AgentConfig(**{**NEW.to_dict(), "v3_tension_from": 10.0})
        self.assertAlmostEqual(alg._phi(ctx, need), base)


if __name__ == "__main__":
    unittest.main()
