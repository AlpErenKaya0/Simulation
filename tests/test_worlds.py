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
        self.assertEqual([(u.pos.x, u.pos.y) for u in eng.uavs], list(w.uav_layout(100)[:5]))
        self.assertEqual([(g.pos.x, g.pos.y) for g in eng.goals], list(w.goals[:10]))
        self.assertEqual(eng.walls, list(w.walls))
        self.assertEqual(eng.slow_zones, list(w.zones))

    def test_grid_size_and_folders_unique(self):
        conds = all_conditions()
        self.assertEqual(len(conds), 720)
        self.assertEqual(len({c.folder for c in conds}), 720)
        self.assertEqual(Condition.from_key(conds[123].key), conds[123])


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
