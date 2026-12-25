"""Core simulation engine for heterogeneous UAV networks.

This module provides the main SimulationEngine class that orchestrates
simulation execution, manages entities (UAVs, goals, ground stations),
and executes routing algorithms.

Classes:
    SimulationEngine: Main simulation engine coordinating all simulation aspects.

Example:
    >>> from simulation_core import SimulationEngine
    >>> engine = SimulationEngine()
    >>> engine.add_goal(500, 500)
    >>> engine.generate_ground(0, 0)
    >>> # Add UAVs and step through simulation
    >>> engine.step()
"""

from __future__ import annotations

import random
import time
from typing import Callable, Dict, List, Optional, Type

from simulation_app.domain.goal import Goal
from simulation_app.domain.ground import Ground
from simulation_app.domain.uav import UAV
from simulation_app.support.distance import Distance
from simulation_core.algorithm_api import (
    AlgorithmPlan,
    GoalAssignment,
    GoalView,
    GroundView,
    Position,
    RelayAssignment,
    SimulationAlgorithm,
    SimulationContext,
    SlaveAssignment,
    UavView,
)
from simulation_core.config import SimulationConfig
from simulation_core.environment import SimulationEnvironment
from simulation_core.registry import AlgorithmRegistry
from simulation_core.slow_zones import (
    SlowZone,
    SlowZoneConfig,
    generate_slow_zones,
    speed_factor_at,
)
from simulation_core.walls import (
    Wall,
    WallConfig,
    WallFollow,
    generate_walls,
    wall_aware_step,
)

# D30 (17 Aralik 2026): suru hizi kurali. False -> eski (v2) fizik: her drone yalnizca
# kendi bulundugu bolgeye gore yavaslar (ana_s0/s1/s2 bu fizikle egitildi).
FORMATION_SPEED = True


