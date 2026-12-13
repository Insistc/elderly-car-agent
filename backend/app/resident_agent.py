"""The simulated resident chooses a single action through the configured model."""
import asyncio
import json
import time

from .elders import elder_prompt_summary
from .llm_client import ModelError
from .floorplan import APARTMENT, path_rooms, route_options
from .resident import ACTIVITY_STATES, INTERRUPTIBLE_ACTIVITIES


RESIDENT_PROMPT = """你扮演模拟住宅里真实生活的独居老人，你的意图是自主且未知的。请完全代入人物画像，根据自己的身体感受、性格习惯、近期记忆、当前位置、区域照明和刚刚听到的语音播报决定下一步。
口渴、疲倦、不安、如厕需求和顾虑用 0 到 100 表示，约 60 以上表示比较明显。
- 你可以像真实老人一样顺着当下念头行动：口渴去厨房喝水、内急去卫生间、累了在沙发坐一会儿、心神不宁时在家里走动或去玄关门边看看、或者直接回床休息。
- 结合 recent_memory 避免重复做刚做过的事（例如刚喝完水就不必立刻再去喝）。
- 听到语音播报（heard）时，结合播报内容和你当下的性格、感受决定是否听从。只有确实因提醒而决定回床时才选 follow_reminder；自己想回床时选 return_to_bed。
- 按 room 字段理解当前位置，available_actions 是本次可选动作；移动时从 route_options 中选 route（direct 走近路，prefer_lit 优先走亮灯区域，via_living 经客餐厅）。
- 调用 choose_resident_action 时，可用 thought 字段写一句简短真实的第一人称内心想法（25字以内，如“嗓子有点干，先去厨房倒口温水”）。
只调用一次 choose_resident_action。不能指挥护理系统、控制灯光或执行住宅之外的动作。"""

TOOL_NAME = 'choose_resident_action'
MAX_REQUESTS = 40
MIN_REQUEST_INTERVAL = 1.25  # Wall-clock seconds, even when the simulation runs at 10×.
REQUEST_TIMEOUT = 12
DECISION_STATES = {'lying', 'standing', 'walking'} | INTERRUPTIBLE_ACTIVITIES
ACTIVITIES = {'drink': 'water', 'sit': 'chair', 'look': 'door', 'use_bathroom': 'toilet'}
WALK_ROUTES = {'walk_to_water': 'water', 'walk_to_chair': 'chair', 'walk_to_door': 'door',
               'walk_to_bathroom': 'toilet', 'walk_to_hall': 'hall',
               'walk_to_living': 'living', 'walk_to_entry': 'entry',
               'walk_to_bedroom': 'bedroom', 'walk_to_kitchen': 'kitchen',
               'walk_to_bathroom_entrance': 'bathroom_entrance'}
RETURN_ACTIONS = {'return_to_bed', 'follow_reminder'}
TRAVEL_ACTIONS = set(WALK_ROUTES) | RETURN_ACTIONS
ROUTE_PREFERENCES = ('direct', 'prefer_lit', 'via_living')
ACTION_NAMES = {
    'sleep': '继续在床休息', 'rise': '起身', 'wait': '原地停留',
    'continue_walk': '继续行走', 'stop': '停下脚步',
    'walk_to_water': '走向水杯', 'walk_to_chair': '走向椅子', 'walk_to_door': '走向门边',
    'walk_to_bathroom': '前往卫生间', 'use_bathroom': '在卫生间停留',
    'walk_to_hall': '走到走廊', 'walk_to_living': '走到客餐厅的空地', 'walk_to_entry': '走到玄关',
    'walk_to_bedroom': '走到卧室门内', 'walk_to_kitchen': '走到厨房门内',
    'walk_to_bathroom_entrance': '走到卫生间门内',
    'drink': '喝水', 'sit': '坐下休息', 'look': '在门边查看',
    'continue_activity': '继续当前活动', 'end_activity': '结束当前活动',
    'return_to_bed': '自行回床', 'follow_reminder': '响应提醒，返回床边',
}
APARTMENT_ACTION_NAMES = {'walk_to_water': '前往厨房水杯旁', 'walk_to_chair': '前往客餐厅沙发旁',
                          'walk_to_door': '前往玄关的入户门边', 'look': '在入户门边查看'}


def action_name(world, action):
    return APARTMENT_ACTION_NAMES.get(action, ACTION_NAMES[action]) if world.is_apartment else ACTION_NAMES[action]


def resident_ready(run):
    world = run.world
    state = world.actor['state']
    can_choose = state in DECISION_STATES or (world.is_apartment and state == 'returning')
    return (world.autonomous and world.resident_mode == 'llm' and world.started and not world.paused
            and not world.terminated and not run.retired and can_choose
            and world.time >= world.resident.next_decision and time.monotonic() >= run.resident_request_after)


def recent_reminder(world):
    at = world.resident.reminder_at
    return at is not None and world.time - at <= 45


