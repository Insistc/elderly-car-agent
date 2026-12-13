"""Pure policy returns a plan; tool implementations own the side effects."""
from .tools import action_key

VERSION = "demo-policy-v1"


def select(*, in_bed, light, risk, duration, succeeded, light_room=None):
    if in_bed:
        return []
    actions = []
    if not light and action_key('turn_on_light', 'initial', light_room) not in succeeded:
        action = {"tool": "turn_on_light", "purpose": "initial", "reason": "改善当前黑暗环境"}
        if light_room:
            action['room'] = light_room
        actions.append(action)
    if risk >= 31 and "voice_reminder:initial" not in succeeded:
        actions.append({"tool": "voice_reminder", "purpose": "initial", "reason": "风险达到提醒阈值"})
    if duration >= 300 and "voice_reminder:escalation" not in succeeded:
        actions.append({"tool": "voice_reminder", "purpose": "escalation", "reason": "离床达到5分钟，追加提醒"})
    if risk >= 81 or duration >= 300:
        if "notify_family:escalation" not in succeeded:
            actions.append({"tool": "notify_family", "purpose": "escalation", "reason": "风险很高或离床达到5分钟"})
    return actions