class SimulationEngine:
    def __init__(self, comm_thr: float = 200, algorithm_name: Optional[str] = None):
        self.environment = SimulationEnvironment(comm_thr=comm_thr)
        self.algorithm_registry = AlgorithmRegistry()
        self.algorithm = self.algorithm_registry.create(
            algorithm_name or self.algorithm_registry.default_name()
        )
        self.config_provider: Callable[[], SimulationConfig] = lambda: SimulationConfig()
        self.simulation_running = False
        self.start_time: Optional[float] = None
        self.uav_types: Dict[str, Type[UAV]] = {"UAV": UAV}
        # Yavaslatma bolgeleri: algoritmaya verilmez, yalnizca hareketi etkiler.
        self.slow_zone_config: Optional[SlowZoneConfig] = None
        self.slow_zones: List[SlowZone] = []
        # Duvarlar: algoritmaya verilmez, yalnizca hareketi engeller.
        self.wall_config: Optional[WallConfig] = None
        self.walls: List[Wall] = []
        # Drone basina duvar dolasma durumu: uav_no -> (gorev anahtari, WallFollow).
        # Gorev (rol/hedef/lider) degisince hafiza silinir; drone hapsedilmez.
        self._wall_follow: Dict[int, tuple] = {}
        # Olcum: drone basina duvar temasi / takilma sayaclari (bolum basinda sifirlanir).
        self.wall_hits: Dict[int, int] = {}
        self.wall_stalls: Dict[int, int] = {}
        self.last_plan_changes: set = set()
        # Adim sayaci (config.clock == "step" iken simulasyon zamani budur).
        self.sim_step = 0

    @property
    def goals(self) -> List[Goal]:
        return self.environment.goals

    @goals.setter
    def goals(self, value: List[Goal]) -> None:
        self.environment.goals = value

    @property
    def uavs(self) -> List[UAV]:
        return self.environment.uavs

    @uavs.setter
    def uavs(self, value: List[UAV]) -> None:
        self.environment.uavs = value

    @property
    def ground(self) -> Optional[Ground]:
        return self.environment.ground

    @ground.setter
    def ground(self, value: Optional[Ground]) -> None:
        self.environment.ground = value

    @property
    def comm_thr(self) -> float:
        return self.environment.comm_thr

    @comm_thr.setter
    def comm_thr(self, value: float) -> None:
        self.environment.set_comm_thr(value)

    def register_uav_type(self, uav_cls: Type[UAV]) -> None:
        self.uav_types[uav_cls.__name__] = uav_cls

    def set_config_provider(self, provider: Callable[[], SimulationConfig]) -> None:
        self.config_provider = provider

    def get_runtime_config(self) -> SimulationConfig:
        config = self.config_provider()
        if isinstance(config, dict):
            config = SimulationConfig(**config)
        if not isinstance(config, SimulationConfig):
            raise TypeError("Config provider must return SimulationConfig or dict.")
        config.validate()
        return config

    def get_algorithm_metadata(self):
        return self.algorithm_registry.metadata()

    def set_algorithm(self, algorithm_name: str) -> None:
        self.algorithm = self.algorithm_registry.create(algorithm_name)
        self.algorithm.reset()

    def get_current_algorithm_name(self) -> str:
        return self.algorithm.name

    # ------------------------------------------------------------------ #
    # Yavaslatma bolgeleri                                               #
    # ------------------------------------------------------------------ #

    def set_slow_zone_config(self, config: Optional[SlowZoneConfig]) -> None:
        if config is not None:
            config.validate()
        self.slow_zone_config = config
        if config is None or not config.enabled:
            self.slow_zones = []

    def generate_slow_zones(self, seed: Optional[int] = None) -> List[SlowZone]:
        config = self.slow_zone_config
        if config is None or not config.enabled:
            self.slow_zones = []
        else:
            rng = random.Random(seed) if seed is not None else random.Random()
            self.slow_zones = generate_slow_zones(rng, config)
        return self.slow_zones

    def clear_slow_zones(self) -> None:
        self.slow_zones = []

    def _speed_factor(self, uav: UAV) -> float:
        config = self.slow_zone_config
        if config is None or not config.enabled or not self.slow_zones:
            return 1.0
        return speed_factor_at(self.slow_zones, uav.pos.x, uav.pos.y, config.speed_factor)

    def _formation_factors(self) -> Dict[int, float]:
        """D30 (suru hizi): bir drone, (dolayli) takipcilerinden en yavasindan hizli
        gidemez. Takipci yavas bolgedeyse lideri de yavaslar; boylece takipcinin
        0.8 x esik tamponu bolgeden cikarken erimez (eskiden ~8 adimda kopuyordu).
        Doner: id(uav) -> hiz carpani."""
        base = {id(u): self._speed_factor(u) for u in self.environment.uavs}
        fac = dict(base)
        if not FORMATION_SPEED:
            return fac
        for u in self.environment.uavs:
            x, hops = u, 0
            while x.state in ("Slave", "Relay") and getattr(x, "my_leader", None) is not None and hops < 64:
                x = x.my_leader
                hops += 1
                if id(x) in fac:
                    fac[id(x)] = min(fac[id(x)], base[id(u)])
        return fac

    # ------------------------------------------------------------------ #
    # Duvarlar                                                           #
    # ------------------------------------------------------------------ #

    def set_wall_config(self, config: Optional[WallConfig]) -> None:
        if config is not None:
            config.validate()
        self.wall_config = config
        self._wall_follow = {}
        if config is None or not config.enabled:
            self.walls = []

    def generate_walls(self, seed: Optional[int] = None) -> List[Wall]:
        """Mevcut drone, hedef ve ground'dan uzak duvarlar uretir.
        Sahne (drone/hedef) olusturulduktan SONRA cagrilmali."""
        config = self.wall_config
        self._wall_follow = {}
        if config is None or not config.enabled:
            self.walls = []
            return self.walls
        avoid = [(u.pos.x, u.pos.y) for u in self.environment.uavs]
        avoid += [(g.pos.x, g.pos.y) for g in self.environment.goals]
        if self.environment.ground is not None:
            avoid.append((self.environment.ground.pos.x, self.environment.ground.pos.y))
        rng = random.Random(seed) if seed is not None else random.Random()
        self.walls = generate_walls(rng, config, avoid)
        return self.walls

    def clear_walls(self) -> None:
        self.walls = []
        self._wall_follow = {}

    @staticmethod
    def _task_key(uav: UAV) -> tuple:
        """Drone'un o anki gorevi: rol + hedef + lider. Kayma hafizasi buna baglidir."""
        return (
            uav.state,
            uav.target.goal_no if uav.target is not None else None,
            uav.my_leader.uav_no if uav.my_leader is not None else None,
        )

    def _step(self, uav: UAV, target_pos, move: Callable[[], None]) -> None:
        """Drone'u target_pos'a dogru bir adim ilerletir. Adim bir duvari
        keserse (ya da drone ayni gorevle bir duvari dolasiyorsa) normal hareket
        (move) yerine duvar boyunca tam hizla kayar; dik carpmada da kayar.
        Hicbir yone kayamiyorsa yerinde kalir (bkz. walls.wall_aware_step).

        Kayma hafizasi yalnizca AYNI gorev surerken kullanilir. Drone'un rolu,
        hedefi ya da lideri degisirse hafiza silinir: yeni yol aciksa drone
        dogrudan gider, duvar onu karsi tarafa gecene kadar tutmaz."""
        if self.walls:
            start = (uav.pos.x, uav.pos.y)
            nxt = uav.get_next_position(target_pos)
            end = (nxt.x, nxt.y)
            goal = (float(target_pos.x), float(target_pos.y))
            key = self._task_key(uav)
            entry = self._wall_follow.pop(uav.uav_no, None)
            follow = entry[1] if entry is not None and entry[0] == key else None
            point, follow = wall_aware_step(self.walls, start, end, goal, follow)
            if follow is not None:
                self._wall_follow[uav.uav_no] = (key, follow)
            if follow is not None or point != end:
                self._on_wall_contact(uav, stalled=point == start)
                uav.pos = type(uav.pos)(point[0], point[1])
                return
        move()

    def _peek_step(self, uav: UAV, target_pos):
        """_step'in bu adimda drone'u goturecegi nokta; yan etkisiz (veto icin)."""
        nxt = uav.get_next_position(target_pos)
        if not self.walls:
            return nxt
        start = (uav.pos.x, uav.pos.y)
        key = self._task_key(uav)
        entry = self._wall_follow.get(uav.uav_no)
        follow = entry[1] if entry is not None and entry[0] == key else None
        point, _ = wall_aware_step(self.walls, start, (nxt.x, nxt.y),
                                   (float(target_pos.x), float(target_pos.y)), follow)
        return type(uav.pos)(point[0], point[1])

    def _on_wall_contact(self, uav: UAV, stalled: bool) -> None:
        """Duvar hareketi etkilediginde cagrilir (drone basina olcum)."""
        self.wall_hits[uav.uav_no] = self.wall_hits.get(uav.uav_no, 0) + 1
        if stalled:
            self.wall_stalls[uav.uav_no] = self.wall_stalls.get(uav.uav_no, 0) + 1

    # ------------------------------------------------------------------ #

    def add_goal(self, x: int, y: int) -> Goal:
        return self.environment.add_goal(x, y)

    def generate_ground(self, x: int, y: int) -> Ground:
        return self.environment.generate_ground(x, y)

    def generate_goals(self, goal_count: int, canvas_width: int, canvas_height: int):
        return self.environment.generate_goals(goal_count, canvas_width, canvas_height)

    def generate_uavs(self, uav_count: int, canvas_width: int, canvas_height: int):
        return self.environment.generate_uavs(uav_count, canvas_width, canvas_height)

    def add_uav(self, x: int, y: int, uav_cls: Type[UAV] = UAV, **kwargs) -> UAV:
        return self.environment.add_uav(x, y, uav_cls=uav_cls, **kwargs)

    def add_existing_uav(self, uav: UAV) -> UAV:
        return self.environment.add_existing_uav(uav)

    def reset_simulation(self) -> None:
        self.stop_simulation()
        self.environment.reset()
        self.start_time = None
        self.slow_zones = []
        self.walls = []
        self._wall_follow = {}
        self.algorithm.reset()

    def start_simulation(self) -> None:
        config = self.get_runtime_config()
        self._apply_runtime_config(config)
        if (
            self.slow_zone_config is not None
            and self.slow_zone_config.enabled
            and self.slow_zone_config.regenerate_on_start
        ):
            self.generate_slow_zones()
        if (
            self.wall_config is not None
            and self.wall_config.enabled
            and self.wall_config.regenerate_on_start
        ):
            self.generate_walls()
        self._wall_follow = {}
        self.wall_hits = {}
        self.wall_stalls = {}
        self.sim_step = 0
        for goal in self.environment.goals:
            goal.visit_count = 0
        self.simulation_running = True
        self.start_time = time.time()
        self.algorithm.reset()

    def stop_simulation(self) -> None:
        self.simulation_running = False

    def move_uavs(self) -> Optional[str]:
        if not self.simulation_running:
            return None

        config = self.get_runtime_config()
        self._apply_runtime_config(config)
        step_clock = config.clock == "step"
        current_time = float(self.sim_step) if step_clock else time.time()
        self.sim_step += 1

        if config.target_eval_mode == "revisit" and self.start_time is not None:
            # Adim saatinde bolum suresini cagiran taraf (deney kosucusu) belirler.
            if not step_clock and current_time - self.start_time >= config.simulation_time:
                self.stop_simulation()
                return "time_elapsed"
            self._update_goal_states(current_time, config)

        context = self._build_context(current_time, config)
        plan = self.algorithm.build_plan(context)
        self._apply_plan(plan)
        self._advance_uavs(current_time, config)
        next_context = self._build_context(current_time, config)
        finish_step = getattr(self.algorithm, "finish_step", None)
        if finish_step is not None:
            stop_reason = finish_step(context, next_context)
            if stop_reason is not None:
                self.stop_simulation()
                return stop_reason

        if (
            config.target_eval_mode == "single_visit"
            and self.environment.all_goals_visited()
        ):
            self.stop_simulation()
            return "all_goals_visited"
        if (
            config.target_eval_mode == "revisit"
            and config.revisit_visits > 0
            and self.environment.goals
            and all(g.visit_count >= config.revisit_visits for g in self.environment.goals)
        ):
            self.stop_simulation()
            return "all_goals_visited"

        return None

    def _update_goal_states(self, current_time: float, config: SimulationConfig) -> None:
        """revisit: bekleme suresi (threshold1) dolan hedef yeniden serbest olur;
        gereken ziyaret sayisina ulasan hedef kalici olarak Visited kalir."""
        limit = config.revisit_visits
        for goal in self.environment.goals:
            if limit > 0 and goal.visit_count >= limit:
                continue
            goal.update_state(current_time, config.threshold1)

    def to_dict(self) -> Dict[str, object]:
        return self.environment.to_dict()

    def load_from_dict(self, data: Dict[str, object]) -> None:
        self.stop_simulation()
        self.environment.load_from_dict(data, self.uav_types)
        self._wall_follow = {}
        self.algorithm.reset()

    def _build_context(
        self, current_time: float, config: SimulationConfig
    ) -> SimulationContext:
        ground = None
        if self.environment.ground is not None:
            ground = GroundView(position=Position.from_vector(self.environment.ground.pos))

        uavs = tuple(
            UavView(
                id=uav.uav_no,
                position=Position.from_vector(uav.pos),
                state=uav.state,
                uav_type=uav.__class__.__name__,
                speed=float(getattr(uav, "speed", config.uav_speed)),
                target_goal_id=uav.target.goal_no if uav.target else None,
                leader_id=uav.my_leader.uav_no if uav.my_leader else None,
                relay_target=(
                    Position.from_vector(uav.target_position)
                    if hasattr(uav, "target_position")
                    else None
                ),
            )
            for uav in self.environment.uavs
        )

        goals = tuple(
            GoalView(
                id=goal.goal_no,
                position=Position.from_vector(goal.pos),
                state=goal.state,
                last_visited_time=goal.last_visited_time,
                visit_count=goal.visit_count,
            )
            for goal in self.environment.goals
        )

        return SimulationContext(
            current_time=current_time,
            comm_thr=self.environment.comm_thr,
            config=config,
            uavs=uavs,
            goals=goals,
            ground=ground,
        )

    def _apply_runtime_config(self, config: SimulationConfig) -> None:
        for uav in self.environment.uavs:
            uav.speed = float(config.uav_speed)

    def _apply_plan(self, plan: AlgorithmPlan) -> None:
        before = {u.uav_no: self._task_key(u) for u in self.environment.uavs}
        self._apply_plan_inner(plan)
        # Olcum: bu adimda PLAN yuzunden gorevi degisen drone'lar (algoritmadan bagimsiz).
        self.last_plan_changes = {
            u.uav_no for u in self.environment.uavs if self._task_key(u) != before.get(u.uav_no)
        }

    def _apply_plan_inner(self, plan: AlgorithmPlan) -> None:
        if plan.clear_uav_roles:
            for uav in self.environment.uavs:
                self._free_uav(uav)
        if plan.clear_goal_assignments:
            for goal in self.environment.goals:
                self._free_goal(goal)

        for uav_id in plan.free_uav_ids:
            uav = self._get_uav(uav_id)
            if uav is not None:
                self._free_uav(uav)

        for goal_id in plan.free_goal_ids:
            goal = self._get_goal(goal_id)
            if goal is not None:
                self._free_goal(goal)

        for assignment in plan.goal_assignments:
            self._apply_goal_assignment(assignment)

        for assignment in plan.relay_assignments:
            self._apply_relay_assignment(assignment)

        for assignment in plan.slave_assignments:
            self._apply_slave_assignment(assignment)

    def _apply_goal_assignment(self, assignment: GoalAssignment) -> None:
        uav = self._get_uav(assignment.uav_id)
        goal = self._get_goal(assignment.goal_id)
        if uav is None or goal is None:
            return
        # Degismez kural: ziyaret edilmis / beklemedeki hedefe ya da baska bir
        # liderin hedefine atama yapilmaz (iki lider ayni hedefte cift ziyaret sayardi).
        # D39: algoritma shared_goals aciyorsa baska liderin hedefi de secilebilir.
        shared = bool(getattr(self.algorithm, "shared_goals", False))
        if goal.state == "Visited" or (not shared and any(
            o is not uav and o.target is goal for o in self.environment.uavs
        )):
            return
        self._free_uav(uav)
        self._free_goal(goal)
        uav.state = assignment.role
        uav.target = goal
        goal.state = "Assigned"

    def _apply_relay_assignment(self, assignment: RelayAssignment) -> None:
        uav = self._get_uav(assignment.uav_id)
        leader = self._get_uav(assignment.leader_id)
        # D53: lidersiz Relay ("capaya don"). Yalnizca algoritma home_action aciyorsa ve leader_id = -1 ise.
        if (uav is not None and leader is None and assignment.leader_id == -1
                and getattr(self.algorithm, "home_action", False)):
            self._free_uav(uav)
            uav.state = "Relay"
            uav.my_leader = None
            uav.target_position = assignment.target_position.to_vector()
            return
        if uav is None or leader is None or uav is leader:
            return
        # D38: ayni liderin relay'i icin yalnizca nokta guncellenir; ekibi dagitilmaz.
        if (getattr(self.algorithm, "relay_in_place", False)
                and uav.state == "Relay" and uav.my_leader is leader):
            uav.target_position = assignment.target_position.to_vector()
            return
        self._free_uav(uav)
        uav.state = "Relay"
        uav.my_leader = leader
        uav.target_position = assignment.target_position.to_vector()
        leader.my_slave_list.add(uav)

    def _apply_slave_assignment(self, assignment: SlaveAssignment) -> None:
        uav = self._get_uav(assignment.uav_id)
        leader = self._get_uav(assignment.leader_id)
        if uav is None or leader is None or uav is leader:
            return
        self._free_uav(uav)
        uav.state = "Slave"
        uav.my_leader = leader
        leader.my_slave_list.add(uav)

    def _advance_uavs(self, current_time: float, config: SimulationConfig) -> None:
        base_speed = float(config.uav_speed)
        # allow_movement'i yeniden tanimlamayan algoritmalar (DQN, Greedy) icin
        # her drone'da baglam kurmak gereksiz: varsayilan her hareketi onaylar.
        vetoes = (
            type(self.algorithm).allow_movement is not SimulationAlgorithm.allow_movement
        )
        factors = self._formation_factors()     # adim basindaki konum ve rollere gore (D30)
        for uav in self.environment.uavs:
            if vetoes:
                context = self._build_context(current_time, config)
                uav_view = context.uav_by_id(uav.uav_no)
                if uav_view is None:
                    continue

                def allowed(pos, uav=uav, context=context, uav_view=uav_view) -> bool:
                    # Veto, drone'un GERCEKTEN gidecegi noktayi denetler (duvar boyunca
                    # kayma ve ruzgar dahil); duz cizgi adimini degil.
                    return self.algorithm.allow_movement(
                        context, uav_view, Position.from_vector(self._peek_step(uav, pos))
                    )
            else:
                def allowed(pos) -> bool:
                    return True

            # Bolge etkisi yalnizca bu hareket icin uygulanir, sonra nominal
            # hiza donulur: context'teki speed alani bolge bilgisini sizdirmaz.
            uav.speed = base_speed * factors.get(id(uav), self._speed_factor(uav))
            # Duvar: bu adimin hareketi bir duvari keserse drone duvar boyunca
            # kayar (bkz. _step / walls.wall_aware_step).
            try:
                if uav.state in {"Leader", "Ground_Leader"} and uav.target is not None:
                    if allowed(uav.target.pos):
                        goal = uav.target
                        keep = getattr(self.algorithm, "keep_team", False)
                        team = [(m, m.state) for m in uav.my_slave_list] if keep else []
                        self._step(uav, uav.target.pos, uav.move_to_target)
                        if uav.target is None and goal.state == "Visited":
                            for m, st in team:        # D45: ziyaret ekibi dagitmaz
                                m.state = st
                                m.my_leader = uav
                                uav.my_slave_list.add(m)
                        if uav.target is None and goal.state == "Visited":
                            # ziyaret: zaman damgasi motorun saatiyle (wall/step)
                            goal.last_visited_time = current_time
                            goal.visit_count += 1
                            # D39: ayni hedefe giden diger liderler bosa duser (cift ziyaret yok)
                            for other in self.environment.uavs:
                                if other is not uav and other.target is goal:
                                    self._free_uav(other)
                elif uav.state == "Relay" and hasattr(uav, "target_position"):
                    if allowed(uav.target_position):
                        self._step(
                            uav,
                            uav.target_position,
                            lambda: uav.move_to_position(uav.target_position),
                        )
                    elif uav.my_leader is not None:
                        if allowed(uav.my_leader.pos):
                            self._step(uav, uav.my_leader.pos, uav.move_to_leader)
                elif uav.state == "Slave" and uav.my_leader is not None:
                    if Distance.distance_between(uav, uav.my_leader) > self.environment.comm_thr * 0.8:
                        if allowed(uav.my_leader.pos):
                            self._step(uav, uav.my_leader.pos, uav.move_to_leader)
            finally:
                uav.speed = base_speed

    def _free_uav(self, uav: UAV) -> None:
        if getattr(self.algorithm, "keep_team", False):
            # D45: yalnizca kendi liderinden ayrilir; takipcileri ona bagli kalir
            if uav.my_leader is not None:
                uav.my_leader.my_slave_list.discard(uav)
                uav.my_leader.my_relay_list.discard(uav)
                uav.my_leader = None
        else:
            uav.delete_my_slave_list()
        uav.state = "Free"
        uav.my_leader = None
        if uav.target is not None:
            goal = uav.target
            uav.target = None
            # D39: hedef, baska bir lider de ona gidiyorsa serbest birakilmaz
            if not any(o.target is goal for o in self.environment.uavs):
                self._free_goal(goal)
        if hasattr(uav, "target_position"):
            delattr(uav, "target_position")

    def _free_goal(self, goal: Goal) -> None:
        if goal.state != "Visited":
            goal.state = "Free"

    def _get_uav(self, uav_id: int) -> Optional[UAV]:
        return next((uav for uav in self.environment.uavs if uav.uav_no == uav_id), None)

    def _get_goal(self, goal_id: int) -> Optional[Goal]:
        return next((goal for goal in self.environment.goals if goal.goal_no == goal_id), None)
