"""Pure, versioned demonstration scoring with optional spatial/behavioral risk factors."""
VERSION = "demo-risk-v1"


def evaluate(*, in_bed, duration, wake_count, history, light, hour,
             room=None, posture=None, posture_seconds=0, wandering_risk=False):
    if in_bed:
        return {"total": 0, "level": "低", "factors": [], "rule_version": VERSION,
                "reason": "回床终态已确认，本轮离床风险归零"}
    mean = history["mean"]
    diff = wake_count - mean if mean is not None else 0
    rows = [
        ("behavior", "床外行为", 20, "当前未回床"),
        ("night", "深夜时段", 10 if hour >= 22 or hour < 6 else 0, f"当前小时 {hour}"),
        ("duration", "离床时长", 20 if duration >= 300 else 10 if duration >= 120 else 5 if duration >= 60 else 0, f"持续 {int(duration)} 秒"),
        ("frequency", "本夜频率", 15 if wake_count >= 3 else 5 if wake_count == 2 else 0, f"本夜 {wake_count} 次"),
        ("history", "历史偏离", 10 if diff >= 2 else 5 if diff >= 1 else 0, f"近 {history['nights']} 夜均值 {mean}" if mean is not None else "历史不足3夜，不计此项"),
        ("darkness", "黑暗环境", 0 if light else 10, "灯已打开" if light else "灯关闭"),
    ]
    if room is not None:
        if room == 'entry' or posture == 'looking':
            score = 20 if wandering_risk else 15
            rows.append(("doorway_wandering", "入户门防走失风险", score,
                         "高危防走失对象夜间靠近入户门" if wandering_risk else "深夜在玄关或入户门附近停留"))
        elif room == 'bathroom' and posture_seconds >= 120:
            rows.append(("bathroom_stay", "卫生间久留风险", 10, f"在卫生间停留已达 {int(posture_seconds)} 秒"))
        if posture == 'standing' and posture_seconds >= 20:
            rows.append(("standing_still", "原地停滞异常", 10, f"原地持续站立 {int(posture_seconds)} 秒"))
    total = min(100, sum(row[2] for row in rows))
    return {"total": total, "level": "低" if total <= 30 else "中" if total <= 60 else "高" if total <= 80 else "很高",
            "factors": [{"code": c, "label": l, "score": s, "reason": r} for c, l, s, r in rows],
            "rule_version": VERSION, "reason": "按状态、区域、历史、环境和持续时间评估"}
