"""Fizibilite kontrolu: sabit hareket kurallariyla tek zincir (Lider<-Slave<-Slave...) hedefleri alabiliyor mu?"""
import sys, math, collections as C, numpy as np
sys.path.insert(0,'.')
from simulation_core.algorithm_api import AlgorithmPlan, GoalAssignment, SlaveAssignment, SimulationAlgorithm
from algorithms.reinforcementagent import AgentConfig
from experiments.conditions import Condition
from experiments.episode import make_engine, run_episode
from experiments.timeout import HARD_CAP
from simulation_core.worlds import build_world
class Zincir(SimulationAlgorithm):
    keep_team=True; relay_in_place=False; shared_goals=False
    def __init__(s, order): s.order=order; s.chain=None
    def reset(s): s.chain=None
    def build_plan(s, ctx):
        g=ctx.ground.position
        if s.chain is None:
            s.chain=[u.id for u in sorted(ctx.uavs,key=lambda u:-math.hypot(u.position.x-g.x,u.position.y-g.y))]
        by={u.id:u for u in ctx.uavs}; ga=[]; sa=[]
        L=by[s.chain[0]]
        if L.target_goal_id is None:
            need=ctx.config.revisit_visits if ctx.config.target_eval_mode=='revisit' else 1
            rem=[q for q in ctx.goals if q.visit_count<need and q.state!='Visited']
            if rem:
                if s.order=='yakin': q=min(rem,key=lambda q:math.hypot(q.position.x-L.position.x,q.position.y-L.position.y))
                else: q=min(rem,key=lambda q:math.atan2(q.position.y-g.y,q.position.x-g.x))
                ga.append(GoalAssignment(L.id,q.id))
        for a,b in zip(s.chain[1:],s.chain[:-1]):
            if by[a].state!='Slave' or by[a].leader_id!=b: sa.append(SlaveAssignment(a,b))
        return AlgorithmPlan(goal_assignments=tuple(ga),slave_assignments=tuple(sa))
order=sys.argv[1]
for ck in sys.argv[2:]:
    cond=Condition.from_key(ck); ends=C.Counter(); use=[]
    for i in range(20):
        r=run_episode(make_engine(cond),Zincir(order),build_world('val',i,2026),cond,hard_cap=HARD_CAP,reward_cfg=AgentConfig()).row
        ends[r['end']]+=1
        if r['success']: use.append(r['time_used'])
    print(order,ck,dict(ends),'sure kullanimi ort %.2f'%np.mean(use) if use else '')
