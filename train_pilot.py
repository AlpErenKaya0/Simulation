"""D40: pilot egitim (az kosul, sifirdan, dogrulama dunyalarinda olcum). Ayrinti: experiments/pilot.py.

    python train_pilot.py --name pilot_v6 --variant v6
    python train_pilot.py --name duman --variant v6 --episodes 32 --eval-every 16 --val-worlds 2 --workers 4
"""
import argparse

from experiments.pilot import CONDITION_SETS, VARIANTS, PilotConfig, run

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--variant", default="v6", choices=sorted(VARIANTS))
    ap.add_argument("--runs-dir", default="runs")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--episodes", type=int, default=18_000)
    ap.add_argument("--eval-every", type=int, default=600)
    ap.add_argument("--val-worlds", type=int, default=10)
    ap.add_argument("--max-hours", type=float, default=30.0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--reach-start", type=float, default=1.0)
    ap.add_argument("--reach-adaptive", action="store_true")
    ap.add_argument("--eps-share", type=float, default=0.4)
    ap.add_argument("--reach-step", type=float, default=0.05)
    ap.add_argument("--focus", type=float, default=0.0)
    ap.add_argument("--lr-end", type=float, default=0.0)
    ap.add_argument("--eps-start", type=float, default=0.30)
    ap.add_argument("--reach-window", type=int, default=40)
    ap.add_argument("--world-master", type=int, default=6060)
    ap.add_argument("--val-master", type=int, default=2026)
    ap.add_argument("--set", default="zor", choices=sorted(CONDITION_SETS))
    ap.add_argument("--replay-mode", default="esit", choices=("esit", "oranli"))
    ap.add_argument("--replay-fresh", type=float, default=0.5)
    ap.add_argument("--replay-capacity", type=int, default=300_000)
    ap.add_argument("--reach-full-share", type=float, default=0.0)
    ap.add_argument("--kod-degisikligine-izin", action="store_true")
    a = ap.parse_args()
    run(PilotConfig(name=a.name, variant=a.variant, conditions=list(CONDITION_SETS[a.set]), reach_start=a.reach_start, reach_adaptive=a.reach_adaptive, reach_step=a.reach_step, focus=a.focus, lr_end=a.lr_end, eps_start=a.eps_start, reach_window=a.reach_window, world_master=a.world_master, val_master=a.val_master, eps_decay_share=a.eps_share, workers=a.workers, episodes=a.episodes,
                    eval_every=a.eval_every, val_worlds=a.val_worlds, max_hours=a.max_hours, seed=a.seed,
                    replay_mode=a.replay_mode, replay_fresh=a.replay_fresh, replay_capacity=a.replay_capacity,
                    reach_full_share=a.reach_full_share),
        runs_dir=a.runs_dir, allow_code_change=a.kod_degisikligine_izin)
