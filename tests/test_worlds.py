import math
import unittest

import numpy as np

from experiments.conditions import Condition, all_conditions
from simulation_core.engine import SimulationEngine
from simulation_core.walls import Wall, point_segment_distance
from simulation_core.worlds import (
    BORDER, CANVAS_H, CANVAS_W, MAX_GOALS, MAX_UAVS, build_world, derive_seed,
    load_into_engine,
)

THRESHOLDS = (50, 100, 200, 500)


def mst_bottleneck(points):
    p = np.asarray(points, dtype=float)
    n = len(p)
    if n < 2:
        return 0.0
    d = np.sqrt(((p[:, None] - p[None]) ** 2).sum(-1))
    in_tree = np.zeros(n, bool)
    in_tree[0] = True
    best = d[0].copy()
    worst = 0.0
    for _ in range(n - 1):
        m = np.where(in_tree, np.inf, best)
        j = int(np.argmin(m))
        worst = max(worst, m[j])
        in_tree[j] = True
        best = np.minimum(best, d[j])
    return worst


class WorldTests(unittest.TestCase):
    def test_deterministic(self):
        a, b = build_world("train", 7), build_world("train", 7)
        self.assertEqual(a.fingerprint, b.fingerprint)
        for thr in THRESHOLDS:
            self.assertEqual(a.uav_layout(thr), b.uav_layout(thr))

    def test_train_and_bench_are_disjoint(self):
        train = {derive_seed(2026, "train", i) for i in range(2000)}
        bench = {derive_seed(2026, "bench", i) for i in range(2000)}
        self.assertFalse(train & bench)
        self.assertNotEqual(build_world("train", 0).fingerprint, build_world("bench", 0).fingerprint)

    def test_every_prefix_is_connected_at_every_threshold(self):
        for k in range(30):
            w = build_world("bench", k)
            for thr in THRESHOLDS:
                layout = w.uav_layout(thr)
                self.assertEqual(len(layout), MAX_UAVS)
                for n in (2, 3, 5, 10, 20):
                    self.assertLessEqual(mst_bottleneck(layout[:n]), 0.9 * thr + 1e-6, (k, thr, n))

    def test_positions_valid(self):
        for k in range(30):
            w = build_world("train", k)
            self.assertEqual(len(w.goals), MAX_GOALS)
            pts = list(w.goals) + [p for thr in THRESHOLDS for p in w.uav_layout(thr)]
            for x, y in pts:
                self.assertTrue(BORDER <= x <= CANVAS_W - BORDER and BORDER <= y <= CANVAS_H - BORDER)
                for wall in w.walls:
                    d = point_segment_distance((x, y), (wall.x1, wall.y1), (wall.x2, wall.y2))
                    self.assertGreaterEqual(d, 25.0 - 1e-9)

    def test_center_and_shape_shared_across_thresholds(self):
        # Ilk drone her esikte merkezin 0.3 x esik yakininda.
        for k in range(20):
            w = build_world("bench", k)
            for thr in THRESHOLDS:
                x, y = w.uav_layout(thr)[0]
                self.assertLessEqual(math.hypot(x - w.center[0], y - w.center[1]), 0.3 * thr + 1e-6)

    def test_load_into_engine_uses_prefix(self):
        w = build_world("bench", 3)
        eng = SimulationEngine(comm_thr=200)
        cond = Condition("duvarli_ruzgarli", 100, 5, 10)
        load_into_engine(eng, w, uavs=cond.uavs, goals=cond.goals, thr=cond.thr,
                         walls=cond.walls, zones=cond.zones)
        self.assertEqual(eng.comm_thr, 100)
        self.assertEqual([(u.pos.x, u.pos.y) for u in eng.uavs], list(w.uav_positions(5, 100)))
        self.assertEqual([(g.pos.x, g.pos.y) for g in eng.goals], list(w.goals[:10]))
        self.assertEqual(eng.walls, list(w.walls))
        self.assertEqual(eng.slow_zones, list(w.zones))

    def test_grid_size_and_folders_unique(self):
        conds = all_conditions()
        self.assertEqual(len(conds), 1280)                      # D26
        self.assertEqual(len({c.folder for c in conds}), 1280)
        for c in conds[::97]:
            self.assertEqual(Condition.from_key(c.key), c)
            self.assertEqual(Condition.from_folder(c.folder), c)

    def test_ground_goals_within_reach_and_prefix(self):
        from experiments.conditions import GROUND_REACH
        from simulation_core.worlds import GROUND_REACH as W_REACH
        self.assertEqual(GROUND_REACH, W_REACH)
        for k in range(6):
            w = build_world("bench", k)
            cx, cy = w.center
            for u in (2, 5, 20):
                for thr in THRESHOLDS:
                    gl = w.goal_layout(u, thr, True)
                    self.assertEqual(len(gl), MAX_GOALS)
                    R = GROUND_REACH * u * thr
                    for x, y in gl:
                        self.assertLessEqual(math.hypot(x - cx, y - cy), R + 1e-6)
                        self.assertTrue(BORDER <= x <= CANVAS_W - BORDER and BORDER <= y <= CANVAS_H - BORDER)
                    self.assertEqual(gl, build_world("bench", k).goal_layout(u, thr, True))
            # disk tum haritayi kapsiyorsa temel hedeflerle ayni
            self.assertEqual(w.goal_layout(20, 500, True), w.goals)

    def test_ground_loaded_at_center(self):
        w = build_world("bench", 2)
        eng = SimulationEngine(comm_thr=100)
        load_into_engine(eng, w, uavs=5, goals=10, thr=100, walls=True, zones=False, ground=True)
        self.assertEqual((eng.environment.ground.pos.x, eng.environment.ground.pos.y), w.center)
        self.assertEqual([(g.pos.x, g.pos.y) for g in eng.goals], list(w.goal_layout(5, 100, True)[:10]))
        # baslangicta drone'lar + ground bagli
        pts = [(u.pos.x, u.pos.y) for u in eng.uavs] + [w.center]
        self.assertLessEqual(mst_bottleneck(pts), 100 + 1e-6)


