"""Fizibilite: lider hedefe, digerleri ground-lider dogrusu uzerinde esit aralikli (ideal zincir)."""
import sys, math, collections as C, numpy as np
sys.path.insert(0,'.')
from simulation_core.algorithm_api import AlgorithmPlan, GoalAssignment, RelayAssignment, SimulationAlgorithm, Position
from algorithms.reinforcementagent import AgentConfig
from experiments.conditions import Condition
from experiments.episode import make_engine, run_episode
from experiments.timeout import HARD_CAP
from simulation_core.worlds import build_world
class Lastik(SimulationAlgorithm):
    keep_team=True; relay_in_place=True; shared_goals=False
    def __init__(s, order): s.order=order; s.chain=None
    def reset(s): s.chain=None
    def build_plan(s, ctx):
        g=ctx.ground.position
        if s.chain is None:
            s.chain=[u.id for u in sorted(ctx.uavs,key=lambda u:-math.hypot(u.position.x-g.x,u.position.y-g.y))]
        by={u.id:u for u in ctx.uavs}; ga=[]; ra=[]
        L=by[s.chain[0]]
        if L.target_goal_id is None:
            need=ctx.config.revisit_visits if ctx.config.target_eval_mode=='revisit' else 1
            rem=[q for q in ctx.goals if q.visit_count<need and q.state!='Visited']
            if rem:
                if s.order=='yakin': q=min(rem,key=lambda q:math.hypot(q.position.x-L.position.x,q.position.y-L.position.y))
                else: q=min(rem,key=lambda q:math.atan2(q.position.y-g.y,q.position.x-g.x))
                ga.append(GoalAssignment(L.id,q.id))
        n=len(s.chain)
        for k,a in enumerate(s.chain[1:],1):
            f=(n-k)/n
            ra.append(RelayAssignment(a,L.id,Position(g.x+f*(L.position.x-g.x),g.y+f*(L.position.y-g.y))))
        return AlgorithmPlan(goal_assignments=tuple(ga),relay_assignments=tuple(ra))
if __name__ == '__main__':
    order=sys.argv[1]
    for ck in sys.argv[2:]:
        cond=Condition.from_key(ck); ends=C.Counter(); use=[]
        for i in range(20):
            r=run_episode(make_engine(cond),Lastik(order),build_world('val',i,2026),cond,hard_cap=HARD_CAP,reward_cfg=AgentConfig()).row
            ends[r['end']]+=1
            if r['success']: use.append(r['time_used'])
        print(order,ck,dict(ends),'sure kullanimi ort %.2f max %.2f'%(np.mean(use),max(use)) if use else '')