def available_actions(world):
    posture = world.actor['state']
    if posture == 'lying':
        return ['sleep', 'rise']
    objects = world.objects
    if posture in INTERRUPTIBLE_ACTIVITIES:
        actions = ['continue_activity', 'end_activity', 'return_to_bed']
    elif posture == 'walking' or (world.is_apartment and posture == 'returning'):
        actions = ['continue_walk', 'stop', 'return_to_bed']
        actions.extend(action for action, target in WALK_ROUTES.items()
                       if target in objects and (world.is_apartment or target != world.resident.goal))
    elif posture == 'standing':
        actions = ['wait', 'return_to_bed']
        reachable = {name for name in objects if world.resident.can_reach(world.actor, name, objects)}
        actions.extend(action for action, target in WALK_ROUTES.items()
                       if target in objects and target not in reachable)
        actions.extend(action for action, target in ACTIVITIES.items() if target in reachable)
    else:
        return []
    if posture != 'returning' and recent_reminder(world):
        actions.append('follow_reminder')
    return actions


def travel_target(action):
    return WALK_ROUTES.get(action, 'bed' if action in RETURN_ACTIONS else None)


def route_summaries(world, actions):
    if not world.is_apartment:
        return {}
    summaries = {}
    by_target = {}
    for action in actions:
        target = travel_target(action)
        if target is None:
            continue
        if target not in by_target:
            plans = route_options(world.actor, target, world.lights)
            by_target[target] = {
                name: [APARTMENT['rooms'][area]['label'] for area in path_rooms(world.actor, points)]
                for name, points in plans.items()
            }
        summaries[action] = by_target[target]
    return summaries


def resident_context(world, actions, routes, *, memory=None):
    resident = world.resident
    posture = world.actor['state']
    objects = world.objects
    nearby = next((name for name in objects if resident.can_reach(world.actor, name, objects)), 'aisle')
    room = {'position': 'bed' if posture == 'lying' else nearby, 'posture': posture,
            'light_on': world.area_light, 'walking_to': resident.goal if posture == 'walking' else None}
    body = {'thirst': round(resident.thirst), 'fatigue': round(resident.fatigue),
            'restlessness': round(resident.restlessness), 'dark_caution': world.dark_caution,
            'reminder_sensitivity': world.reminder_sensitivity}
    if world.is_apartment:
        room['area'] = APARTMENT['rooms'][world.current_room]['label']
        if posture != 'lying' and nearby == 'aisle':
            room['position'] = world.current_room
        body['bathroom_need'] = round(resident.bathroom_need)
        room['lights'] = {APARTMENT['rooms'][area]['label']: bool(lit)
                          for area, lit in world.lights.items() if area in APARTMENT['rooms']}
        if posture in ('walking', 'returning'):
            room.update(walking_to=resident.goal, route=resident.route)
    heard = (resident.last_reminder_text or '请注意脚下，考虑返回床上') if recent_reminder(world) else None
    context = {
        'room': room,
        'body': body,
        'heard': heard,
        'available_actions': {action: action_name(world, action) for action in actions},
    }
    if memory:
        context['recent_memory'] = list(memory[-6:])
    if world.is_apartment and resident.last_decision_at is not None:
        context['seconds_since_choice'] = round(world.time - resident.last_decision_at)
    if routes:
        context['route_options'] = routes
    return context


def read_action(message, allowed, route_actions=()):
    try:
        calls = message['tool_calls']
        if not isinstance(calls, list) or len(calls) != 1:
            raise ValueError
        function = calls[0]['function']
        if function['name'] != TOOL_NAME:
            raise ValueError
        arguments = function['arguments']
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        if not isinstance(arguments, dict) or arguments.keys() - {'action', 'route', 'thought'}:
            raise ValueError
        action = arguments['action']
        if action not in allowed:
            raise ValueError
        route = arguments.get('route')
        if 'route' in arguments and (not route_actions or route not in ROUTE_PREFERENCES):
            raise ValueError
        thought = arguments.get('thought')
        if thought is not None:
            if not isinstance(thought, str):
                raise ValueError
            thought = thought.strip()[:80] or None
        return action, route if action in route_actions else None, thought
    except (KeyError, TypeError, ValueError) as exc:
        raise ModelError('老人模型返回的动作格式无效或超出当前可用范围') from exc


def apply_action(world, action, route=None):
    resident = world.resident
    target = travel_target(action)
    if route is None and target == resident.goal and world.actor['state'] in ('walking', 'returning'):
        route = resident.route
    if action == 'rise':
        world.rise()
    elif action in WALK_ROUTES:
        world.go_to_object(target, route=route)
    elif action in ACTIVITIES:
        resident.begin_activity(world, ACTIVITIES[action])
    elif action == 'stop':
        world.stop()
    elif action == 'end_activity':
        resident.stand_up(world)
    elif action in RETURN_ACTIONS:
        if world.actor['state'] in INTERRUPTIBLE_ACTIVITIES:
            resident.stand_up(world)
        world.return_to_bed(source='simulated_reminder' if action == 'follow_reminder' else 'spontaneous', route=route)

    state = world.actor['state']
    if world.is_apartment and state in INTERRUPTIBLE_ACTIVITIES:
        resident.next_decision = min(resident.finish_at, world.time + 18)
    elif state in ACTIVITY_STATES.values():
        resident.next_decision = resident.finish_at
    elif world.is_apartment and state in ('walking', 'returning'):
        resident.next_decision = world.time + 6
    elif world.is_apartment and action == 'end_activity':
        resident.next_decision = world.time + 2
    else:
        delay = {'sleep': 18, 'wait': 8, 'stop': 5}.get(action, 15)
        resident.next_decision = world.time + delay