class RevisitTests(unittest.TestCase):
    """Coklu ziyaret: adim saati, bekleme suresi, hedef basina K ziyaret, basari."""

    def test_revisit_step_clock(self):
        from experiments.conditions import REVISIT_COOLDOWN, REVISIT_VISITS
        from experiments.episode import make_engine, run_episode
        from simulation_core.registry import AlgorithmRegistry
        cond = Condition("duvarsiz_ruzgarsiz", 500, 2, 3, "coklu", "yok")
        eng = make_engine(cond)
        alg = AlgorithmRegistry().create("greedy_distance")
        visits = []
        orig = eng._advance_uavs

        def spy(t, cfg):
            before = [g.visit_count for g in eng.goals]
            orig(t, cfg)
            for g, b in zip(eng.goals, before):
                if g.visit_count > b:
                    visits.append((g.goal_no, t, g.visit_count))

        eng._advance_uavs = spy
        res = run_episode(eng, alg, build_world("bench", 0), cond)
        self.assertEqual(res.row["end"], "all_goals_visited")
        self.assertEqual(res.row["visited"], REVISIT_VISITS * 3)
        self.assertEqual(res.row["coverage"], 1.0)
        for gno in (1, 2, 3):
            times = [t for g, t, _ in visits if g == gno]
            self.assertEqual(len(times), REVISIT_VISITS)
            self.assertTrue(all(b - a >= REVISIT_COOLDOWN for a, b in zip(times, times[1:])))
        # deterministik
        res2 = run_episode(eng, alg, build_world("bench", 0), cond)
        self.assertEqual(res.row["steps"], res2.row["steps"])

    def test_ground_disconnect_detected(self):
        from experiments.episode import make_engine, run_episode
        from simulation_core.registry import AlgorithmRegistry
        # Greedy baglantiyi korumaz: ground'dan uzaklasinca kopma ground ile olmali.
        cond = Condition("duvarsiz_ruzgarsiz", 50, 2, 20, "tek", "var")
        alg = AlgorithmRegistry().create("greedy_distance")
        n_ground = 0
        for k in range(10):
            r = run_episode(make_engine(cond), alg, build_world("bench", k), cond).row
            if r["end"] == "network_disconnected":
                n_ground += int(0 in (r["disc_drone_a"], r["disc_drone_b"]))
        self.assertGreater(n_ground, 0)


