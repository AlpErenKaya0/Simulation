"""Zayif bolge teshisi: ground var, esik 100/200, drone 2/3/5. Her kosulda
(a) ideal esit aralikli zincir (fizibilite tavani), (b) egitilmis model; kopma yeri ve rol kullanimi."""
import sys, math, json, collections as C, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/teshis')
RN = {0: 'Free', 1: 'Lider', 2: 'Slave', 3: 'Relay'}

def one(args):
    ck, i, model = args
    from algorithms.reinforcementagent import load_checkpoint, AgentConfig
    from algorithms.model import DroneDQNAlgorithm
    from experiments.conditions import Condition
    from experiments.episode import make_engine, run_episode
    from experiments.timeout import HARD_CAP
    from simulation_core.worlds import build_world
    from lastik import Lastik
    cond = Condition.from_key(ck); w = build_world('val', i, 2026)
    out = {'cond': ck, 'i': i}
    eng = make_engine(cond)
    r = run_episode(eng, Lastik('aci'), w, cond, hard_cap=HARD_CAP, reward_cfg=AgentConfig()).row
    out['ideal'] = r['success']; out['ideal_end'] = r['end']
    env = eng.environment; g = np.array([env.ground.pos.x, env.ground.pos.y])
    gd = [float(np.hypot(q.pos.x - g[0], q.pos.y - g[1])) for q in env.goals]
    out['far'] = max(gd) / (cond.uavs * cond.thr); out['mean'] = float(np.mean(gd)) / (cond.uavs * cond.thr)
    learner, _ = load_checkpoint(model, with_optimizer=False)
    alg = DroneDQNAlgorithm(learner=learner, training=False, epsilon=0.0, seed=0, replay_capacity=10**7, warmup=10**12)
    eng = make_engine(cond)
    res = run_episode(eng, alg, w, cond, hard_cap=HARD_CAP, reward_cfg=learner.cfg, keep_trajectory=True)
    r = res.row; R = res.trajectory['role']; P = res.trajectory['pos'].astype(float)
    out.update(ok=r['success'], end=r['end'], cov=r['coverage'], tused=r['time_used'], maxlink=r['max_link'])
    out['max_relay'] = int((R == 3).sum(1).max()); out['max_lider'] = int((R == 1).sum(1).max())
    out['relay_share'] = float((R == 3).mean()); out['slave_share'] = float((R == 2).mean())
    out['free_share'] = float((R == 0).mean()); out['lider_share'] = float((R == 1).mean())
    if r['end'] == 'network_disconnected':
        a, b = r['disc_drone_a'], r['disc_drone_b']
        ra = 'Ground' if a == 0 else RN[int(R[-1][a - 1])]; rb = 'Ground' if b == 0 else RN[int(R[-1][b - 1])]
        out['pair'] = '-'.join(sorted((ra, rb)))
        env = eng.environment
        rem = [float(np.hypot(q.pos.x - g[0], q.pos.y - g[1])) for q in env.goals if q.visit_count < cond.visits_required]
        out['rem_near'] = min(rem) / cond.thr if rem else 0.0
        # kopma aninda liderin ground'a uzakligi / (N*esik)
        lid = [k for k in range(cond.uavs) if R[-1][k] == 1]
        out['lid_far'] = max(float(np.hypot(*(P[-1][k] - g))) for k in lid) / cond.thr if lid else -1
    return out

if __name__ == '__main__':
    model, nw = sys.argv[1], int(sys.argv[2])
    conds = [f"{e}|{v}|var|{t}|{u}|{q}" for e in ('duvarsiz_ruzgarsiz', 'duvarli_ruzgarli') for v in ('tek', 'coklu')
             for t in (100, 200) for u in (2, 3, 5) for q in (3, 5, 10)]
    jobs = [(c, i, model) for c in conds for i in range(nw)]
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(one, jobs, chunksize=4))
    json.dump(rows, open(sys.argv[3], 'w'))
    print(len(rows))
