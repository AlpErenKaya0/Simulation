"""
Ortak dunya uretimi (egitim ve benchmark icin ayni kod).

Bir dunya yalnizca (ana tohum, bolum, indeks) ile belirlenir ve drone sayisindan,
hedef sayisindan, ortamdan ve esikten (threshold) BAGIMSIZDIR:

    merkez (suru ussu), duvarlar, ruzgar bolgeleri, MAX_GOALS hedef (sirali),
    MAX_UAVS drone icin yerlesim cekilisleri (sirali).

Her kosul bu dunyanin ON EKINI kullanir: 3 drone = ilk 3 drone, 10 hedef = ilk
10 hedef. Ortamlar katmanlari acar/kapatir; duvar ve bolgeler her kosulda ayni.

Drone yerlesimi (karar D4): drone 0 merkezin 0-0.3 x esik yakinina, drone i
(i>0) daha once yerlesmis bir drone'a 0.3-0.9 x esik uzakliga konur. Cekilisler
(ebeveyn, aci, uzaklik carpani) esik biriminde BIR KEZ yapilir ve her esikte
olceklenir; boylece merkez ve zincirin sekli tum esiklerde aynidir. Harita
disina ya da duvara dusen konumda ayni listedeki bir sonraki cekilis denenir
(deterministik). Drone i yalnizca 0..i-1'e bagli oldugu icin on ek ozelligi
korunur ve her on ek bagli bir agdir.

Ground (karar D19): yer istasyonu suru merkezindedir. Hedefler ground'dan
R = GROUND_REACH x drone x esik mesafede olmalidir. Hedef i icin: temel hedef
i bu diskin icindeyse AYNEN kullanilir (ground'suz kosulla ortak); degilse
hedef i'ye ait sirali cekilislerden (disk icinde alan-uniform) uygun olan ilki
alinir. Yerlesim yalnizca (drone, esik) ve onceki hedeflere baglidir; hedef on
eki korunur.

Egitim ("train") ve benchmark ("bench") dunyalari ayri tohum uzaylarindan
gelir (SHA-256 turetimi), birbirleriyle kesismez.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from simulation_core.slow_zones import SlowZone, SlowZoneConfig, generate_slow_zones
from simulation_core.walls import Wall, WallConfig, generate_walls, point_segment_distance

Point = Tuple[float, float]

CANVAS_W = 960
CANVAS_H = 760
BORDER = 40.0
MAX_UAVS = 20
MAX_GOALS = 100
MIN_GOAL_SEP = 50.0
GOAL_CENTER_SEP = 30.0
FIRST_UAV_FACTOR = (0.0, 0.3)
UAV_LINK_FACTOR = (0.3, 0.9)
UAV_MIN_SEP = 8.0
DRAWS_PER_UAV = 64
DRAWS_PER_GOAL = 64
GROUND_REACH = 0.8        # experiments.conditions.GROUND_REACH ile ayni (testte denetlenir)
SPLITS = ("train", "bench", "val")   # val: dogrulama (D40); model secimi bench ile yapilmaz

WALL_CONFIG = WallConfig(
    enabled=True, count_min=2, count_max=4, length_min=80.0, length_max=250.0,
    clearance=25.0, min_wall_gap=25.0, canvas_width=CANVAS_W, canvas_height=CANVAS_H,
    regenerate_on_start=False,
)
ZONE_CONFIG = SlowZoneConfig(
    enabled=True, count_min=2, count_max=4, radius_min=60.0, radius_max=140.0,
    speed_factor=0.5, canvas_width=CANVAS_W, canvas_height=CANVAS_H,
    regenerate_on_start=False,
)


def derive_seed(master_seed: int, split: str, index: int) -> int:
    """(ana tohum, bolum, indeks) -> 63 bitlik tohum. Bolumler kesismez."""
    if split not in SPLITS:
        raise ValueError(f"Bilinmeyen bolum: {split}")
    h = hashlib.sha256(f"uav-world|{int(master_seed)}|{split}|{int(index)}".encode()).digest()
    return int.from_bytes(h[:8], "big") >> 1


def _hash(payload) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


def _inside(x: float, y: float) -> bool:
    return BORDER <= x <= CANVAS_W - BORDER and BORDER <= y <= CANVAS_H - BORDER


@dataclass(frozen=True)
class WorldSpec:
    split: str
    index: int
    master_seed: int
    seed: int
    center: Point
    walls: Tuple[Wall, ...]
    zones: Tuple[SlowZone, ...]
    goals: Tuple[Point, ...]
    # drone i icin cekilisler: (ebeveyn secici u in [0,1), aci, uzaklik carpani)
    uav_draws: Tuple[Tuple[Tuple[float, float, float], ...], ...]
    # ground modunda hedef i icin cekilisler: (u in [0.01,1), aci); r = R*sqrt(u)
    goal_draws: Tuple[Tuple[Tuple[float, float], ...], ...] = ()
    # D44: mesafe mufredati. Ground'lu hedef menzili bu carpanla kuculur (yalnizca EGITIMDE,
    # with_reach_scale ile); 1.0 = D19'daki tam menzil. Dogrulama ve bench her zaman 1.0.
    reach_scale: float = 1.0
    _layouts: Dict = field(default_factory=dict, compare=False, repr=False)

    # ------------------------------------------------------------------ #
    @property
    def fingerprint(self) -> str:
        """Dunyanin esikten bagimsiz tum icerigi (SHA-256, ilk 16 hex)."""
        fp = self._layouts.get("fp")
        if fp is None:
            fp = _hash({
                "c": self.center,
                "w": [(w.x1, w.y1, w.x2, w.y2) for w in self.walls],
                "z": [(z.x, z.y, z.radius) for z in self.zones],
                "g": self.goals,
                "d": self.uav_draws,
                "gd": self.goal_draws,
            })
            self._layouts["fp"] = fp
        return fp

    def layout_fingerprint(self, thr: float, uavs: Optional[int] = None) -> str:
        if uavs is None:
            return _hash({"w": self.fingerprint, "thr": float(thr), "u": self.uav_layout(thr)})
        return _hash({"w": self.fingerprint, "thr": float(thr), "n": int(uavs),
                      "u": self.uav_positions(uavs, thr)})

    def uav_positions(self, uavs: int, thr: float) -> Tuple[Point, ...]:
        """D26: kosulun drone konumlari. Zincirin ilk `uavs` halkasi (uav_layout on eki)
        AGIRLIK MERKEZI dunyanin merkezine gelecek sekilde kaydirilir; boylece drone
        sayisi degisse de suru ayni noktada toplanir (2 drone ile 3 drone'un agirlik
        merkezi aynidir). Zincirin sekli ve drone'lar arasi mesafeler degismez.
        Kaydirilmis konum haritadan tasar, duvara girer ya da merkezdeki (ground)
        noktaya hicbir drone 0,9 x esikten yakin kalmazsa, ideal kaydirmanin cevresinde
        5 px'lik halkalarla en yakin gecerli kaydirma aranir (deterministik); o da yoksa
        kaydirma kisaltilir (alfa 0,9 ... 0; alfa 0 = kaydirilmamis gecerli yerlesim).
        Ground'suz kosullar da ayni konumlari kullanir (ground var/yok karsilastirilabilir)."""
        key = ("p", int(uavs), float(thr))
        cached = self._layouts.get(key)
        if cached is not None:
            return cached
        base = self.uav_layout(thr)[: int(uavs)]
        cx = sum(p[0] for p in base) / len(base)
        cy = sum(p[1] for p in base) / len(base)
        dx, dy = self.center[0] - cx, self.center[1] - cy
        def valid(pts) -> bool:
            return (all(_inside(x, y) and self.wall_free(x, y) for x, y in pts)
                    and min(math.hypot(x - self.center[0], y - self.center[1]) for x, y in pts)
                    <= 0.9 * float(thr))

        out = base
        # 1) ideal kaydirmanin cevresinde (5 px adimli halkalar, 24 yon) en yakin gecerli
        # 2) bulunamazsa kaydirmayi kisalt (alfa 0,9 ... 0)
        cands = [(dx, dy)]
        for r in range(5, 205, 5):
            for k in range(24):
                ang = 2.0 * math.pi * k / 24.0
                cands.append((dx + r * math.cos(ang), dy + r * math.sin(ang)))
        cands += [(a / 10.0 * dx, a / 10.0 * dy) for a in range(9, -1, -1)]
        for ox, oy in cands:
            pts = tuple((round(x + ox, 3), round(y + oy, 3)) for x, y in base)
            if valid(pts):
                out = pts
                break
        self._layouts[key] = out
        return out

    def goal_fingerprint(self, uavs: int, thr: float, ground: bool) -> str:
        """Kosulda kullanilan hedef yerlesiminin (MAX_GOALS, on ek) ozeti."""
        return _hash({"w": self.fingerprint, "g": self.goal_layout(uavs, thr, ground)})

    def ground_reach(self, uavs: int, thr: float) -> float:
        return GROUND_REACH * float(uavs) * float(thr) * float(self.reach_scale)

    def with_reach_scale(self, scale: float) -> "WorldSpec":
        from dataclasses import replace
        return replace(self, reach_scale=float(scale), _layouts={})

    def goal_layout(self, uavs: int, thr: float, ground: bool) -> Tuple[Point, ...]:
        """Kosulun MAX_GOALS hedefi. Ground yoksa temel hedefler; varsa D19."""
        if not ground:
            return self.goals
        key = ("g", int(uavs), float(thr))
        cached = self._layouts.get(key)
        if cached is not None:
            return cached
        R = self.ground_reach(uavs, thr)
        cx, cy = self.center
        # disk tum haritayi kapsiyorsa cekilisler harita kosesine kadar olceklenir
        r_max = max(math.hypot(x - cx, y - cy) for x in (BORDER, CANVAS_W - BORDER)
                    for y in (BORDER, CANVAS_H - BORDER))
        r_eff = min(R, r_max)
        sep = MIN_GOAL_SEP * min(1.0, r_eff / 400.0)
        min_c = min(GOAL_CENTER_SEP, 0.1 * r_eff)
        placed: List[Point] = []

        def ok(x: float, y: float, check_sep: bool = True) -> bool:
            return (
                _inside(x, y)
                and self.wall_free(x, y)
                and math.hypot(x - cx, y - cy) <= R + 1e-9
                and math.hypot(x - cx, y - cy) >= min_c
                and (not check_sep or all(math.hypot(x - px, y - py) >= sep for px, py in placed))
            )

        for i in range(MAX_GOALS):
            bx, by = self.goals[i]
            point: Optional[Point] = (bx, by) if ok(bx, by) else None
            if point is None:
                for check_sep in (True, False):
                    for u, ang in self.goal_draws[i]:
                        r = r_eff * math.sqrt(u)
                        x = round(cx + r * math.cos(ang), 3)
                        y = round(cy + r * math.sin(ang), 3)
                        if ok(x, y, check_sep):
                            point = (x, y)
                            break
                    if point is not None:
                        break
            if point is None:
                point = self._goal_fallback(i, R, r_eff)
            placed.append(point)
        layout = tuple(placed)
        self._layouts[key] = layout
        return layout

    def _goal_fallback(self, i: int, R: float, r_eff: float) -> Point:
        """Cekilislerin hicbiri uygun degilse: deterministik halka taramasi
        (duvar mesafesi en buyuk aday)."""
        cx, cy = self.center
        best, best_d = None, -1.0
        for rf in (0.9, 0.7, 0.5, 0.3):
            for k in range(72):
                ang = 2.0 * math.pi * (k + 0.5 * i) / 72.0
                x = round(cx + rf * r_eff * math.cos(ang), 3)
                y = round(cy + rf * r_eff * math.sin(ang), 3)
                if not _inside(x, y) or math.hypot(x - cx, y - cy) > R:
                    continue
                d = min((point_segment_distance((x, y), (w.x1, w.y1), (w.x2, w.y2)) for w in self.walls),
                        default=1e9)
                if d > best_d:
                    best, best_d = (x, y), d
        if best is None:
            raise RuntimeError(f"Dunya {self.split}/{self.index}: ground hedefi {i + 1} yerlestirilemedi")
        return best

    def wall_free(self, x: float, y: float) -> bool:
        clear = WALL_CONFIG.clearance
        return all(
            point_segment_distance((x, y), (w.x1, w.y1), (w.x2, w.y2)) >= clear
            for w in self.walls
        )

    def uav_layout(self, thr: float) -> Tuple[Point, ...]:
        """Esige gore olceklenmis MAX_UAVS drone konumu (sirali, on ek bagli)."""
        thr = float(thr)
        cached = self._layouts.get(thr)
        if cached is not None:
            return cached
        placed: List[Point] = []

        def ok(x: float, y: float) -> bool:
            return (
                _inside(x, y)
                and self.wall_free(x, y)
                and all(math.hypot(x - px, y - py) >= UAV_MIN_SEP for px, py in placed)
            )

        for i in range(MAX_UAVS):
            point: Optional[Point] = None
            for u, ang, rf in self.uav_draws[i]:
                if i == 0:
                    ax, ay = self.center
                    r = rf * thr
                else:
                    ax, ay = placed[int(u * i)]
                    r = rf * thr
                x = round(ax + r * math.cos(ang), 3)
                y = round(ay + r * math.sin(ang), 3)
                if ok(x, y):
                    point = (x, y)
                    break
            if point is None:
                point = self._fallback(i, thr, placed, ok)
            placed.append(point)
        layout = tuple(placed)
        self._layouts[thr] = layout
        return layout

    def _fallback(self, i: int, thr: float, placed: List[Point], ok) -> Point:
        """Hicbir cekilis uygun degilse: deterministik halka taramasi."""
        anchors = [self.center] if i == 0 else placed
        factors = (0.15, 0.05) if i == 0 else (0.85, 0.6, 0.35)
        for ax, ay in anchors:
            for rf in factors:
                for k in range(72):
                    ang = 2.0 * math.pi * k / 72.0
                    x = round(ax + rf * thr * math.cos(ang), 3)
                    y = round(ay + rf * thr * math.sin(ang), 3)
                    if ok(x, y):
                        return (x, y)
        raise RuntimeError(
            f"Dunya {self.split}/{self.index}: drone {i + 1} esik {thr} icin yerlestirilemedi"
        )


