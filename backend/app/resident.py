"""Local utility scoring for the simulated resident."""
from dataclasses import dataclass
from math import hypot
from random import Random


ROOM_OBJECTS = {
    'water': {'x': 1.45, 'z': .05, 'access': {'x': .95, 'z': .6}},
    'chair': {'x': .55, 'z': 1.45, 'access': {'x': .55, 'z': 1.45}},
    'door': {'x': 2.3, 'z': 1.25, 'access': {'x': 1.75, 'z': 1.25}},
}
ACTIVITY_STATES = {'water': 'drinking', 'chair': 'seated', 'door': 'looking', 'toilet': 'using_bathroom'}
ACTIVITY_DURATIONS = {'water': 6, 'chair': 45, 'door': 12, 'toilet': 22}
INTERRUPTIBLE_ACTIVITIES = {'seated', 'looking', 'using_bathroom'}


@dataclass
class Resident:
    thirst: float
    fatigue: float
    next_decision: float = 0
    goal: str | None = None
    finish_at: float = 0
    reminder_at: float | None = None
    bed_exit_at: float | None = None
    seed: int = 0
    episode: int = 0
    restlessness: float = 0
    thirst_rate: float = 1.4
    pace: float = .45
    seat_preference: float = 0
    sleep_interval: float = 20
    activity_lengths: dict | None = None
    bathroom_need: float = 0
    route: str = 'direct'
    last_decision_at: float | None = None
    last_reminder_text: str | None = None

    def prepare_episode(self):
        rng = Random(self.seed + self.episode)
        self.episode += 1
        self.restlessness = rng.uniform(5, 84)
        self.thirst_rate = rng.uniform(1.05, 1.65)
        self.pace = rng.uniform(.36, .53)
        self.seat_preference = rng.uniform(0, 29)
        self.sleep_interval = rng.uniform(18, 65)
        self.activity_lengths = {'water': rng.uniform(4, 10), 'chair': rng.uniform(25, 180),
                                 'door': rng.uniform(6, 26), 'toilet': rng.uniform(14, 36)}

    def hear_reminder(self, time, state, sensitivity, *, use_utility, speech=None):
        self.reminder_at = time
        self.next_decision = time
        if speech:
            self.last_reminder_text = speech
        if use_utility and state in ('seated', 'looking') and sensitivity >= 65:
            self.finish_at = min(self.finish_at, time + 4 + (100 - sensitivity) * .2)

    def can_reach(self, actor, object_name, objects=ROOM_OBJECTS):
        target = objects[object_name]['access']
        return hypot(actor['x'] - target['x'], actor['z'] - target['z']) < .08

    def begin_activity(self, world, name):
        if not self.can_reach(world.actor, name, world.objects):
            raise ValueError('尚未到达物品的可操作位置')
        self.goal = name
        world.targets.clear()
        world.actor['state'] = ACTIVITY_STATES[name]
        self.finish_at = world.time + (self.activity_lengths or {}).get(name, ACTIVITY_DURATIONS[name])

    def stand_up(self, world):
        self.goal = None
        world.actor['state'] = 'standing'
        self.next_decision = world.time

    def advance(self, world, dt):
        state = world.actor['state']
        sleeping = state == 'lying'
        self.thirst = min(100, self.thirst + dt * (self.thirst_rate if sleeping else .35))
        self.fatigue = min(100, max(0, self.fatigue + dt * (-.55 if sleeping else .65)))
        if world.is_apartment:
            self.bathroom_need = min(100, self.bathroom_need + dt * (.32 if sleeping else .16))
        if sleeping:
            self.restlessness = min(100, self.restlessness + dt * .28)
        if state in ('rising', 'returning', 'lyingDown'):
            return False
        if state in ACTIVITY_STATES.values():
            if world.time < self.finish_at:
                return False
            if state == 'drinking':
                self.thirst = max(0, self.thirst - 78)
            elif state == 'seated':
                self.fatigue = max(0, self.fatigue - 35)
                self.restlessness = max(0, self.restlessness - 56)
            elif state == 'using_bathroom':
                self.bathroom_need = max(0, self.bathroom_need - 80)
            else:
                self.restlessness = max(0, self.restlessness - 65)
            self.stand_up(world)
            return False
        return world.time >= self.next_decision

    def decide(self, world):
        state = world.actor['state']
        self.next_decision = world.time + 1

        darkness = 0 if world.area_light else world.dark_caution
        if state == 'lying':
            sleep = 64 + .22 * self.fatigue
            urgency = max(1.12 * self.thirst - .10 * darkness,
                          1.13 * self.restlessness - .06 * darkness,
                          1.32 * self.bathroom_need - .08 * darkness)
            if urgency > sleep:
                world.rise()
            return

        # Waiting gets less attractive as time passes. A reminder influences the score for a short time.
        elapsed = world.time - self.bed_exit_at if self.bed_exit_at is not None else 0
        reminder_age = world.time - self.reminder_at if self.reminder_at is not None else float('inf')
        reminder = world.reminder_sensitivity * .32 * max(0, 1 - reminder_age / 12)
        scores = {
            'water': 1.30 * self.thirst - .78 * darkness,
            'chair': .82 * self.fatigue + .66 * self.restlessness + self.seat_preference - .25 * darkness,
            'door': 1.32 * self.restlessness - .64 * darkness,
            'wait': .85 * darkness - 1.1 * elapsed,
            'bed': 22 + .48 * self.fatigue + .36 * (100 - self.thirst) + min(35, .45 * elapsed),
        }
        if world.is_apartment:
            scores['toilet'] = 1.55 * self.bathroom_need - .30 * darkness - 23
        if state == 'walking' and self.goal in scores:
            scores[self.goal] += 3  # Avoid changing direction when the alternatives are nearly tied.
        preferred = max(scores, key=scores.get)
        scores['bed'] += reminder
        choice = max(scores, key=scores.get)
        if choice == 'bed':
            source = 'simulated_reminder' if preferred != 'bed' else 'spontaneous'
            world.return_to_bed(source=source, prefer_lit=world.is_apartment and world.dark_caution >= 60)
        elif choice == 'wait':
            if state == 'walking':
                world.stop()
        elif self.can_reach(world.actor, choice, world.objects):
            self.begin_activity(world, choice)
        elif state != 'walking' or self.goal != choice:
            world.go_to_object(choice, prefer_lit=world.is_apartment and world.dark_caution >= 60)
