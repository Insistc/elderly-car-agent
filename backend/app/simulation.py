"""Deterministic simulated resident and environment. No risk or care decisions."""
from dataclasses import asdict, dataclass, field
from math import hypot
from random import Random
from secrets import randbits

from .floorplan import APARTMENT, room_at, route_options, route_to
from .resident import ROOM_OBJECTS, Resident

P0 = {"x": -0.35, "z": 0.15}
ROUTE = [P0, {"x": 0.45, "z": 0.65}, {"x": 1.75, "z": 1.25}]
# The aisle connects the bed with furniture access points and stays clear of furniture footprints.
AISLE = {'x': .15, 'z': .65}


@dataclass
class World:
    response: str = "respond"
    light: bool = False
    fail_light: bool = False
    self_return: bool = False
    self_return_seconds: int = 12
    auto_walk: bool | None = None
    reminder_delay_seconds: int = 2
    autonomous: bool = False
    vary_initial_needs: bool = False
    initial_thirst: int = 66
    initial_fatigue: int = 40
    initial_bathroom_need: int | None = None
    dark_caution: int = 75
    reminder_sensitivity: int = 45
    resident_seed: int | None = None
    resident: Resident | None = None
    resident_mode: str = 'utility'
    terminated: bool = False
    walk_at: float | None = None
    self_return_at: float | None = None
    time: float = 0
    paused: bool = False
    started: bool = False
    speed: int = 1
    actor: dict = field(default_factory=lambda: {"x": -1.3, "z": -.5, "state": "lying", "progress": 0})
    targets: list = field(default_factory=list)
    response_at: float | None = None
    return_source: str | None = None
    layout_id: str = 'bedroom'
    lights: dict[str, bool] | None = None

    def __post_init__(self):
        if self.is_apartment:
            self.lights = {room: False for room in APARTMENT['lights']} | (self.lights or {})
            self.lights['bedroom'] = self.light
            if self.actor['state'] == 'lying':
                self.actor.update(x=self.objects['bed']['x'], z=self.objects['bed']['z'])
        if isinstance(self.resident, dict):
            self.resident = Resident(**self.resident)
        elif self.autonomous:
            seed = self.resident_seed if self.resident_seed is not None else randbits(31)
            thirst, fatigue = self.initial_thirst, self.initial_fatigue
            bathroom_need = self.initial_bathroom_need
            if self.is_apartment and self.vary_initial_needs:
                needs = Random(seed ^ 0x5EED)
                thirst = needs.randint(18, 92)
                fatigue = needs.randint(18, 74)
                bathroom_need = needs.randint(18, 92)
            if bathroom_need is None:
                bathroom_need = 30 + seed % 43 if self.is_apartment else 0
            self.resident = Resident(thirst, fatigue, seed=seed, bathroom_need=bathroom_need)
            self.resident.prepare_episode()
            self.resident.next_decision = self.resident.sleep_interval / 5

    @property
    def is_apartment(self):
        return self.layout_id == APARTMENT['id']

    @property
    def objects(self):
        return APARTMENT['objects'] if self.is_apartment else ROOM_OBJECTS

    @property
    def current_room(self):
        if not self.is_apartment:
            return 'bedroom'
        return room_at(self.actor['x'], self.actor['z'])

    @property
    def area_light(self):
        room = self.current_room
        return self.light if room == 'bedroom' else self.lights.get(room, False)

    def state(self):
        return asdict(self)

    def rise(self):
        if self.actor["state"] != "lying":
            raise ValueError("老人当前不在床上")
        self.started = True
        self.return_source = None
        self.actor.update(state="rising", progress=0)

    def walk(self):
        if self.actor["state"] not in ("standing", "walking"):
            raise ValueError("当前动作不能前往门口")
        self.targets = (route_to(self.actor, 'door') if self.is_apartment else
                        [p.copy() for p in ROUTE if p["x"] > self.actor["x"] + .01])
        self.actor["state"] = "walking"

    def stop(self):
        returning = self.is_apartment and self.autonomous and self.actor["state"] == "returning"
        if self.actor["state"] != "walking" and not returning:
            raise ValueError("老人当前没有行走")
        self.actor["state"] = "standing"
        self.targets = []
        if self.resident:
            self.resident.goal = None
        if returning:
            self.return_source = None

    def _apartment_route(self, destination, route):
        # A model response can arrive after the resident has progressed along a segment.
        options = route_options(self.actor, destination, self.lights)
        chosen = route if route in options else 'direct'
        return chosen, options[chosen]

    def go_to_object(self, name, *, prefer_lit=False, route=None):
        chosen = 'direct'
        if self.is_apartment:
            chosen, self.targets = self._apartment_route(name, route or ('prefer_lit' if prefer_lit else 'direct'))
        else:
            self.targets = [AISLE.copy(), ROOM_OBJECTS[name]['access'].copy()]
        if self.actor['state'] == 'returning':
            self.return_source = None
        self.resident.goal = name
        self.resident.route = chosen
        self.actor['state'] = 'walking'

    def return_to_bed(self, source="manual", *, prefer_lit=False, route=None):
        rerouting = self.is_apartment and self.autonomous and self.actor["state"] == "returning"
        if self.actor["state"] not in ("standing", "walking") and not rerouting:
            raise ValueError("当前动作不能开始回床")
        chosen = 'direct'
        if self.is_apartment:
            chosen, self.targets = self._apartment_route('bed', route or ('prefer_lit' if prefer_lit else 'direct'))
        elif self.autonomous:
            self.targets = [AISLE.copy()] if self.actor['x'] > AISLE['x'] else []
        else:
            self.targets = [p.copy() for p in reversed(ROUTE) if p["x"] < self.actor["x"] - .01]
        if not self.is_apartment and (not self.targets or self.targets[-1] != P0):
            self.targets.append(P0.copy())
        self.response_at = None
        self.walk_at = self.self_return_at = None
        if not rerouting:
            self.return_source = source
        if self.autonomous:
            self.resident.goal = 'bed'
            self.resident.route = chosen
        self.actor["state"] = "returning"

    def receive_reminder(self, speech=None):
        # Only the resident controller knows the configured response mode.
        if self.autonomous:
            self.resident.hear_reminder(self.time, self.actor['state'], self.reminder_sensitivity,
                                        use_utility=self.resident_mode == 'utility', speech=speech)
            return
        if self.response == "respond" and self.actor["state"] in ("standing", "walking"):
            if self.response_at is None:
                self.response_at = self.time + self.reminder_delay_seconds

    def turn_on_light(self, room=None):
        room = (room or self.current_room) if self.is_apartment else 'bedroom'
        if room == self.current_room and not self.area_light and self.resident_mode == 'llm' and self.resident:
            self.resident.next_decision = self.time
        if self.is_apartment:
            if room not in self.lights:
                raise ValueError("当前户型没有该区域灯具")
            self.lights[room] = True
        if room == 'bedroom':
            self.light = True

    def advance(self, dt):
        if self.paused or not self.started or self.terminated:
            return
        self.time = round(self.time + dt, 6)
        a = self.actor
        if a["state"] == "rising":
            a["progress"] = min(1, round(a["progress"] + dt / 4, 6))
            if a["progress"] >= 1:
                floor = self.objects['bed']['access'] if self.is_apartment else P0
                a.update(**floor, state="standing", progress=0)
                if self.autonomous:
                    self.resident.bed_exit_at = self.time
                    self.resident.next_decision = self.time
                    return  # Deliver the confirmed bed exit before deciding where to go.
                if self.auto_walk is True or (self.auto_walk is None and self.self_return):
                    self.walk_at = self.time + 1
                if self.self_return:
                    self.self_return_at = self.time + self.self_return_seconds
        elif a["state"] in ("walking", "returning"):
            observe_rooms = self.is_apartment and self.autonomous and self.resident_mode == 'llm'
            previous_room = self.current_room if observe_rooms else None
            if self.targets:
                p = self.targets[0]
                distance = hypot(p["x"] - a["x"], p["z"] - a["z"])
                step = (self.resident.pace if self.autonomous else .45) * dt
                if distance <= step:
                    a.update(p)
                    self.targets.pop(0)
                else:
                    a["x"] += (p["x"] - a["x"]) / distance * step
                    a["z"] += (p["z"] - a["z"]) / distance * step
            if observe_rooms and self.current_room != previous_room:
                self.resident.next_decision = min(self.resident.next_decision, self.time)
            if not self.targets:
                a.update(state="lyingDown" if a["state"] == "returning" else "standing", progress=0)
                if a['state'] == 'standing' and self.resident_mode == 'llm':
                    self.resident.next_decision = self.time
        elif a["state"] == "lyingDown":
            a["progress"] = min(1, round(a["progress"] + dt / 4, 6))
            if a["progress"] >= 1:
                bed = self.objects['bed'] if self.is_apartment else {'x': -1.3, 'z': -.5}
                a.update(x=bed['x'], z=bed['z'], state="lying", progress=0)
                self.response_at = None
                if self.autonomous:
                    self.resident.goal = None
                    self.resident.reminder_at = None
                    self.resident.prepare_episode()
                    self.resident.next_decision = self.time + self.resident.sleep_interval
                    return  # Preserve the observable lying transition before the next decision.
        if self.autonomous:
            if self.resident.advance(self, dt) and self.resident_mode == 'utility':
                self.resident.decide(self)
            return
        if self.response_at is not None and self.time >= self.response_at:
            self.response_at = None
            if a["state"] in ("standing", "walking"):
                self.return_to_bed(source="simulated_reminder")
        if self.walk_at is not None and self.time >= self.walk_at:
            self.walk_at = None
            if a["state"] == "standing":
                self.walk()
        if self.self_return_at is not None and self.time >= self.self_return_at:
            self.self_return_at = None
            if a["state"] in ("standing", "walking"):
                self.return_to_bed(source="spontaneous")