def build_world(split: str, index: int, master_seed: int = 2026) -> WorldSpec:
    seed = derive_seed(master_seed, split, index)
    # Her katmanin kendi rastgele akisi: biri degisse digerleri degismez.
    r_center = random.Random(f"{seed}|center")
    r_wall = random.Random(f"{seed}|walls")
    r_zone = random.Random(f"{seed}|zones")
    r_uav = random.Random(f"{seed}|uavs")
    r_goal = random.Random(f"{seed}|goals")
    r_ggoal = random.Random(f"{seed}|ground_goals")

    center = (
        float(round(r_center.uniform(0.25 * CANVAS_W, 0.75 * CANVAS_W))),
        float(round(r_center.uniform(0.25 * CANVAS_H, 0.75 * CANVAS_H))),
    )
    walls = tuple(generate_walls(r_wall, WALL_CONFIG, [center]))
    zones = tuple(generate_slow_zones(r_zone, ZONE_CONFIG))

    draws = []
    for i in range(MAX_UAVS):
        lo, hi = FIRST_UAV_FACTOR if i == 0 else UAV_LINK_FACTOR
        draws.append(tuple(
            (r_uav.random(), r_uav.uniform(0.0, 2.0 * math.pi), r_uav.uniform(lo, hi))
            for _ in range(DRAWS_PER_UAV)
        ))

    clear = WALL_CONFIG.clearance

    def wall_free(x: float, y: float) -> bool:
        return all(point_segment_distance((x, y), (w.x1, w.y1), (w.x2, w.y2)) >= clear for w in walls)

    goals: List[Point] = []
    sep = MIN_GOAL_SEP
    while len(goals) < MAX_GOALS:
        placed = False
        for _ in range(4000):
            x = float(round(r_goal.uniform(BORDER, CANVAS_W - BORDER)))
            y = float(round(r_goal.uniform(BORDER, CANVAS_H - BORDER)))
            if (
                wall_free(x, y)
                and math.hypot(x - center[0], y - center[1]) >= GOAL_CENTER_SEP
                and all(math.hypot(x - gx, y - gy) >= sep for gx, gy in goals)
            ):
                goals.append((x, y))
                placed = True
                break
        if not placed:
            sep *= 0.8  # yalnizca sonraki hedefleri etkiler; on ekler korunur

    goal_draws = tuple(
        tuple((r_ggoal.uniform(0.01, 1.0), r_ggoal.uniform(0.0, 2.0 * math.pi)) for _ in range(DRAWS_PER_GOAL))
        for _ in range(MAX_GOALS)
    )

    return WorldSpec(
        split=split, index=int(index), master_seed=int(master_seed), seed=seed,
        center=center, walls=walls, zones=zones, goals=tuple(goals),
        uav_draws=tuple(draws), goal_draws=goal_draws,
    )


def load_into_engine(engine, world: WorldSpec, *, uavs: int, goals: int, thr: float,
                     walls: bool, zones: bool, ground: bool = False) -> None:
    """Dunyanin kosula dusen on ekini motora yukler (ground istenirse merkezde)."""
    if not (1 <= uavs <= MAX_UAVS and 1 <= goals <= MAX_GOALS):
        raise ValueError("drone/hedef sayisi dunya sinirlari disinda")
    engine.stop_simulation()
    env = engine.environment
    env.reset()
    engine.comm_thr = float(thr)
    if ground:
        engine.generate_ground(world.center[0], world.center[1])
    for x, y in world.uav_positions(uavs, thr):
        engine.add_uav(x, y)
    for x, y in world.goal_layout(uavs, thr, ground)[:goals]:
        engine.add_goal(x, y)
    engine.set_wall_config(WALL_CONFIG if walls else None)
    engine.set_slow_zone_config(ZONE_CONFIG if zones else None)
    engine.walls = list(world.walls) if walls else []
    engine.slow_zones = list(world.zones) if zones else []
