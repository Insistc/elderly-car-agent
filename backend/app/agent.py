"""Coordinates one run. Rendering and resident response policy stay outside the Agent."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from . import observation, policy, risk
from .elders import BUILT_IN_ELDER_MAP, DEFAULT_ELDER_ID
from .floorplan import APARTMENT
from .simulation import World
from .storage import BASE, TZ_CN, anchor_timestamp, timestamp
from .tools import SimulatedTools, action_key


STILL_CHECK_SECONDS = 20
ROUTINE_LOG_INTERVAL = 120  # 2 simulated minutes quiet heartbeat interval (L0)
CARE_ACTIVITY_EVENTS = {'drinking', 'seated', 'using_bathroom', 'standing_still'}
MOVING = {'walking', 'returning'}
POSTURE_LABELS = {
    'lying': '在床安睡', 'rising': '正在起身', 'standing': '站立', 'walking': '行走',
    'returning': '正在回床', 'lyingDown': '准备躺下', 'drinking': '喝水',
    'seated': '坐下休息', 'looking': '查看入户门', 'using_bathroom': '在卫生间如厕',
}


class Run:
    def __init__(self, repo, run_id=None, options=None, saved=None):
        self.repo = repo
        self.tools = SimulatedTools()
        self.epoch = str(uuid4())
        self.llm_busy = False
        self.llm_generation = 0
        self.resident_generation = 0
        self.resident_request_after = 0.0
        self.resident_llm = {'status': 'idle', 'calls': 0, 'tokens': 0, 'action': None, 'thought': None, 'error': None}
        self.resident_llm.update((saved or {}).get('resident_llm') or {})
        if self.resident_llm['status'] == 'thinking':
            self.resident_llm['status'] = 'idle'
        self.llm = dict((saved or {}).get('llm') or {'status': 'idle', 'pending': False, 'trigger': None,
                        'calls': 0, 'tokens': 0, 'last_latency_ms': 0, 'decision': None, 'error': None})
        if self.llm['status'] == 'thinking':
            self.llm.update(status='queued', pending=True)
        if saved:
            self.id = saved["run_id"]
            self.world = World(**saved["world"])
            self.options = saved.get("initial_options", {"response": self.world.response, "light": self.world.light, "fail_light": self.world.fail_light})
            self.seq = saved["seq"]
            self.version = saved["version"]
            self.session = saved["session"]
            self.assessment = saved["assessment"]
            self.retired = saved["retired"]
            self.next_check = saved["next_check"]
            self.created_at = saved.get('created_at')
            self.scene = saved.get('scene')
            self.elder_id = saved.get('elder_id') or self.options.get('elder_id') or DEFAULT_ELDER_ID
            self.anchor_date = saved.get('anchor_date') or datetime.now(TZ_CN).date().isoformat()
            self.last_care_log_at = saved.get('last_care_log_at', self.world.time)
            self.resident_memory = list(saved.get('resident_memory') or [])
        else:
            self.id = run_id or str(uuid4())
            config = dict(options or {})
            prior_wakes = config.pop("prior_wakes", 2)
            mode = config.pop('mode', 'rule')
            history_counts = config.pop('history_counts', [1] * 7)
            self.scene = config.pop('scene', None)
            self.elder_id = config.pop('elder_id', None) or DEFAULT_ELDER_ID
            self.anchor_date = config.pop('anchor_date', None) or datetime.now(TZ_CN).date().isoformat()
            self.created_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
            self.world = World(**config)
            self.options = {"response": self.world.response, "light": self.world.light, "fail_light": self.world.fail_light,
                            "prior_wakes": prior_wakes, "self_return": self.world.self_return, 'mode': mode,
                            "elder_id": self.elder_id}
            self.options.update(history_counts=history_counts, self_return_seconds=self.world.self_return_seconds,
                                auto_walk=self.world.auto_walk, reminder_delay_seconds=self.world.reminder_delay_seconds,
                                autonomous=self.world.autonomous, initial_thirst=self.world.initial_thirst,
                                initial_fatigue=self.world.initial_fatigue, initial_bathroom_need=self.world.initial_bathroom_need,
                                vary_initial_needs=self.world.vary_initial_needs, dark_caution=self.world.dark_caution,
                                reminder_sensitivity=self.world.reminder_sensitivity, resident_seed=self.world.resident_seed,
                                resident_mode=self.world.resident_mode, layout_id=self.world.layout_id)
            self.seq = self.version = 0
            self.session = None
            self.assessment = {"total": 0, "level": "低", "factors": [], "rule_version": risk.VERSION, "reason": "待触发"}
            self.retired = False
            self.next_check = None
            self.last_care_log_at = 0.0
            self.resident_memory = []
            repo.seed(self.id, prior_wakes, history_counts)
            self.log("初始化", f"已载入本夜{prior_wakes}次离床及过去{len(history_counts)}夜的记录", output=repo.memory(self.id, 0))
        self.elder_profile = self.repo.elder(self.elder_id) or BUILT_IN_ELDER_MAP[DEFAULT_ELDER_ID]
        self.elder_name = self.elder_profile['name']
        self.observed_at = {'room': self.world.time, 'posture': self.world.time, 'standing_noted': False,
                            'motion_seen': bool(saved and self.world.actor['state'] in MOVING)}
        self.observed_at.update((saved or {}).get('observed_at') or {})
        self.persist()

    def log(self, kind, message, *, output=None, status="succeeded", attach_session=True):
        self.seq += 1
        data = {"id": self.seq, "time": self.world.time, "occurred_at": timestamp(self.world.time),
                "type": kind, "message": message, "status": status, "output": output,
                "session_id": self.session["id"] if self.session and attach_session else None}
        self.repo.trace(self.id, self.seq, data["session_id"], self.world.time, data)

    def record_care_log(self, level: str, trigger_type: str, summary: str, *,
                        detail: dict | None = None, risk_score: int | None = None):
        occurred_at, log_date, log_time = anchor_timestamp(self.anchor_date, self.world.time)
        room = self.world.current_room if self.world.is_apartment else 'bedroom'
        room_label = APARTMENT['rooms'][room]['label'] if self.world.is_apartment and room in APARTMENT['rooms'] else '卧室'
        posture = self.world.actor['state']
        score = self.assessment['total'] if risk_score is None else risk_score
        self.repo.add_care_log(
            elder_id=self.elder_id,
            elder_name=self.elder_name,
            run_id=self.id,
            session_id=self.session['id'] if self.session else None,
            occurred_at=occurred_at,
            log_date=log_date,
            log_time=log_time,
            level=level,
            trigger_type=trigger_type,
            room=room,
            room_label=room_label,
            posture=posture,
            risk_score=score,
            summary=summary,
            detail=detail,
        )
        self.last_care_log_at = self.world.time

    def remember_resident(self, note: str):
        _, _, hms = anchor_timestamp(self.anchor_date, self.world.time)
        self.resident_memory.append(f'{hms} {note}')
        if len(self.resident_memory) > 8:
            self.resident_memory = self.resident_memory[-8:]

    def state(self):
        return {"run_id": self.id, 'elder_id': self.elder_id, 'elder_name': self.elder_name,
                'anchor_date': self.anchor_date, 'last_care_log_at': self.last_care_log_at,
                'resident_memory': self.resident_memory,
                'llm': self.llm, "initial_options": self.options, "world": self.world.state(), "seq": self.seq, "version": self.version,
                "session": self.session, "assessment": self.assessment, "retired": self.retired, "next_check": self.next_check,
                "scene": self.scene, "created_at": self.created_at, 'resident_llm': self.resident_llm,
                'observed_at': self.observed_at}

    def persist(self):
        self.repo.save(self.state())
        if self.session:
            self.repo.session(self.id, self.session)

    def duration(self):
        if not self.session or self.session["status"] == "completed":
            return 0
        return self.world.time - self.session["out_since"]

    def observed_durations(self):
        return {f'{kind}_seconds': max(0, int(self.world.time - self.observed_at[kind]))
                for kind in ('room', 'posture')}

    def observed_actor(self):
        actor = self.world.actor.copy()
        if self.world.is_apartment and actor['state'] in MOVING and not self.observed_at['motion_seen']:
            actor['state'] = 'standing'
        return actor

    @property
    def light_room(self):
        return self.world.current_room if self.world.layout_id == APARTMENT['id'] else None

    def environment(self):
        result = {'bedroom_light': self.world.light}
        if self.light_room:
            result.update(room=self.light_room, room_label=APARTMENT['rooms'][self.light_room]['label'],
                          area_light=self.world.area_light)
        return result

    def log_environment(self):
        environment = self.environment()
        self.log("环境查询", f"{environment.get('room_label', '卧室')}灯{'已打开' if self.world.area_light else '关闭'}",
                 output=environment)

    def assess(self, kind, *, in_bed=False):
        memory = self.repo.memory(self.id, self.world.time)
        extra = {}
        if self.world.is_apartment and not in_bed:
            extra = {
                'room': self.world.current_room,
                'posture': self.observed_actor()['state'],
                'posture_seconds': self.observed_durations()['posture_seconds'],
                'wandering_risk': bool(self.elder_profile.get('wandering_risk')),
            }
        self.assessment = risk.evaluate(in_bed=in_bed, duration=self.duration(), wake_count=memory["wake_count"],
                                        history=memory["history"], light=self.world.area_light,
                                        hour=(BASE + timedelta(seconds=self.world.time)).hour, **extra)
        self.assessment["occurred_at"] = timestamp(self.world.time)
        self.assessment["evidence"] = memory
        if self.light_room:
            self.assessment.update(room=self.light_room, room_label=APARTMENT['rooms'][self.light_room]['label'])
        self.session["current_risk"] = self.assessment["total"]
        self.session["peak"] = max(self.session["peak"], self.assessment["total"])
        self.repo.assessment(self.id, self.session["id"], self.assessment)
        self.log(kind, f"{self.assessment['total']}分 · {self.assessment['reason']}", output=self.assessment)

    def _log_tool_care_event(self, action, result):
        tool = action['tool']
        purpose = action.get('purpose', 'initial')
        if result['status'] == 'failed':
            self.record_care_log('L3', 'tool_failed', f"设备异常 · {result['message']}", detail={'action': action, 'result': result})
            return
        if tool == 'notify_family' or purpose == 'escalation':
            self.record_care_log('L3', 'care_action', f"升级处置 · {result['message']}", detail={'action': action, 'result': result})
        else:
            prefix = '主动照明' if tool == 'turn_on_light' else '语音提醒'
            self.record_care_log('L2', 'care_action', f"{prefix} · {result['message']}", detail={'action': action, 'result': result})

    def decide(self):
        if self.world.autonomous and self.observed_actor()['state'] in ('returning', 'lyingDown'):
            return  # Observe return progress before sending another intervention.
        failed = self.session.get('failed_tools', [])
        actions = policy.select(in_bed=False, light=self.world.area_light, risk=self.assessment["total"],
                                duration=self.duration(), succeeded=self.session['succeeded'] + failed,
                                light_room=self.light_room)
        observing = not actions and not (self.session['succeeded'] or failed)
        self.log("策略选择", "、".join(a["reason"] for a in actions) if actions else
                 "当前条件未触发护理动作，保持观察，暂不打扰" if observing else "继续观察；已成功动作不重复执行",
                 output={"policy_version": policy.VERSION, "actions": actions, "decision": "observe" if observing else "intervene" if actions else "continue_observation"})
        changed = False
        for action in actions:
            key = action_key(action['tool'], action['purpose'], action.get('room'))
            old_light = self.world.area_light
            result = self.tools.execute(action, self.world)
            self.repo.action(self.id, self.session["id"], key, {"action": action, "result": result, "time": self.world.time})
            self.log("工具成功" if result["status"] == "succeeded" else "工具失败", result["message"], output={"action": action, "result": result}, status=result["status"])
            self._log_tool_care_event(action, result)
            if result["status"] == "failed":
                if self.world.autonomous:
                    self.session.setdefault('failed_tools', []).append(key)
                    continue
                self.session["status"] = "needs_attention"
                self.world.paused = True
                self.log("需要处理", "动作失败，已暂停本轮仿真；重置后可重新验证", status="failed")
                return
            self.session["succeeded"].append(key)
            changed |= old_light != self.world.area_light
        if changed:
            self.assess("环境再评估")

    def complete_return(self):
        self.assess('反馈再评估', in_bed=True)
        self.session.update(status='completed', ended_at=timestamp(self.world.time))
        self.next_check = None
        self.log('任务完成', f"确认回床，当前离床风险0；本轮峰值{self.session['peak']}")
        self.record_care_log(
            'L1', 'returned_to_bed',
            f"回床确认 · 老人返回床位躺卧，本轮峰值风险 {self.session['peak']} 分，当前归零",
            detail={'peak': self.session['peak'], 'feedback_source': self.session.get('feedback_source')},
            risk_score=0,
        )

    def _record_behavior_tier(self, event):
        behavior = event['behavior']
        reason = event.get('reason', behavior)
        if behavior in ('doorway_arrival', 'looking'):
            self.record_care_log('L3', 'doorway_alert', f"高危预警 · {reason}", detail=event)
        elif behavior == 'standing_still':
            self.record_care_log('L2', 'standing_still', f"异常停滞 · {reason}", detail=event)
        elif behavior == 'return_interrupted':
            self.record_care_log('L2', 'return_interrupted', f"行为变化 · {reason}", detail=event)
        elif behavior == 'bed_exit':
            level = 'L2' if (not self.world.area_light or self.assessment['total'] >= 31) else 'L1'
            self.record_care_log(level, 'bed_exit', f"离床事件 · {reason}", detail=event)
        elif behavior == 'room_entered':
            room = event.get('room')
            level = 'L3' if room == 'entry' else ('L2' if not self.world.area_light else 'L1')
            self.record_care_log(level, 'room_entered', f"区域切换 · {reason}", detail=event)
        elif behavior in ('drinking', 'seated', 'using_bathroom'):
            self.record_care_log('L1', 'activity', f"日常行为 · {reason}", detail=event)

    def handle_observation(self, event):
        behavior = event["behavior"]
        if behavior in ("returning", "returned_to_bed"):
            event = {**event, "feedback_source": self.world.return_source}
            if self.session:
                self.session["feedback_source"] = self.world.return_source
        elif behavior == 'return_interrupted' and self.session and self.session['status'] == 'waiting_feedback':
            self.session['feedback_source'] = None
        if behavior == "bed_exit":
            self.session = {"id": str(uuid4()), "status": "waiting_feedback", "out_since": self.world.time,
                            "peak": 0, "current_risk": None, "succeeded": [], "ended_at": None, "feedback_source": None,
                            "recorded_at": datetime.now(timezone.utc).isoformat(timespec='seconds')}
            self.next_check = self.world.time + 120
        self.repo.behavior(self.id, str(uuid4()), behavior, self.world.time, event)
        self.log("离床事件" if behavior == "bed_exit" else "回床事件" if behavior == "returned_to_bed" else "行为观察", event["reason"], output=event)
        if behavior != 'returned_to_bed':
            self._record_behavior_tier(event)
        if self.world.autonomous and behavior == 'returned_to_bed' and self.session and self.session['status'] == 'waiting_feedback':
            self.llm_generation += 1
            if self.is_llm:
                self.llm.update(status='completed', pending=False)
            self.complete_return()
            return
        if self.is_llm:
            if self.session and self.session['status'] == 'waiting_feedback':
                if behavior == 'bed_exit':
                    self.llm.update(calls=0, tokens=0, decision=None, input_tokens=0, output_tokens=0, cached_input_tokens=0, usage_partial=False, cache_reported=False)
                if behavior in ('room_entered', 'return_interrupted'):
                    self.llm_generation += 1
                if behavior in ('bed_exit', 'returned_to_bed', 'doorway_arrival', 'room_entered', 'return_interrupted') or (
                        self.world.is_apartment and behavior in CARE_ACTIVITY_EVENTS) or (
                        self.options.get('resident_mode') == 'llm' and behavior == 'seated'):
                    self.queue_llm(behavior)
            return
        if behavior == "bed_exit":
            self.log("检查目标", "检查本夜起床频率、历史偏离与灯光环境")
            memory = self.repo.memory(self.id, self.world.time)
            history = memory['history']
            baseline = f"近{history['nights']}夜均值{history['mean']}次" if history['mean'] is not None else '历史样本不足'
            self.log("记忆查询", f"本夜{memory['wake_count']}次，{baseline}", output=memory)
            self.log_environment()
            self.assess("风险评估")
            self.decide()
        elif behavior == "returned_to_bed" and self.session and self.session["status"] == "waiting_feedback":
            self.complete_return()
        elif self.session and self.session["status"] == "waiting_feedback" and behavior in (
                "standing", "walking", "returning", "drinking", "seated", "looking", "room_entered", "using_bathroom",
                "standing_still", "return_interrupted"):
            if behavior == 'room_entered':
                self.log_environment()
            self.assess("行为再评估")
            self.decide()

    def _maybe_record_routine_heartbeat(self):
        """Record a lightweight L0 heartbeat every 2 simulated minutes when quiet/steady."""
        if not self.world.started or self.world.paused or self.world.terminated:
            return
        if self.world.time - self.last_care_log_at < ROUTINE_LOG_INTERVAL:
            return
        posture = self.world.actor['state']
        room = self.world.current_room if self.world.is_apartment else 'bedroom'
        room_label = APARTMENT['rooms'][room]['label'] if self.world.is_apartment and room in APARTMENT['rooms'] else '卧室'
        posture_text = POSTURE_LABELS.get(posture, posture)
        if posture == 'lying':
            summary = f"常规巡检 · 在{room_label}{posture_text}，感应垫与毫米波雷达状态平稳，无异常动作"
            score = 0
        else:
            light_text = '照明已开启' if self.world.area_light else '照明关闭'
            summary = f"常规巡检 · 在{room_label}{posture_text}，{light_text}，持续平稳观察中"
            score = self.assessment['total']
        self.record_care_log('L0', 'routine_heartbeat', summary, detail={'interval_seconds': ROUTINE_LOG_INTERVAL}, risk_score=score)
        self.log('常规巡检', summary, output={'level': 'L0', 'room': room, 'room_label': room_label, 'posture': posture, 'risk': score}, attach_session=False)

    def advance(self, dt):
        if not self.world.autonomous and self.is_llm and (self.llm_busy or self.llm.get('pending')):
            return
        before = self.world.actor.copy()
        old_time = self.world.time
        self.world.advance(dt)
        if old_time == self.world.time:
            return
        self.observe_transition(before)
        self._maybe_record_routine_heartbeat()
        if self.session and self.session["status"] == "waiting_feedback":
            if self.world.is_apartment and self.world.actor['state'] == 'standing' and not self.observed_at['standing_noted']:
                seconds = self.observed_durations()['posture_seconds']
                if seconds >= STILL_CHECK_SECONDS:
                    self.observed_at['standing_noted'] = True
                    room = self.world.current_room
                    label = APARTMENT['rooms'][room]['label']
                    self.handle_observation({'behavior': 'standing_still', 'room': room, 'room_label': label,
                                             'seconds': seconds, 'reason': f'老人在{label}持续站立 {seconds} 秒'})
                    if self.world.paused:
                        self.version += 1
                        return
            if self.is_llm:
                if self.next_check is not None and self.world.time >= self.next_check and not self.llm_busy and not self.llm.get('pending'):
                    self.queue_llm('followup_due')
                self.version += 1
                return
            escalation_due = self.duration() >= 300 and "notify_family:escalation" not in self.session["succeeded"]
            if self.world.time >= self.next_check or escalation_due:
                self.log("观察计时", f"离床{int(self.duration())}秒，重新检查")
                self.assess("计时再评估")
                self.decide()
                if self.world.time >= self.next_check:
                    self.next_check += 120
        self.version += 1

    def observe_transition(self, before):
        actor = self.world.actor
        state = actor['state']
        if before['state'] != state:
            self.observed_at.update(posture=self.world.time, standing_noted=False, motion_seen=False)
        events = observation.observe(before, actor, self.world.layout_id)
        if self.world.is_apartment and state in MOVING and not self.observed_at['motion_seen'] and (
                before['x'] != actor['x'] or before['z'] != actor['z']):
            self.observed_at.update(posture=self.world.time, motion_seen=True)
            reason = '老人已迈步，开始行走' if state == 'walking' else '老人已向床边移动，等待回床确认'
            events.insert(0, {'behavior': state, 'room': self.world.current_room, 'reason': reason})
        for event in events:
            if event['behavior'] == 'room_entered':
                self.observed_at['room'] = self.world.time
            self.handle_observation(event)

    def use_rule_care(self, message):
        self.llm_generation += 1
        self.llm.update(status='fallback', pending=False)
        self.world.paused = False
        self.log('模式切换', message)
        if self.session and self.session['status'] == 'waiting_feedback':
            if self.world.actor['state'] == 'lying':
                self.complete_return()
            else:
                self.assess('规则再评估')
                self.decide()
                self.next_check = self.world.time + 120
        self.version += 1

    def command(self, name, value=None):
        if self.retired:
            raise ValueError("该演示已重置，请使用新的演示")
        if self.world.terminated:
            raise ValueError('演示已终止，请开始新演示')
        if name == 'end_demo':
            self.world.terminated = self.world.paused = True
            self.llm_generation += 1
            self.resident_generation += 1
            self.llm.update(status='idle', pending=False, error=None)
            self.next_check = None
            if self.session and self.session['status'] == 'waiting_feedback':
                self.session.update(status='interrupted', ended_at=timestamp(self.world.time))
            self.log('终止演示', '用户终止模拟，已保存当前干预记录')
            self.version += 1
            return
        if name == 'start_demo':
            if self.world.started:
                raise ValueError('演示已经开始')
            self.world.paused = False
            self.last_care_log_at = self.world.time
            if self.world.autonomous:
                self.world.started = True
                if self.world.resident_mode == 'llm':
                    self.world.resident.next_decision = self.world.time
                self.log('开始演示', f'开始对 {self.elder_name} 进行夜间持续监护')
                self.record_care_log('L0', 'routine_heartbeat', f'开始监护 · {self.elder_name}当前在卧室在床休息，进入夜间分级巡检模式', risk_score=0)
                if self.world.is_apartment:
                    resident = self.world.resident
                    self.log('仿真初始需求', '本轮老人仿真的起始身体状态',
                             output={'vary_initial_needs': self.world.vary_initial_needs, 'thirst': resident.thirst,
                                     'fatigue': resident.fatigue, 'bathroom_need': resident.bathroom_need},
                             attach_session=False)
                self.version += 1
                return
            name = 'rise'
        if self.world.autonomous and name in ('rise', 'walk', 'stop', 'return'):
            raise ValueError('自主场景的老人行为由仿真自行决定')
        if self.session and self.session["status"] == "needs_attention" and name != "pause":
            raise ValueError("动作失败后请重置演示")
        before = self.world.actor.copy()
        if name == 'retry_llm':
            if not self.is_llm or self.llm['status'] != 'error':
                raise ValueError('当前没有可重试的模型异常')
            self.world.paused = False
            self.queue_llm('retry')
            self.version += 1
            return
        if name == 'use_rules':
            self.use_rule_care('用户将护理 Agent 切换至规则模式')
            return
        if (self.llm_busy or self.llm.get('pending')) and name not in ('pause', 'resume', 'speed'):
            raise ValueError('智能体正在决策，请等待完成后再输入行为')
        if name == "pause":
            self.world.paused = True
            self.llm_generation += 1
            self.resident_generation += 1
        elif name == "resume":
            if self.is_llm and self.llm['status'] == 'error':
                raise ValueError('请使用重试模型或回退规则模式处理异常')
            self.world.paused = False
        elif name == "speed":
            if value not in (1, 10):
                raise ValueError("速度仅支持1或10")
            self.world.speed = value
        else:
            if self.world.paused:
                raise ValueError("请先继续仿真")
            {"rise": self.world.rise, "walk": self.world.walk, "stop": self.world.stop, "return": self.world.return_to_bed}[name]()
        self.log("仿真操作", {"rise": "开始起身，等待动作完成", "walk": "前往门口", "stop": "停留", "return": "返回床上", "pause": "暂停", "resume": "继续", "speed": f"速度设为{value}倍"}[name])
        self.observe_transition(before)
        self.version += 1

    def snapshot(self):
        memory = self.repo.memory(self.id, self.world.time)
        session = self.session
        statuses = {"waiting_feedback": "等待反馈", "completed": "本轮干预完成", "needs_attention": "执行失败，请重置", "interrupted": "演示已中止"}
        return {"run_id": self.id, "elder_id": self.elder_id, "elder_name": self.elder_name,
                "elder_profile": self.elder_profile, "anchor_date": self.anchor_date,
                "scene": self.scene, "epoch": self.epoch, "version": self.version, "seq": self.seq, "time": self.world.time,
                "occurred_at": timestamp(self.world.time), "actor": self.world.actor.copy(), "targets": [p.copy() for p in self.world.targets],
                "light": self.world.light, "paused": self.world.paused, "speed": self.world.speed, "started": self.world.started,
                'terminated': self.world.terminated, 'room_objects': self.world.objects if self.world.autonomous else {},
                'layout_id': self.world.layout_id, 'current_room': self.world.current_room,
                'area_light': self.world.area_light, 'lights': self.world.lights,
                "count": memory["wake_count"], "history": memory["history"], "risk": self.assessment["total"],
                "assessment": self.assessment, "peak": session["peak"] if session else 0,
                "session": statuses[session["status"]] if session else "待触发", "session_status": session["status"] if session else "idle",
                "session_id": session["id"] if session else None, "outSince": session["out_since"] if session and session["status"] not in ('completed', 'interrupted') else None,
                "feedback_source": session.get("feedback_source") if session else None,
                "next_check": self.next_check, "retired": self.retired,
                'resident_llm': self.resident_llm.copy() if self.options.get('resident_mode') == 'llm' else None,
                'effective_mode': 'llm' if self.is_llm else 'rule', 'llm': {**self.llm, 'busy': self.llm_busy}, "options": self.options.copy()}

    @property
    def is_llm(self):
        return self.options.get('mode') == 'llm' and self.llm['status'] != 'fallback'

    def queue_llm(self, trigger):
        self.llm.update(pending=True, status='queued', trigger=trigger, error=None)
