import sys, collections as C, numpy as np
sys.path.insert(0,'.')
from algorithms.reinforcementagent import load_checkpoint
from algorithms.model import DroneDQNAlgorithm
from experiments.conditions import Condition
from experiments.episode import make_engine, run_episode
from experiments.timeout import HARD_CAP
from simulation_core.worlds import build_world
learner,_=load_checkpoint(sys.argv[1], with_optimizer=False)
RN={0:'Free',1:'Lider',2:'Slave',3:'Relay'}
for ck in sys.argv[2:]:
    cond=Condition.from_key(ck); pair=C.Counter(); mov=C.Counter(); nl=C.Counter(); far=[]; ends=C.Counter(); who=C.Counter(); need=[]
    for i in range(20):
        alg=DroneDQNAlgorithm(learner=learner,training=False,epsilon=0.0,seed=0,replay_capacity=10**7,warmup=10**12)
        w=build_world('val',i,2026); eng=make_engine(cond)
        res=run_episode(eng,alg,w,cond,hard_cap=HARD_CAP,reward_cfg=learner.cfg,keep_trajectory=True)
        r=res.row; ends[r['end']]+=1
        env=eng.environment; g=np.array([env.ground.pos.x,env.ground.pos.y])
        gd=[np.hypot(q.pos.x-g[0],q.pos.y-g[1]) for q in env.goals]
        need.append(max(gd)/cond.thr)
        if r['end']!='network_disconnected': continue
        T=res.trajectory; P=T['pos'].astype(float); R=T['role']
        a,b=r['disc_drone_a'],r['disc_drone_b']
        ra='Ground' if a==0 else RN[int(R[-1][a-1])]; rb='Ground' if b==0 else RN[int(R[-1][b-1])]
        pair[tuple(sorted((ra,rb)))]+=1
        for d in (a,b):
            if d==0: continue
            m=np.hypot(*(P[-1][d-1]-P[-2][d-1]))>0.5
            who[(RN[int(R[-1][d-1])],'hareketli' if m else 'duran')]+=1
        mv=tuple(sorted(('hareketli' if (x and np.hypot(*(P[-1][x-1]-P[-2][x-1]))>0.5) else 'duran') for x in (a,b)))
        mov[mv]+=1
        nl[tuple(sorted(C.Counter(RN[int(x)] for x in R[-1]).items()))]+=1
        rem=[np.hypot(q.pos.x-g[0],q.pos.y-g[1]) for q in env.goals if q.visit_count<cond.visits_required]
        far.append((r['visited'],r['steps'],round(min(rem)/cond.thr,2),round(max(rem)/cond.thr,2)))
    print('\n==',ck,dict(ends)); print(' en uzak hedef/esik (20 harita): ort %.2f max %.2f'%(np.mean(need),max(need)))
    print(' kopan halkanin uclari (rol):',pair.most_common())
    print(' uclarin hareketi:',mov.most_common()); print(' uc rol x hareket:',who.most_common())
    print(' kopma anindaki rol dagilimi:',nl.most_common(6))
    print(' (ziyaret, adim, kalan en yakin/esik, kalan en uzak/esik):',far)