class WallFollowResetTests(unittest.TestCase):
    def _engine_with_wall(self):
        eng = SimulationEngine(comm_thr=1000, algorithm_name="greedy_distance")
        eng.set_config_provider(lambda: __import__("simulation_core.config", fromlist=["x"]).SimulationConfig())
        eng.walls = [Wall(100.0, 0.0, 100.0, 200.0)]
        eng.add_uav(90, 100)
        eng.add_goal(150, 100)   # duvarin arkasinda
        eng.add_goal(20, 100)    # geri tarafta, yol acik
        return eng

    def test_task_change_clears_slide_memory(self):
        eng = self._engine_with_wall()
        uav = eng.uavs[0]
        g_behind, g_back = eng.goals
        uav.state, uav.target = "Leader", g_behind
        g_behind.state = "Assigned"
        for _ in range(3):
            eng._step(uav, uav.target.pos, uav.move_to_target)
        self.assertIn(uav.uav_no, eng._wall_follow)   # duvar boyunca kayiyor
        y_before = uav.pos.y
        self.assertNotEqual(y_before, 100.0)
        # Gorev degisir: geri taraftaki hedefe dogrudan gidebilmeli.
        uav.target = g_back
        x0 = uav.pos.x
        eng._step(uav, uav.target.pos, uav.move_to_target)
        self.assertLess(uav.pos.x, x0)                # duz gitti, kaymadi
        self.assertNotIn(uav.uav_no, eng._wall_follow)
        self.assertEqual(eng.wall_hits.get(uav.uav_no), 2)  # ilk adim duvara degmez


if __name__ == "__main__":
    unittest.main()


