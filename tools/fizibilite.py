"""Gorev cozulebilirlik (fizibilite) testi: hedefe gitmenin IMKANSIZ oldugu durum var mi?

Her kosul x dunya icin KESIN (alt sinir) kontroller:
  H1 Ulasilamaz hedef: baslangictan hedefe duvarlara carpmadan yol yok
     (ground varsa: yol, ground'a zincir menzili R = drone x esik icinde kalmali;
     zincirin en uzak drone'u ground'dan R'den uzaga gidemez, baglantilar mesafeyle olculur).
  H2 Sure alt siniri: en uzak hedefe duvar-farkinda en kisa yol / hiz
     + (K-1) x bekleme  >  bolum siniri  ise hicbir ekip yetisemez.
Ek (kesin olmayan) gosterge:
  S1 Tek drone duvar-farkinda en-yakin-hedef turu / sinir  (>1: tek drone yetmez;
     ekip bolusurse yine mumkun olabilir). Yalniz ground yok + tek/coklu icin.

Duvarlar yalniz duvarli ortamlarda var; duvarsiz ortamlarda H1/H2 tanim geregi saglanir
(sinir, duz cizgi referansinin 2.5 kati + 200).

Izgara: 4 px; duvara 3 px'ten yakin hucreler kapali (ince duvar + guvenlik payi).

Kullanim: python tools/fizibilite.py [--worlds 30] [--split bench]
Cikti: sonuclar/fizibilite.md
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import time

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from experiments.conditions import (GOAL_COUNTS, GROUNDS, THRESHOLDS, UAV_COUNTS, VISITS,  # noqa: E402
                                    Condition)
from experiments.timeout import UAV_SPEED, episode_limit  # noqa: E402
from simulation_core.worlds import CANVAS_H, CANVAS_W, build_world  # noqa: E402

CELL = 4.0
WALL_MARGIN = 3.0


class Grid:
    def __init__(self, walls):
        self.nx, self.ny = int(CANVAS_W // CELL), int(CANVAS_H // CELL)
        xs = (np.arange(self.nx) + 0.5) * CELL
        ys = (np.arange(self.ny) + 0.5) * CELL
        X, Y = np.meshgrid(xs, ys, indexing="ij")
        self.X, self.Y = X, Y
        free = np.ones_like(X, dtype=bool)
        for w in walls:
            ax, ay, bx, by = w.x1, w.y1, w.x2, w.y2
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy or 1e-9
            t = np.clip(((X - ax) * dx + (Y - ay) * dy) / L2, 0, 1)
            d = np.hypot(X - (ax + t * dx), Y - (ay + t * dy))
            free &= d >= WALL_MARGIN
        self.free = free
        self._graphs = {}

    def idx(self, x, y):
        i = min(self.nx - 1, max(0, int(x // CELL)))
        j = min(self.ny - 1, max(0, int(y // CELL)))
        return i * self.ny + j

    def nearest_free(self, x, y):
        k = self.idx(x, y)
        if self.free.ravel()[k]:
            return k
        d = np.hypot(self.X - x, self.Y - y)
        d[~self.free] = np.inf
        return int(np.argmin(d))

    def graph(self, center=None, radius=None):
        key = None if radius is None else round(radius, 3)
        if key in self._graphs:
            return self._graphs[key]
        mask = self.free.copy()
        if radius is not None:
            mask &= np.hypot(self.X - center[0], self.Y - center[1]) <= radius
        n = self.nx * self.ny
        ids = np.arange(n).reshape(self.nx, self.ny)
        rows, cols, vals = [], [], []
        for di, dj, wgt in ((1, 0, 1.0), (0, 1, 1.0), (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2))):
            a = mask[max(0, -di):self.nx - max(0, di), max(0, -dj):self.ny - max(0, dj)]
            b = mask[max(0, di):, max(0, dj):][: a.shape[0], : a.shape[1]] if dj >= 0 else \
                mask[max(0, di):, : self.ny + dj][: a.shape[0], : a.shape[1]]
            ia = ids[max(0, -di):self.nx - max(0, di), max(0, -dj):self.ny - max(0, dj)]
            ib = ids[max(0, di):, max(0, dj):][: a.shape[0], : a.shape[1]] if dj >= 0 else \
                ids[max(0, di):, : self.ny + dj][: a.shape[0], : a.shape[1]]
            ok = a & b
            rows.append(ia[ok]); cols.append(ib[ok]); vals.append(np.full(ok.sum(), wgt * CELL))
        r, c, v = np.concatenate(rows), np.concatenate(cols), np.concatenate(vals)
        g = csr_matrix((np.concatenate([v, v]), (np.concatenate([r, c]), np.concatenate([c, r]))), shape=(n, n))
        self._graphs[key] = g
        return g


def nn_tour_steps(dist, start_row, goal_cols, visits, cooldown):
    """Tek drone, en yakin uygun hedef, duvar-farkinda mesafeler (timeout.reference_steps gibi)."""
    m = len(goal_cols)
    need, free_at = [visits] * m, [0.0] * m
    pos, t = None, 0.0
    while True:
        open_ = [j for j in range(m) if need[j] > 0]
        if not open_:
            return t
        ready = [j for j in open_ if free_at[j] <= t + 1e-9]
        if not ready:
            t = min(free_at[j] for j in open_)
            continue
        row = start_row if pos is None else dist[pos]
        j = min(ready, key=lambda k: (row[goal_cols[k]], k))
        d = row[goal_cols[j]]
        if not np.isfinite(d):
            return float("inf")
        t += math.ceil(d / UAV_SPEED)
        pos = j
        need[j] -= 1
        free_at[j] = t + cooldown


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--worlds", type=int, default=30)
    ap.add_argument("--split", default="bench")
    ap.add_argument("--env", default="duvarli_ruzgarsiz", help="duvarli ortam (duvarlar ruzgardan bagimsiz)")
    ap.add_argument("--tour-worlds", type=int, default=10)
    a = ap.parse_args()
    t0 = time.time()
    h1 = {}; h2 = {}; s1 = {}; n = {}
    worst = []
    for k in range(a.worlds):
        w = build_world(a.split, k, 2026)
        grid = Grid(w.walls)
        c = w.center
        src = grid.nearest_free(*c)
        for ground in GROUNDS:
            for thr in THRESHOLDS:
                for u in UAV_COUNTS:
                    R = u * thr if ground == "var" else None
                    g = grid.graph(c, R)
                    dist0 = dijkstra(g, indices=src)
                    layout = w.goal_layout(u, thr, ground == "var")
                    for visit in VISITS:
                        for G in GOAL_COUNTS:
                            cond = Condition(a.env, thr, u, G, visit, ground)
                            goals = layout[:G]
                            cols = [grid.nearest_free(x, y) for x, y in goals]
                            geo = np.array([dist0[cc] for cc in cols])
                            limit, ref = episode_limit(w, cond)
                            key = (ground, visit, thr, u, G)
                            n[key] = n.get(key, 0) + 1
                            unreachable = not np.all(np.isfinite(geo))
                            lb = (math.ceil(np.max(geo) / UAV_SPEED) if not unreachable else math.inf) \
                                + (cond.visits_required - 1) * cond.cooldown
                            if unreachable:
                                h1[key] = h1.get(key, 0) + 1
                            elif lb > limit:
                                h2[key] = h2.get(key, 0) + 1
                            if unreachable or lb > limit:
                                worst.append((k, key, unreachable, lb, limit))
                            if ground == "yok" and k < a.tour_worlds and thr == THRESHOLDS[0] and u == UAV_COUNTS[0]:
                                # yerlesim ground yokken esik/drone'dan bagimsiz: bir kez hesapla
                                D = dijkstra(g, indices=sorted(set(cols)))
                                pos = {cc: i for i, cc in enumerate(sorted(set(cols)))}
                                dist = np.array([[D[pos[ci]][cj] for cj in cols] for ci in cols])
                                tour = nn_tour_steps(dist, geo, list(range(len(cols))), cond.visits_required,
                                                     cond.cooldown)
                                s1.setdefault((visit, G), []).append(tour / limit)
        print(f"dunya {k + 1}/{a.worlds}  ({time.time() - t0:.0f} sn)", flush=True)

    tot = sum(n.values())
    H1, H2 = sum(h1.values()), sum(h2.values())
    md = [f"# Fizibilite testi ({a.split} dünyaları 0–{a.worlds - 1}, duvarlı)", "",
          f"- Kontrol edilen koşul × dünya: {tot:,}",
          f"- **H1 ulaşılamaz hedef** (duvar/ground menzili yüzünden yol yok): {H1:,} (%{100 * H1 / tot:.2f})",
          f"- **H2 süre yetmez** (en uzak hedefe en kısa yol + bekleme > sınır): {H2:,} (%{100 * H2 / tot:.2f})",
          "", "Duvarsız ortamlarda H1/H2 tanım gereği sağlanır.", ""]
    if worst:
        md += ["## İmkânsız bulunan koşullar (ground, ziyaret, eşik, drone, hedef)", "",
               "| Koşul | Dünya sayısı | Neden |", "|---|---|---|"]
        keys = sorted(set(h1) | set(h2))
        for key in keys:
            why = []
            if key in h1:
                why.append(f"ulaşılamaz {h1[key]}")
            if key in h2:
                why.append(f"süre {h2[key]}")
            md.append(f"| {key} | {h1.get(key, 0) + h2.get(key, 0)}/{n[key]} | {', '.join(why)} |")
    md += ["", "## Tek drone duvar-farkında tur / sınır (gösterge, kesin değil)", "",
           "| Ziyaret | Hedef | Ortalama | En kötü | Sınırı aşan dünya |", "|---|---|---|---|---|"]
    for (visit, G), v in sorted(s1.items(), key=lambda x: (x[0][0], x[0][1])):
        v = np.array(v)
        md.append(f"| {visit} | {G} | {v.mean():.2f} | {v.max():.2f} | {(v > 1).sum()}/{len(v)} |")
    md += ["", "Tek drone turu > 1: tek drone sınıra yetişemez; ekip hedefleri bölüşürse yine mümkün olabilir."]
    os.makedirs("sonuclar", exist_ok=True)
    with open("sonuclar/fizibilite.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))
    print(f"\nYazildi: sonuclar/fizibilite.md ({time.time() - t0:.0f} sn)")


if __name__ == "__main__":
    main()
