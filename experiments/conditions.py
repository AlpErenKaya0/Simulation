"""
Kosul izgarasi (karar D2) ve sonuc klasor adlari (karar D15).

Bir kosul = (ortam, esik, drone sayisi, hedef sayisi). Tam izgara
4 ortam x 4 esik x 5 drone x 9 hedef = 720 kosul.

Klasor yapisi:
    <ortam>/esik_<TTT>/drone_<NN>/hedef_<MMM>/
ornek:  duvarli_ruzgarli/esik_200/drone_05/hedef_010/
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass
from typing import Iterable, List, Optional, Sequence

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
THRESHOLDS = (50, 100, 200, 500)
UAV_COUNTS = (2, 3, 5, 10, 20)
GOAL_COUNTS = (1, 3, 5, 10, 20, 40, 50, 70, 100)


@dataclass(frozen=True, order=True)
class Condition:
    env: str
    thr: int
    uavs: int
    goals: int

    def __post_init__(self) -> None:
        if self.env not in ENVS:
            raise ValueError(f"Bilinmeyen ortam: {self.env}")

    @property
    def walls(self) -> bool:
        return ENVS[self.env][0]

    @property
    def zones(self) -> bool:
        return ENVS[self.env][1]

    @property
    def folder(self) -> str:
        return f"{self.env}/esik_{self.thr:03d}/drone_{self.uavs:02d}/hedef_{self.goals:03d}"

    @property
    def key(self) -> str:
        return f"{self.env}|{self.thr}|{self.uavs}|{self.goals}"

    @property
    def label(self) -> str:
        return f"{ENV_LABELS[self.env]}, eşik {self.thr}, {self.uavs} drone, {self.goals} hedef"

    @classmethod
    def from_key(cls, key: str) -> "Condition":
        env, thr, u, g = key.split("|")
        return cls(env, int(thr), int(u), int(g))

    def cost_hint(self) -> float:
        """Goreli hesaplama maliyeti (is siralamasi icin; agir isler once)."""
        return self.uavs * (self.goals + 5) * (1.5 if self.walls else 1.0)


def all_conditions(
    envs: Optional[Sequence[str]] = None,
    thresholds: Optional[Sequence[int]] = None,
    uavs: Optional[Sequence[int]] = None,
    goals: Optional[Sequence[int]] = None,
) -> List[Condition]:
    envs = list(envs or ENVS)
    thresholds = list(thresholds or THRESHOLDS)
    uavs = list(uavs or UAV_COUNTS)
    goals = list(goals or GOAL_COUNTS)
    return [
        Condition(e, int(t), int(u), int(g))
        for e, t, u, g in itertools.product(envs, thresholds, uavs, goals)
    ]


def add_grid_arguments(parser) -> None:
    """argparse'a ortak izgara secenekleri ekler (egitim ve benchmark ayni)."""
    parser.add_argument("--envs", nargs="+", default=list(ENVS), choices=list(ENVS))
    parser.add_argument("--thresholds", nargs="+", type=int, default=list(THRESHOLDS))
    parser.add_argument("--uavs", nargs="+", type=int, default=list(UAV_COUNTS))
    parser.add_argument("--goals", nargs="+", type=int, default=list(GOAL_COUNTS))


def conditions_from_args(args) -> List[Condition]:
    return all_conditions(args.envs, args.thresholds, args.uavs, args.goals)
