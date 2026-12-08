"""
Duz duvarlar (hareket engeli).

Duvar bir dogru parcasidir. Bir drone'un bu adimdaki hareketi bir duvari
keserse (ya da ona degerse) drone duvar boyunca tam hizla kayar
(wall_aware_step):

- Kayma yonu ilk temasta hareketin duvara paralel bileseninin isaretidir.
  Dik carpmada (paralel bilesen ~0) hedefe giden yolu kisa tutan duvar
  ucu secilir; drone durmaz.
- Secilen yon hatirlanir (WallFollow). Drone'dan hedefe giden dogru o
  duvari kestigi surece ayni yonde kaymaya devam eder. Boylece hedefin
  duvar uzerindeki dik izdusumune cekilip orada donma (salinim) olmaz.
- Kayma baska bir duvara takilirsa ters yon denenir; o da tikaliysa
  drone o adim yerinde kalir.

Duvarlar haberlesmeyi etkilemez ve algoritmaya (SimulationContext) hic
verilmez; ajan yalnizca kendi hareketinden etkisini hissedebilir.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

Point = Tuple[float, float]
_EPS = 1e-9


@dataclass(frozen=True)
class Wall:
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True)
class WallConfig:
    enabled: bool = True
    count_min: int = 2
    count_max: int = 4
    length_min: float = 80.0
    length_max: float = 250.0
    clearance: float = 25.0  # drone/hedef/ground'a en az bu kadar uzak
    # Duvarlar birbirini kesmez ve aralarinda en az bu kadar bosluk kalir.
    # Bosluk > 2 * drone hizi oldugunda bir duvar boyunca kayan drone baska
    # bir duvara takilamaz (kayma hep serbest kalir, kose/cep tuzagi olmaz).
    min_wall_gap: float = 25.0
    canvas_width: int = 960
    canvas_height: int = 760
    regenerate_on_start: bool = True

    def validate(self) -> None:
        if self.count_min < 0 or self.count_max < self.count_min:
            raise ValueError("Duvar sayisi araligi gecersiz.")
        if self.length_min <= 0 or self.length_max < self.length_min:
            raise ValueError("Duvar uzunluk araligi gecersiz.")
        if self.clearance < 0:
            raise ValueError("Duvar mesafesi negatif olamaz.")
        if self.min_wall_gap < 0:
            raise ValueError("Duvarlar arasi bosluk negatif olamaz.")
        if self.canvas_width <= 0 or self.canvas_height <= 0:
            raise ValueError("Canvas boyutu pozitif olmali.")


# ---------------------------------------------------------------------- #
# Geometri                                                               #
# ---------------------------------------------------------------------- #

def _orient(a: Point, b: Point, c: Point) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _on_segment(a: Point, b: Point, p: Point) -> bool:
    return (
        min(a[0], b[0]) - _EPS <= p[0] <= max(a[0], b[0]) + _EPS
        and min(a[1], b[1]) - _EPS <= p[1] <= max(a[1], b[1]) + _EPS
    )


def segments_intersect(p1: Point, p2: Point, q1: Point, q2: Point) -> bool:
    """Kapali dogru parcalari kesisiyor ya da degiyor mu."""
    d1 = _orient(q1, q2, p1)
    d2 = _orient(q1, q2, p2)
    d3 = _orient(p1, p2, q1)
    d4 = _orient(p1, p2, q2)
    if ((d1 > _EPS and d2 < -_EPS) or (d1 < -_EPS and d2 > _EPS)) and (
        (d3 > _EPS and d4 < -_EPS) or (d3 < -_EPS and d4 > _EPS)
    ):
        return True
    if abs(d1) <= _EPS and _on_segment(q1, q2, p1):
        return True
    if abs(d2) <= _EPS and _on_segment(q1, q2, p2):
        return True
    if abs(d3) <= _EPS and _on_segment(p1, p2, q1):
        return True
    if abs(d4) <= _EPS and _on_segment(p1, p2, q2):
        return True
    return False


def point_segment_distance(p: Point, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length_sq = dx * dx + dy * dy
    if length_sq <= _EPS:
        return math.hypot(p[0] - a[0], p[1] - a[1])
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length_sq
    t = max(0.0, min(1.0, t))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))


def segment_distance(p1: Point, p2: Point, q1: Point, q2: Point) -> float:
    """Iki dogru parcasi arasindaki en kisa mesafe (kesisiyorsa 0)."""
    if segments_intersect(p1, p2, q1, q2):
        return 0.0
    return min(
        point_segment_distance(p1, q1, q2),
        point_segment_distance(p2, q1, q2),
        point_segment_distance(q1, p1, p2),
        point_segment_distance(q2, p1, p2),
    )


def movement_blocked(walls: Sequence[Wall], start: Point, end: Point) -> bool:
    if start == end:
        return False
    for w in walls:
        if segments_intersect(start, end, (w.x1, w.y1), (w.x2, w.y2)):
            return True
    return False


@dataclass(frozen=True)
class WallFollow:
    """Bir drone'un su an dolastigi duvar ve kayma yonu.
    sign=+1: (x1,y1) -> (x2,y2) yonu, sign=-1: tersi."""

    wall: Wall
    sign: int


def _crosses(wall: Wall, a: Point, b: Point) -> bool:
    return segments_intersect(a, b, (wall.x1, wall.y1), (wall.x2, wall.y2))


def _try_slide(
    walls: Sequence[Wall],
    start: Point,
    wall: Wall,
    signs: Sequence[int],
    step: float,
) -> Optional[Tuple[Point, WallFollow]]:
    wx, wy = wall.x2 - wall.x1, wall.y2 - wall.y1
    length = math.hypot(wx, wy)
    if length <= _EPS or step <= _EPS:
        return None
    ux, uy = wx / length, wy / length
    for sign in signs:
        slide = (start[0] + sign * ux * step, start[1] + sign * uy * step)
        if not movement_blocked(walls, start, slide):
            return slide, WallFollow(wall, sign)
    return None


def _detour_sign(wall: Wall, start: Point, goal: Point) -> int:
    """Hedefe giden yolu (start -> duvar ucu -> goal) kisa tutan yon."""
    via1 = math.hypot(wall.x1 - start[0], wall.y1 - start[1]) + math.hypot(
        goal[0] - wall.x1, goal[1] - wall.y1
    )
    via2 = math.hypot(wall.x2 - start[0], wall.y2 - start[1]) + math.hypot(
        goal[0] - wall.x2, goal[1] - wall.y2
    )
    return 1 if via2 <= via1 else -1


def wall_aware_step(
    walls: Sequence[Wall],
    start: Point,
    end: Point,
    goal: Point,
    follow: Optional[WallFollow] = None,
) -> Tuple[Point, Optional[WallFollow]]:
    """Duvarlar uygulanmis tek adim.

    start -> end: hedefe (goal) dogru nominal tek adim.
    follow: drone'un onceki adimdan kalan duvar dolasma durumu.

    Doner: (yeni konum, yeni follow). follow None ve konum == end ise
    adim duvardan etkilenmemistir (normal hareket uygulanmali).
    """
    if not walls or start == end:
        return end, None
    step = math.hypot(end[0] - start[0], end[1] - start[1])

    # Dolasma surerken: hedefe bakan dogru hala o duvari kesiyorsa ayni
    # yonde kaymaya devam et (bir sonraki adim engellenmese bile; aksi
    # halde drone duvarin ortasina geri doner ve salinir).
    if follow is not None and follow.wall in walls and _crosses(follow.wall, start, goal):
        res = _try_slide(walls, start, follow.wall, (follow.sign, -follow.sign), step)
        if res is not None:
            return res
        return start, follow

    hits = [w for w in walls if _crosses(w, start, end)]
    if not hits:
        return end, None

    mx, my = end[0] - start[0], end[1] - start[1]
    for w in hits:
        wx, wy = w.x2 - w.x1, w.y2 - w.y1
        length = math.hypot(wx, wy)
        if length <= _EPS:
            continue
        along = (mx * wx + my * wy) / length  # hareketin duvara paralel bileseni
        if abs(along) > _EPS * max(step, 1.0):
            first = 1 if along > 0 else -1
        else:
            first = _detour_sign(w, start, goal)  # dik carpma
        res = _try_slide(walls, start, w, (first, -first), step)
        if res is not None:
            return res
    return start, None


def slide_movement(walls: Sequence[Wall], start: Point, end: Point) -> Point:
    """Hafizasiz tek adim (geriye uyumluluk): hedef olarak end alinir."""
    return wall_aware_step(walls, start, end, end)[0]


# ---------------------------------------------------------------------- #
# Uretim                                                                #
# ---------------------------------------------------------------------- #

def generate_walls(
    rng: random.Random,
    config: WallConfig,
    avoid_points: Sequence[Point] = (),
) -> List[Wall]:
    """Canvas icinde, verilen noktalara (drone, hedef, ground) en az
    clearance uzaklikta rastgele duz duvarlar uretir. Duvarlar birbirini
    kesmez; aralarinda en az min_wall_gap bosluk kalir. Yer bulunamayan
    duvar (400 deneme) atlanir."""
    config.validate()
    if not config.enabled:
        return []
    w, h = float(config.canvas_width), float(config.canvas_height)
    count = rng.randint(config.count_min, config.count_max)
    walls: List[Wall] = []
    for _ in range(count):
        for _ in range(400):
            length = rng.uniform(config.length_min, config.length_max)
            angle = rng.uniform(0.0, math.pi)
            cx, cy = rng.uniform(0.0, w), rng.uniform(0.0, h)
            dx, dy = 0.5 * length * math.cos(angle), 0.5 * length * math.sin(angle)
            a = (cx - dx, cy - dy)
            b = (cx + dx, cy + dy)
            if not (0.0 <= a[0] <= w and 0.0 <= b[0] <= w and 0.0 <= a[1] <= h and 0.0 <= b[1] <= h):
                continue
            if any(point_segment_distance(p, a, b) < config.clearance for p in avoid_points):
                continue
            if any(
                segment_distance(a, b, (o.x1, o.y1), (o.x2, o.y2)) < config.min_wall_gap
                for o in walls
            ):
                continue
            walls.append(Wall(a[0], a[1], b[0], b[1]))
            break
    return walls