def perception(world):
    lighting = tuple(world.lights.items()) if world.is_apartment else world.area_light
    return world.actor['state'], world.current_room, lighting, world.resident.reminder_at


def fallback(run, message):
    run.world.resident_mode = 'utility'
    run.world.resident.next_decision = run.world.time
    run.resident_llm.update(status='fallback', error=message)
    run.log('老人模型回退', f'{message}，老人已改用自主仿真', status='failed',
            attach_session=bool(run.session and run.session['status'] == 'waiting_feedback'))


async def drive_resident(run, client):
    if not resident_ready(run):
        return
    world = run.world
    state = run.resident_llm
    generation = run.resident_generation
    observed = perception(world)

    def active():
        return generation == run.resident_generation and not (world.paused or world.terminated or run.retired)

    try:
        if not client.configured:
            raise ModelError('尚未配置模型')
        if state['calls'] >= MAX_REQUESTS:
            raise ModelError(f'本轮老人模型已达到 {MAX_REQUESTS} 次请求上限')
        actions = available_actions(world)
        routes = route_summaries(world, actions)
        properties = {
            'action': {'type': 'string', 'enum': actions},
            'thought': {'type': 'string', 'maxLength': 80,
                        'description': '用一句简短第一人称中文表达你此刻真实的想法或感受。'},
        }
        if routes:
            available = {route for choices in routes.values() for route in choices}
            properties['route'] = {'type': 'string', 'enum': [route for route in ROUTE_PREFERENCES if route in available],
                                   'description': '从 route_options 中为当前移动动作选择一条可用路线。'}
        tool = {'type': 'function', 'function': {'name': TOOL_NAME, 'description': '选择老人当前要执行的一个动作',
                'parameters': {'type': 'object', 'properties': properties,
                               'required': ['action'], 'additionalProperties': False}}}
        persona = elder_prompt_summary(run.elder_profile) if getattr(run, 'elder_profile', None) else ''
        system_prompt = f"{RESIDENT_PROMPT}\n\n【当前人物画像】\n{persona}" if persona else RESIDENT_PROMPT
        messages = [{'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': json.dumps(resident_context(world, actions, routes, memory=run.resident_memory), ensure_ascii=False)}]
        run.resident_request_after = time.monotonic() + MIN_REQUEST_INTERVAL
        state.update(status='thinking', calls=state['calls'] + 1)
        run.version += 1
        async with asyncio.timeout(REQUEST_TIMEOUT):
            response, usage = await client.complete(messages, [tool], timeout=REQUEST_TIMEOUT, max_tokens=220)
        tokens = usage.get('total_tokens', 0) if isinstance(usage, dict) else 0
        if isinstance(tokens, int) and tokens > 0:
            state['tokens'] += tokens
        if not active() or observed != perception(world):
            return
        action, route, thought = read_action(response, actions, routes)
        if action not in available_actions(world):
            return
        if route is not None and route not in routes[action]:
            route = 'direct'
        before = world.actor.copy()
        previous_target = world.resident.goal
        apply_action(world, action, route)
        world.resident.last_decision_at = world.time
        title = action_name(world, action)
        output = {'action': action, 'model': client.model}
        if thought:
            output['thought'] = thought
        if world.is_apartment and action in TRAVEL_ACTIONS:
            output['route'] = world.resident.route
            output['planned_rooms'] = [APARTMENT['rooms'][area]['label'] for area in path_rooms(before, world.targets)]
            title = f'打算{title}'
            if before['state'] in ('walking', 'returning') and previous_target != world.resident.goal:
                title = f'改道，{title}'
            if world.resident.route == 'prefer_lit':
                title = f'{title}，优先走亮处'
        state.update(status='waiting', action=title, thought=thought)
        run.remember_resident(f"{title}（{thought}）" if thought else title)
        run.log('老人决策', title, output=output,
                attach_session=bool(run.session and run.session['status'] == 'waiting_feedback'))
        run.observe_transition(before)
    except (ModelError, TimeoutError) as exc:
        if active() and observed == perception(world):
            fallback(run, '老人模型响应超时' if isinstance(exc, TimeoutError) else str(exc))
    finally:
        if state['status'] == 'thinking':
            state['status'] = 'idle'
        run.version += 1
        run.persist()
        run.repo.commit()
