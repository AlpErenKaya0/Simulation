"""
Bir bolumu kayittan BIREBIR yeniden oynatir (karar D14).

Bolum = dunya (bolum + indeks) + kosul + karar degisiklikleri kaydi. Simulasyon
deterministik oldugu icin ag agirliklarina gerek yoktur: drone'lar kayitli
anlarda kayitli kararlari, diger her adimda "keep" uygular.

Kullanim (proje kokunden):
    python tools/replay.py --run runs/ana --iteration 12 \
        --condition duvarli_ruzgarli/ziyaret_tek/ground_var/esik_200/drone_05/hedef_010 --episode 3
    python tools/replay.py ... --out bolum.npz     # adim adim konum/rol disa aktar

Cikti: kayittaki bolum ozeti ile yeniden oynatmanin karsilastirmasi
(bitis, adim, ziyaret, odul bilesenleri). Uyusmazlik varsa cikis kodu 1.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402

from algorithms.model import DroneDQNAlgorithm  # noqa: E402
from algorithms.reinforcementagent import AgentConfig  # noqa: E402
from experiments.conditions import Condition  # noqa: E402
from experiments.episode import make_engine, run_episode  # noqa: E402
from experiments.storage import read_json, read_parquet  # noqa: E402
from simulation_core.worlds import build_world  # noqa: E402

CHECK = ("end", "steps", "visited", "r_visit", "r_success", "r_disconnect", "r_step", "r_switch", "decision_changes")


def replay(run: str, iteration: int, folder: str, episode: int, out: str = "") -> bool:
    cfg = read_json(os.path.join(run, "config.json"))
    base = os.path.join(run, f"iter_{iteration:04d}", folder)
    eps = [e for e in read_parquet(os.path.join(base, "episodes.parquet")) if e["episode"] == episode]
    if not eps:
        raise SystemExit(f"Bolum bulunamadi: {base} #{episode}")
    rec = eps[0]
    dec_path = os.path.join(base, "decisions.parquet")
    decisions = [d for d in read_parquet(dec_path) if d["episode"] == episode] if os.path.exists(dec_path) else []
    forced = {}
    for d in decisions:
        forced.setdefault(int(d["step"]), []).append(
            {"drone": int(d["drone"]), "kind": int(d["kind"]), "ref": int(d["ref"]), "order": int(d["order"])}
        )
    cond = Condition(rec["env"], int(rec["thr"]), int(rec["uavs"]), int(rec["goals"]),
                     rec.get("visit", "tek"), rec.get("ground", "yok"))
    master = int(cfg["master_seed"]) + (int(cfg.get("seed", 0)) if rec["world_split"] == "train" else 0)  # D29
    world = build_world(rec["world_split"], int(rec["world_index"]), master)
    if world.fingerprint != rec["world_hash"]:
        raise SystemExit("Dunya parmak izi uyusmuyor: kod surumu farkli olabilir.")
    agent = AgentConfig.from_dict(cfg["agent"])
    alg = DroneDQNAlgorithm(cfg=agent, training=False, epsilon=0.0)
    alg.forced = forced
    cut = int(rec["steps"]) if rec.get("end") == "budget_cut" else None
    res = run_episode(make_engine(cond), alg, world, cond, hard_cap=int(cfg["max_steps"]), cut_at=cut,
                      reward_cfg=agent, keep_trajectory=bool(out))
    ok = True
    print(f"Kosul: {cond.label} | dunya {world.split}/{world.index} ({world.fingerprint})")
    print(f"{'alan':18s} {'kayit':>14s} {'yeniden':>14s}")
    for k in CHECK:
        a, b = rec[k], res.row[k]
        same = a == b if isinstance(a, str) else abs(float(a) - float(b)) < 1e-4
        ok &= same
        print(f"{k:18s} {str(a):>14s} {str(b):>14s} {'' if same else '  <-- FARKLI'}")
    if out:
        np.savez_compressed(out, **res.trajectory)
        print(f"Yorunge yazildi: {out} (pos: adim x drone x 2, role: 0 Free 1 Leader 2 Slave 3 Relay)")
    print("SONUC:", "BIREBIR AYNI" if ok else "UYUSMAZLIK")
    return ok


def main() -> None:
    ap = argparse.ArgumentParser(description="Bolumu karar kaydindan yeniden oynat")
    ap.add_argument("--run", required=True)
    ap.add_argument("--iteration", type=int, required=True)
    ap.add_argument("--condition", required=True, help="ornek: duvarli_ruzgarli/ziyaret_tek/ground_var/esik_200/drone_05/hedef_010")
    ap.add_argument("--episode", type=int, required=True)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    sys.exit(0 if replay(a.run, a.iteration, a.condition, a.episode, a.out) else 1)


if __name__ == "__main__":
    main()
