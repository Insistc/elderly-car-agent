"""Replace this adapter to connect real devices later."""

from .floorplan import APARTMENT


def action_key(tool, purpose, room=None):
    key = f'{tool}:{purpose}'
    return f'{key}:{room}' if room else key


class SimulatedTools:
    def execute(self, action, world):
        name = action["tool"]
        if name == "turn_on_light":
            room = action.get('room')
            label = APARTMENT['rooms'][room]['label'] if room else '卧室'
            location = {'room': room, 'room_label': label} if room else {}
            if world.fail_light:
                message = f'模拟{label}开灯失败，灯保持原状' if room else '模拟开灯失败，灯保持原状'
                return {"status": "failed", "message": message, "light": world.area_light, **location}
            world.turn_on_light(room)
            return {"status": "succeeded", "message": f"{label}灯已打开", "light": True, **location}
        if name == "voice_reminder":
            speech = (action.get('speech') or '').strip() or None
            world.receive_reminder(speech=speech)
            msg = f"音箱播报：“{speech}”" if speech else "提醒已发送至模拟居民，等待行为反馈"
            return {"status": "succeeded", "message": msg, **({'speech': speech} if speech else {})}
        if name == "notify_family":
            return {"status": "succeeded", "message": "模拟通知家属已记录，未发送外部消息"}
        raise ValueError("未知工具")
