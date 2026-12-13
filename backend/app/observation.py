"""Convert observable motion transitions into semantic events; no response-mode access."""
from math import hypot

from .floorplan import APARTMENT, room_at


def observe(before: dict, after: dict, layout_id='bedroom') -> list[dict]:
    events = []
    old, new = before["state"], after["state"]
    apartment = layout_id == APARTMENT['id']
    room = None
    if apartment:
        previous_room = room_at(before['x'], before['z'])
        room = room_at(after['x'], after['z'])
        if room and previous_room and room != previous_room:
            label = APARTMENT['rooms'][room]['label']
            events.append({'behavior': 'room_entered', 'from_room': previous_room, 'room': room,
                           'room_label': label, 'reason': f'老人进入{label}'})
    if old == new:
        return events
    if apartment and old == 'returning' and new in ('standing', 'walking'):
        events.append({'behavior': 'return_interrupted', 'reason': '老人中途停止回床' if new == 'standing' else '老人改变方向，暂缓回床'})
    elif old == "rising" and new == "standing":
        events.append({"behavior": "bed_exit", "reason": "起身完成且到达床外落脚点"})
    elif old == "lyingDown" and new == "lying":
        events.append({"behavior": "returned_to_bed", "reason": "躺下动作完成，确认在床"})
    elif apartment and new in ("walking", "returning"):
        pass  # A position change, observed by Run, confirms the first step.
    elif new in ("standing", "walking", "returning", "lyingDown", "drinking", "seated", "looking", "using_bathroom"):
        reason = {"standing": "老人站立", "walking": "老人开始行走", "returning": "开始回床，尚未确认在床",
                  "lyingDown": "到达床边，开始躺下", "drinking": "老人到达桌旁并开始喝水", "seated": "老人坐在椅子上休息",
                  "looking": "老人在门边停下查看", "using_bathroom": "老人在卫生间停留"}[new]
        if apartment:
            reason = {'drinking': '老人在厨房台面旁喝水', 'seated': '老人坐在客餐厅沙发上休息',
                      'looking': '老人在入户门边停下查看'}.get(new, reason)
        if new == 'standing' and old == 'drinking':
            reason = '老人喝完水，重新站立'
        elif new == 'standing' and old == 'seated':
            reason = '老人从沙发上站起' if apartment else '老人从椅子上站起'
        elif new == 'standing' and old == 'using_bathroom':
            reason = '老人结束在卫生间的停留'
        events.append({"behavior": new, "reason": reason})
    access = APARTMENT['objects']['door']['access'] if apartment else {'x': 1.75, 'z': 1.25}
    already_at_door = old == 'looking' or (apartment and old == 'standing')
    if new in ('standing', 'looking') and not already_at_door and hypot(after['x'] - access['x'], after['z'] - access['z']) < .25:
        events.append({"behavior": "doorway_arrival", "reason": "到达入户门边" if apartment else "到达门口区域"})
    if room:
        for event in events:
            event.setdefault('room', room)
    return events
