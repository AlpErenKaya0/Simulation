"""
Kosul izgarasi (kararlar D2, D18, D19) ve sonuc klasor adlari (karar D15).

Bir kosul = (ortam, ziyaret modu, ground, esik, drone sayisi, hedef sayisi).
Tam izgara 4 ortam x 2 ziyaret x 2 ground x 4 esik x 5 drone x 9 hedef = 2880 kosul.

Ziyaret modu (D18):
    tek   : her hedef bir kez ziyaret edilir (basari = hepsi bir kez).
    coklu : her hedef REVISIT_VISITS kez ziyaret edilmelidir; ziyaretten sonra
            hedef REVISIT_COOLDOWN adim "ziyaret edildi" kalir, sonra yeniden
            serbest olur. Basari = tum hedefler gereken sayida ziyaret edildi.
Ground (D19):
    yok : yalnizca drone'lar; ag = drone'lar arasi baglanti.
    var : suru merkezinde sabit bir yer istasyonu; ag = drone'lar + ground.
          Hedefler ground'dan drone'larin ulasabilecegi mesafeye
          (GROUND_REACH x drone sayisi x esik) yerlestirilir.

Klasor yapisi:
    <ortam>/ziyaret_<tek|coklu>/ground_<yok|var>/esik_<TTT>/drone_<NN>/hedef_<MMM>/
ornek:  duvarli_ruzgarli/ziyaret_coklu/ground_var/esik_200/drone_05/hedef_010/
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import List, Optional, Sequence

# ortam anahtari -> (duvar, ruzgar)
ENVS = {
    "duvarsiz_ruzgarsiz": (False, False),
    "duvarli_ruzgarsiz": (True, False),
    "duvarsiz_ruzgarli": (False, True),
    "duvarli_ruzgarli": (True, True),
}
ENV_LABELS = {
    "duvarsiz_ruzgarsiz": "Duvarsız, rüzgârsız",
    "duvarli_ruzgarsiz": "Duvarlı, rüzgârsız",
    "duvarsiz_ruzgarli": "Duvarsız, rüzgârlı",
    "duvarli_ruzgarli": "Duvarlı, rüzgârlı",
}
VISITS = ("tek", "coklu")
VISIT_LABELS = {"tek": "Tek ziyaret", "coklu": "Çoklu ziyaret"}
GROUNDS = ("yok", "var")
GROUND_LABELS = {"yok": "Ground yok", "var": "Ground var"}
THRESHOLDS = (50, 100, 200, 500)
# D26 (10 Aralik 2026): izgara 3 gunde bir tohum bitecek sekilde kucultuldu
# (20 drone ve 40+ hedef cikarildi). 4 x 2 x 2 x 4 x 4 x 5 = 1280 kosul.
UAV_COUNTS = (2, 3, 5, 10)
GOAL_COUNTS = (1, 3, 5, 10, 20)

# Coklu ziyaret (D18)
REVISIT_VISITS = 3          # her hedef kac kez ziyaret edilmeli
REVISIT_COOLDOWN = 100      # ziyaretten sonra hedefin yeniden serbest kalmasi icin adim
# Ground (D19): hedefler ground'dan en fazla GROUND_REACH * drone * esik uzakta.
# 0.8 = Slave'in liderini takip mesafesi kurali; zincirin guvenli uzunlugu.
GROUND_REACH = 0.8


@dataclass(frozen=True, order=True)
class Condition:
    env: str
    thr: int
    uavs: int
    goals: int
    visit: str = "tek"
    ground: str = "yok"

    def __post_init__(self) -> None:
        if self.env not in ENVS:
            raise ValueError(f"Bilinmeyen ortam: {self.env}")
        if self.visit not in VISITS:
            raise ValueError(f"Bilinmeyen ziyaret modu: {self.visit}")
        if self.ground not in GROUNDS:
            raise ValueError(f"Bilinmeyen ground secenegi: {self.ground}")

    @property
    def walls(self) -> bool:
        return ENVS[self.env][0]

    @property
    def zones(self) -> bool:
        return ENVS[self.env][1]

    @property
    def has_ground(self) -> bool:
        return self.ground == "var"

    @property
    def revisit(self) -> bool:
        return self.visit == "coklu"

    @property
    def visits_required(self) -> int:
        """Hedef basina gereken ziyaret sayisi."""
        return REVISIT_VISITS if self.revisit else 1

    @property
    def cooldown(self) -> int:
        return REVISIT_COOLDOWN if self.revisit else 0

    @property
    def folder(self) -> str:
        return (f"{self.env}/ziyaret_{self.visit}/ground_{self.ground}/"
                f"esik_{self.thr:03d}/drone_{self.uavs:02d}/hedef_{self.goals:03d}")

    @property
    def key(self) -> str:
        return f"{self.env}|{self.visit}|{self.ground}|{self.thr}|{self.uavs}|{self.goals}"

    @property
    def label(self) -> str:
        return (f"{ENV_LABELS[self.env]}, {VISIT_LABELS[self.visit].lower()}, "
                f"{GROUND_LABELS[self.ground].lower()}, eşik {self.thr}, {self.uavs} drone, {self.goals} hedef")

    @classmethod
    def from_key(cls, key: str) -> "Condition":
        env, visit, ground, thr, u, g = key.split("|")
        return cls(env, int(thr), int(u), int(g), visit, ground)

    @classmethod
    def from_folder(cls, folder: str) -> "Condition":
        """'<ortam>/ziyaret_x/ground_y/esik_T/drone_N/hedef_M' -> Condition."""
        p = folder.strip("/").split("/")
        return cls(p[0], int(p[3][5:]), int(p[4][6:]), int(p[5][6:]), p[1][8:], p[2][7:])

    def cost_hint(self) -> float:
        """Goreli hesaplama maliyeti (is siralamasi icin; agir isler once)."""
        return (self.uavs * (self.goals + 5) * (1.5 if self.walls else 1.0)
                * self.visits_required)


def all_conditions(
    envs: Optional[Sequence[str]] = None,
    thresholds: Optional[Sequence[int]] = None,
    uavs: Optional[Sequence[int]] = None,
    goals: Optional[Sequence[int]] = None,
    visits: Optional[Sequence[str]] = None,
    grounds: Optional[Sequence[str]] = None,
) -> List[Condition]:
    envs = list(envs or ENVS)
    visits = list(visits or VISITS)
    grounds = list(grounds or GROUNDS)
    thresholds = list(thresholds or THRESHOLDS)
    uavs = list(uavs or UAV_COUNTS)
    goals = list(goals or GOAL_COUNTS)
    return [
        Condition(e, int(t), int(u), int(g), v, gr)
        for e, v, gr, t, u, g in itertools.product(envs, visits, grounds, thresholds, uavs, goals)
    ]


def add_grid_arguments(parser) -> None:
    """argparse'a ortak izgara secenekleri ekler (egitim ve benchmark ayni)."""
    parser.add_argument("--envs", nargs="+", default=list(ENVS), choices=list(ENVS))
    parser.add_argument("--visits", nargs="+", default=list(VISITS), choices=list(VISITS))
    parser.add_argument("--grounds", nargs="+", default=list(GROUNDS), choices=list(GROUNDS))
    parser.add_argument("--thresholds", nargs="+", type=int, default=list(THRESHOLDS))
    parser.add_argument("--uavs", nargs="+", type=int, default=list(UAV_COUNTS))
    parser.add_argument("--goals", nargs="+", type=int, default=list(GOAL_COUNTS))


def conditions_from_args(args) -> List[Condition]:
    return all_conditions(args.envs, args.thresholds, args.uavs, args.goals,
                          getattr(args, "visits", None), getattr(args, "grounds", None))