class TimeoutTests(unittest.TestCase):
    """Bolume ozgu adil zaman siniri (D22) ve egitim butcesi kesmesi (D23)."""

    def test_reference_simple_cases(self):
        from experiments.timeout import reference_steps
        self.assertEqual(reference_steps((0, 0), [(50, 0)]), 10)
        self.assertEqual(reference_steps((0, 0), [(50, 0), (100, 0)]), 20)
        # coklu: 2 hedef, 2 ziyaret, bekleme 100 -> geri donup beklemek gerekir
        self.assertEqual(reference_steps((0, 0), [(50, 0)], visits=2, cooldown=100), 110)

    def test_limit_depends_only_on_task(self):
        from experiments.timeout import KAPPA, MARGIN, episode_limit
        w = build_world("bench", 4)
        base = Condition("duvarsiz_ruzgarsiz", 200, 5, 20)
        lim, ref = episode_limit(w, base)
        self.assertEqual(lim, math.ceil(KAPPA * ref) + MARGIN)
        # duvar/ruzgar siniri degistirmez (ortam zorlugu sonucta gorunur)
        self.assertEqual(episode_limit(w, Condition("duvarli_ruzgarli", 200, 5, 20))[0], lim)
        # daha cok hedef / coklu ziyaret -> daha uzun sinir
        self.assertGreater(episode_limit(w, Condition("duvarsiz_ruzgarsiz", 200, 5, 100))[0], lim)
        self.assertGreater(episode_limit(w, Condition("duvarsiz_ruzgarsiz", 200, 5, 20, "coklu"))[0], lim)
        self.assertLess(episode_limit(w, Condition("duvarsiz_ruzgarsiz", 200, 5, 1))[0], lim)

    def test_same_limit_for_every_algorithm(self):
        from experiments.episode import make_engine, run_episode
        from simulation_core.registry import AlgorithmRegistry
        cond = Condition("duvarli_ruzgarli", 100, 3, 10, "coklu", "var")
        w = build_world("bench", 1)
        lims = {run_episode(make_engine(cond), AlgorithmRegistry().create(a), w, cond).row["max_steps"]
                for a in ("greedy_distance", "connectivity_current")}
        self.assertEqual(len(lims), 1)

    def test_disconnect_never_cheaper_than_waiting(self):
        from algorithms.reinforcementagent import AgentConfig, team_reward
        cfg = AgentConfig()
        for left in (0, 10, 500, 20000):
            for remaining in (0, 1, 50):
                L = max(left, 1) + 100
                disc = team_reward(cfg, 0, remaining, True, False, steps_left=left,
                                   total_visits=100, limit=L).sum()
                # zaman asimina kadar bekle, ziyaret yok; sonda zaman asimi cezasi (D27)
                wait = (-cfg.step_cost * (left + 1) / L
                        + team_reward(cfg, 0, remaining, False, False, steps_left=0, total_visits=100,
                                      limit=L, timeout=True).sum() + cfg.step_cost / L)
                self.assertLessEqual(disc, wait - 2.0 + 1e-9)  # kopma beklemekten >= 2 kotu
                self.assertGreaterEqual(disc, -4.5 - 1e-9)    # olcek sinirli (D24, D27)

    def test_timeout_costs_unfinished_work(self):
        """D27 (P1): zaman asimi bitirilmeyen is kadar ceza; her ziyaret oyalanmaktan iyi."""
        from algorithms.reinforcementagent import C_STEP, AgentConfig, team_reward
        cfg = AgentConfig()
        r = team_reward(cfg, 0, 30, False, False, steps_left=0, total_visits=100, limit=1000, timeout=True)
        self.assertAlmostEqual(r[C_STEP], -cfg.step_cost / 1000 - cfg.timeout_penalty * 30 / 100)
        r0 = team_reward(cfg, 0, 30, False, False, steps_left=5, total_visits=100, limit=1000)
        self.assertAlmostEqual(r0[C_STEP], -cfg.step_cost / 1000)     # sinirdan once ceza yok
        # bir hedef daha ziyaret edip zaman asimina dusmek > ziyaret etmeden dusmek
        a = team_reward(cfg, 1, 29, False, False, steps_left=0, total_visits=100, limit=1000, timeout=True).sum()
        b = team_reward(cfg, 0, 30, False, False, steps_left=0, total_visits=100, limit=1000, timeout=True).sum()
        self.assertGreater(a, b)
        self.assertGreater(cfg.gamma ** 1000, 0.5)                   # 1000 adim sonrasi gorunur (P1)

    def test_swarm_centroid_at_center(self):
        """D26: drone sayisi degisse de suru agirlik merkezi dunya merkezinde (gecerliyse)."""
        import math
        exact = total = 0
        for k in range(20):
            w = build_world("train", k)
            for thr in THRESHOLDS:
                for u in (2, 3, 5, 10):
                    p = w.uav_positions(u, thr)
                    self.assertEqual(len(p), u)
                    self.assertTrue(all(w.wall_free(x, y) for x, y in p))
                    near = min(math.hypot(x - w.center[0], y - w.center[1]) for x, y in p)
                    self.assertLessEqual(near, 0.9 * thr + 1e-6)      # ground'a bagli baslar
                    cx = sum(x for x, _ in p) / u; cy = sum(y for _, y in p) / u
                    exact += math.hypot(cx - w.center[0], cy - w.center[1]) < 0.01
                    total += 1
        self.assertGreater(exact / total, 0.7)

    def test_fixed_episode_plan_same_worlds(self):
        """D26: sabit bolum modu; plan bolum sayisini tasir, ε 0.30 -> 0.05."""
        from experiments.training import TrainerConfig, _plan_iteration
        c = TrainerConfig(name="x")
        self.assertEqual(c.iterations_total, 25)
        p0, p24 = _plan_iteration(c, 0), _plan_iteration(c, 24)
        self.assertEqual(p0["episodes"], c.episodes_per_condition)
        self.assertAlmostEqual(p0["epsilon"], 0.30)
        self.assertAlmostEqual(p24["epsilon"], 0.05)
        self.assertEqual(len(c.conditions()), 1280)

    def test_worlds_per_iteration_seed_independent(self):
        """D28: her iterasyon yeni dunya; dunya tohumdan bagimsiz."""
        from experiments.training import WORLDS_PER_ITERATION
        a = build_world("train", 0 * WORLDS_PER_ITERATION + 2, 2026)
        b = build_world("train", 1 * WORLDS_PER_ITERATION + 2, 2026)
        self.assertNotEqual(a.seed, b.seed)
        self.assertEqual(a.seed, build_world("train", 2, 2026).seed)

    def test_world_master_per_seed(self):
        """D29: tohum 0 = master_seed (calisan ana_s0 ile ayni); diger tohumlar farkli ama tekrarlanabilir."""
        from experiments.training import TrainerConfig
        m = [TrainerConfig(name="x", seed=s).world_master for s in (0, 1, 2)]
        self.assertEqual(m, [2026, 2027, 2028])
        fp = [build_world("train", 1005, k).fingerprint for k in m]
        self.assertEqual(len(set(fp)), 3)
        self.assertEqual(fp[1], build_world("train", 1005, TrainerConfig(name="y", seed=1).world_master).fingerprint)

    def test_budget_cut_exact_and_bootstrapped(self):
        from algorithms.model import DroneDQNAlgorithm
        from algorithms.reinforcementagent import AgentConfig
        from experiments.episode import make_engine, run_episode
        cond = Condition("duvarsiz_ruzgarsiz", 500, 3, 40, "coklu", "yok")
        alg = DroneDQNAlgorithm(cfg=AgentConfig(hidden=32, head_hidden=32, set_hidden=16), epsilon=0.0, seed=0)

        class Rec:
            def __init__(self): self.t = []
            def decision(self, r): pass
            def transition(self, r): self.t.append(r)
        rec = Rec()
        alg.recorder = rec
        row = run_episode(make_engine(cond), alg, build_world("bench", 2), cond, cut_at=37).row
        self.assertEqual(row["end"], "budget_cut")
        self.assertEqual(row["steps"], 37)
        self.assertEqual(row["cut"], 1)
        self.assertTrue(rec.t and all(not t["done"] for t in rec.t))      # kesme terminal degil
        self.assertEqual(row["success"] + row["disconnect"] + row["timeout"] + row["cut"], 1)


class GoalInvariantTests(unittest.TestCase):
    def test_no_double_or_cooling_assignment(self):
        from simulation_core.algorithm_api import AlgorithmPlan, GoalAssignment
        eng = SimulationEngine(comm_thr=1000)
        eng.add_uav(100, 100); eng.add_uav(110, 100); eng.add_goal(300, 100)
        eng._apply_plan(AlgorithmPlan(goal_assignments=(GoalAssignment(uav_id=1, goal_id=1),
                                                        GoalAssignment(uav_id=2, goal_id=1))))
        self.assertIs(eng.uavs[0].target, eng.goals[0])
        self.assertIsNone(eng.uavs[1].target)               # ikinci lider reddedildi
        eng.goals[0].state = "Visited"
        eng.uavs[0].target = None
        eng._apply_plan(AlgorithmPlan(goal_assignments=(GoalAssignment(uav_id=2, goal_id=1),)))
        self.assertIsNone(eng.uavs[1].target)               # beklemedeki hedefe atama yok
