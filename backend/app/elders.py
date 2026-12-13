"""Elder profile definitions, built-in personas, and validation schemas."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class ElderDefinition(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=32)
    age: int = Field(ge=50, le=110, default=78)
    gender: Literal['男', '女'] = '男'
    room_no: str = Field(default='302 室 · 适老化一居室', max_length=40)
    health_tags: list[str] = Field(default_factory=list, max_length=8)
    personality: str = Field(min_length=2, max_length=300)
    care_notes: str = Field(min_length=2, max_length=300)
    emergency_contact: str = Field(default='', max_length=80)
    baseline_wakes: float = Field(ge=0, le=8, default=1.2)
    dark_caution: int = Field(ge=0, le=100, default=75)
    reminder_sensitivity: int = Field(ge=0, le=100, default=60)
    wandering_risk: bool = False
    cane_default: bool = True


BUILT_IN_ELDERS = [
    {
        'id': 'E001',
        'built_in': True,
        'name': '张建国',
        'age': 78,
        'gender': '男',
        'room_no': '302 室 · 适老化一居室',
        'health_tags': ['夜尿频繁', '畏暗防跌倒', '轻度高血压'],
        'personality': '作息比较规律，夜里常因口渴或尿意起床；对黑暗比较顾虑，看到走廊或房间亮起暖灯后会明显安心；脾气温和，听到贴心的语音提醒通常会听从并尽快回床。',
        'care_notes': '优先保障卧室、走廊与卫生间夜间照明；单夜离床超过2次需关注是否口渴或尿频，温声提醒注意地面防滑。',
        'emergency_contact': '张明（儿子）· 138****5201',
        'baseline_wakes': 1.4,
        'dark_caution': 78,
        'reminder_sensitivity': 68,
        'wandering_risk': False,
        'cane_default': True,
    },
    {
        'id': 'E002',
        'built_in': True,
        'name': '李桂兰',
        'age': 82,
        'gender': '女',
        'room_no': '305 室 · 适老化一居室',
        'health_tags': ['轻度认知障碍', '夜间游走防走失', '入户门重点监护'],
        'personality': '夜里醒来后容易记错时间、感到莫名不安，有时会在客厅兜圈子或走到玄关查看入户门想出门看看；性格有点执拗，需要耐心安抚式的语音引导才愿意回床。',
        'care_notes': '重点关注玄关与入户门动向，一旦接近入户门或长时间未回床须立即温和安抚劝返，必要时升级通知家属。',
        'emergency_contact': '陈芳（女儿）· 139****8816',
        'baseline_wakes': 1.8,
        'dark_caution': 50,
        'reminder_sensitivity': 42,
        'wandering_risk': True,
        'cane_default': True,
    },
    {
        'id': 'E003',
        'built_in': True,
        'name': '王秀英',
        'age': 75,
        'gender': '女',
        'room_no': '308 室 · 适老化一居室',
        'health_tags': ['膝关节退变', '步态偏慢', '喜起夜喝温水'],
        'personality': '头脑清楚，夜里容易口干喜欢去厨房喝几口温水，走几步后习惯在客厅沙发歇一会儿再回卧室；不喜欢被过度催促，柔和的灯光陪伴比频繁广播更让她舒心。',
        'care_notes': '正常起夜喝水与短暂坐歇以照明辅助和安静观察为主，减少打扰；重点关注原地久站或卫生间滞留超时。',
        'emergency_contact': '王强（儿子）· 136****3309',
        'baseline_wakes': 1.0,
        'dark_caution': 70,
        'reminder_sensitivity': 76,
        'wandering_risk': False,
        'cane_default': True,
    },
]

DEFAULT_ELDER_ID = 'E001'
BUILT_IN_ELDER_MAP = {item['id']: item for item in BUILT_IN_ELDERS}


def elder_prompt_summary(profile: dict) -> str:
    tags = '、'.join(profile.get('health_tags') or []) or '常规老年看护'
    return (
        f"姓名：{profile['name']}，{profile['age']}岁，{profile['gender']}；"
        f"健康标签：{tags}；性格习惯：{profile['personality']}"
    )


def care_profile_summary(profile: dict) -> dict:
    """Safe observable profile facts shared with the Care Agent."""
    return {
        'elder_id': profile['id'],
        'name': profile['name'],
        'age': profile['age'],
        'health_tags': profile.get('health_tags') or [],
        'care_notes': profile.get('care_notes', ''),
        'wandering_risk': bool(profile.get('wandering_risk')),
    }
