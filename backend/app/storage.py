"""SQLite run isolation, checkpoints, elder profiles, tiered care logs, and evidence."""
import json
import sqlite3
from datetime import date as date_cls, datetime, timedelta, timezone
from pathlib import Path

from .elders import BUILT_IN_ELDER_MAP, BUILT_IN_ELDERS, DEFAULT_ELDER_ID

TZ_CN = timezone(timedelta(hours=8))
BASE = datetime(2026, 9, 15, 23, 48, 8, tzinfo=TZ_CN)

LEVEL_LABELS = {
    'L0': '常规巡检',
    'L1': '日常行为',
    'L2': '风险关注',
    'L3': '高危预警',
}


def timestamp(seconds):
    return (BASE + timedelta(seconds=seconds)).isoformat(timespec="milliseconds")


def anchor_timestamp(anchor_date: str | None, seconds: float) -> tuple[str, str, str]:
    """Map simulation elapsed seconds onto a concrete calendar date starting at 23:48:08."""
    if anchor_date:
        y, m, d = (int(part) for part in anchor_date.split('-'))
        start = datetime(y, m, d, 23, 48, 8, tzinfo=TZ_CN)
    else:
        today = datetime.now(TZ_CN).date()
        start = datetime(today.year, today.month, today.day, 23, 48, 8, tzinfo=TZ_CN)
    dt = start + timedelta(seconds=seconds)
    return dt.isoformat(timespec='seconds'), dt.date().isoformat(), dt.strftime('%H:%M:%S')


def night_start(seconds):
    now = BASE + timedelta(seconds=seconds)
    start = now.replace(hour=20, minute=0, second=0, microsecond=0)
    return start - timedelta(days=1) if now.hour < 20 else start


def _normalize_hms(value: str | None, *, end=False) -> str | None:
    if not value:
        return None
    parts = value.strip().split(':')
    if len(parts) == 2:
        return f"{parts[0].zfill(2)}:{parts[1].zfill(2)}:{'59' if end else '00'}"
    if len(parts) == 3:
        return f"{parts[0].zfill(2)}:{parts[1].zfill(2)}:{parts[2].zfill(2)}"
    return value


class Repository:
    def __init__(self, path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, state TEXT NOT NULL, retired INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS traces(run_id TEXT, seq INTEGER, session_id TEXT, time REAL, payload TEXT, PRIMARY KEY(run_id,seq));
        CREATE TABLE IF NOT EXISTS behavior_events(event_id TEXT PRIMARY KEY,run_id TEXT,behavior TEXT,occurred_at TEXT,payload TEXT);
        CREATE TABLE IF NOT EXISTS history_nights(run_id TEXT,night TEXT,count INTEGER,PRIMARY KEY(run_id,night));
        CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,run_id TEXT,status TEXT,payload TEXT);
        CREATE TABLE IF NOT EXISTS assessments(id INTEGER PRIMARY KEY,run_id TEXT,session_id TEXT,payload TEXT);
        CREATE TABLE IF NOT EXISTS actions(run_id TEXT,session_id TEXT,action_key TEXT,payload TEXT,PRIMARY KEY(run_id,session_id,action_key));
        CREATE TABLE IF NOT EXISTS commands(run_id TEXT,request_id TEXT,operation TEXT,result_run TEXT,PRIMARY KEY(run_id,request_id));
        CREATE TABLE IF NOT EXISTS scene_library(id TEXT PRIMARY KEY, definition TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS elders(id TEXT PRIMARY KEY, definition TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS care_logs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            elder_id TEXT NOT NULL,
            elder_name TEXT NOT NULL,
            run_id TEXT,
            session_id TEXT,
            occurred_at TEXT NOT NULL,
            log_date TEXT NOT NULL,
            log_time TEXT NOT NULL,
            level TEXT NOT NULL,
            level_label TEXT NOT NULL,
            trigger_type TEXT NOT NULL,
            room TEXT,
            room_label TEXT,
            posture TEXT,
            risk_score INTEGER NOT NULL DEFAULT 0,
            summary TEXT NOT NULL,
            detail TEXT,
            source TEXT NOT NULL DEFAULT 'live'
        );
        CREATE INDEX IF NOT EXISTS idx_care_logs_elder_date_time ON care_logs(elder_id, log_date, log_time);
        ''')
        self._ensure_elders()
        self._ensure_seed_care_logs()
        self.db.commit()

    def _ensure_elders(self):
        for profile in BUILT_IN_ELDERS:
            exists = self.db.execute('SELECT 1 FROM elders WHERE id=?', (profile['id'],)).fetchone()
            if not exists:
                self.db.execute('INSERT INTO elders VALUES(?,?)',
                                (profile['id'], json.dumps(profile, ensure_ascii=False)))

    def _ensure_seed_care_logs(self):
        existing = self.db.execute("SELECT COUNT(*) FROM care_logs WHERE source='seed'").fetchone()[0]
        if existing > 0:
            return
        today = datetime.now(TZ_CN).date()
        # Seed 3 days of realistic tiered nighttime logs for all 3 built-in elders
        scripts = {
            'E001': [
                # (day_offset, HH:MM:SS, level, trigger, room, room_label, posture, risk, summary, detail)
                (1, '23:50:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，呼吸与离床垫状态平稳', None),
                (1, '23:52:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，无异常动作', None),
                (1, '23:54:12', 'L1', 'bed_exit', 'bedroom', '卧室', 'standing', 35, '检测到离床 · 在卧室起身站立，当前照明关闭', {'wake_count': 1}),
                (1, '23:54:15', 'L2', 'care_action', 'bedroom', '卧室', 'standing', 25, '主动照明 · 已打开卧室床头柔光夜灯与床底灯带，风险降至 25 分', {'tool': 'turn_on_light', 'room': 'bedroom'}),
                (1, '23:54:40', 'L1', 'room_entered', 'hall', '走廊', 'walking', 30, '行为跟踪 · 进入走廊，踢脚感应夜灯已联动亮起', {'tool': 'turn_on_light', 'room': 'hall'}),
                (1, '23:55:10', 'L1', 'activity', 'bathroom', '卫生间', 'using_bathroom', 25, '日常行为 · 进入卫生间如厕，跌倒检测雷达正常运行', None),
                (1, '23:57:05', 'L1', 'returned_to_bed', 'bedroom', '卧室', 'lying', 0, '回床确认 · 老人自主返回卧室躺卧，本次离床闭环结束', {'feedback_source': 'spontaneous'}),
                (1, '23:59:05', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
                (0, '01:12:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，无异常动作', None),
                (0, '01:14:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，无异常动作', None),
                (0, '01:15:30', 'L2', 'bed_exit', 'bedroom', '卧室', 'standing', 65, '频繁离床 · 本夜第 3 次离床且高于近 7 夜均值（1.4 次）', {'wake_count': 3}),
                (0, '01:15:35', 'L2', 'care_action', 'bedroom', '卧室', 'standing', 55, '柔声提醒 · 开灯并语音播报：“张爷爷，夜深了注意防滑，喝完水早点回床休息”', {'tool': 'voice_reminder', 'speech': '张爷爷，夜深了注意防滑，喝完水早点回床休息'}),
                (0, '01:17:18', 'L1', 'returned_to_bed', 'bedroom', '卧室', 'lying', 0, '回床确认 · 响应语音提醒返回床位，风险归零', {'feedback_source': 'simulated_reminder'}),
                (2, '00:22:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
                (2, '00:24:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
            ],
            'E002': [
                (1, '23:46:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，各项传感器正常', None),
                (1, '23:48:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，无异常动作', None),
                (1, '23:50:22', 'L1', 'bed_exit', 'bedroom', '卧室', 'standing', 40, '检测到离床 · 在卧室起身，启动夜间防走失重点关注', {'wake_count': 2}),
                (1, '23:51:15', 'L2', 'room_entered', 'living', '客餐厅', 'walking', 45, '行为跟踪 · 进入客餐厅缓慢踱步，已开启落地灯照明', {'tool': 'turn_on_light', 'room': 'living'}),
                (1, '23:52:08', 'L3', 'doorway_alert', 'entry', '玄关', 'looking', 78, '高危预警 · 深夜靠近入户门停留查看，门磁预警已激活', {'wandering_risk': True}),
                (1, '23:52:14', 'L3', 'care_action', 'entry', '玄关', 'looking', 78, '安抚劝返 · 播报安抚语音：“李奶奶，现在是深夜外面很黑，咱们先回屋休息吧”', {'tool': 'voice_reminder', 'speech': '李奶奶，现在是深夜外面很黑，咱们先回屋休息吧'}),
                (1, '23:55:40', 'L3', 'care_action', 'entry', '玄关', 'standing', 85, '升级通知 · 离床超时未回床，已向紧急联系人陈芳推送家属预警', {'tool': 'notify_family'}),
                (0, '00:40:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
                (0, '00:42:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
                (0, '00:44:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
                (2, '01:05:10', 'L2', 'standing_still', 'hall', '走廊', 'standing', 52, '异常停滞 · 在走廊原地持续站立 24 秒，智能体介入开灯引导', None),
                (2, '01:07:35', 'L1', 'returned_to_bed', 'bedroom', '卧室', 'lying', 0, '回床确认 · 老人返回卧室躺卧，风险归零', {'feedback_source': 'simulated_reminder'}),
            ],
            'E003': [
                (1, '23:56:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
                (1, '23:58:00', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
                (0, '00:05:18', 'L1', 'bed_exit', 'bedroom', '卧室', 'standing', 30, '检测到离床 · 本夜首次起床，保持低打扰观察', {'wake_count': 1}),
                (0, '00:06:02', 'L1', 'activity', 'kitchen', '厨房', 'drinking', 25, '日常行为 · 在厨房饮水机旁喝温水，橱柜灯带已亮起', {'tool': 'turn_on_light', 'room': 'kitchen'}),
                (0, '00:07:12', 'L1', 'activity', 'living', '客餐厅', 'seated', 25, '日常行为 · 在客餐厅沙发坐下稍作休息，保持安静观察', None),
                (0, '00:09:12', 'L0', 'routine_heartbeat', 'living', '客餐厅', 'seated', 25, '常规巡检 · 在客餐厅平稳坐歇，灯光充足，无高危异常', None),
                (0, '00:10:45', 'L1', 'returned_to_bed', 'bedroom', '卧室', 'lying', 0, '回床确认 · 老人自主回床休息，本轮无需语音打扰', {'feedback_source': 'spontaneous'}),
                (0, '00:12:45', 'L0', 'routine_heartbeat', 'bedroom', '卧室', 'lying', 0, '常规巡检 · 在卧室在床安睡，状态平稳', None),
            ],
        }
        for elder_id, rows in scripts.items():
            name = BUILT_IN_ELDER_MAP[elder_id]['name']
            for offset, hms, level, trigger, room, room_label, posture, risk_score, summary, detail in rows:
                d = (today - timedelta(days=offset)).isoformat()
                occurred_at = f'{d}T{hms}+08:00'
                self.db.execute(
                    '''INSERT INTO care_logs(elder_id,elder_name,run_id,session_id,occurred_at,log_date,log_time,
                       level,level_label,trigger_type,room,room_label,posture,risk_score,summary,detail,source)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (elder_id, name, None, None, occurred_at, d, hms,
                     level, LEVEL_LABELS[level], trigger, room, room_label, posture, risk_score, summary,
                     json.dumps(detail, ensure_ascii=False) if detail else None, 'seed'),
                )

    def elders(self):
        items = [json.loads(row[0]) for row in self.db.execute('SELECT definition FROM elders ORDER BY rowid ASC')]
        counts = dict(self.db.execute('SELECT elder_id, COUNT(*) FROM care_logs GROUP BY elder_id').fetchall())
        alerts = dict(self.db.execute("SELECT elder_id, COUNT(*) FROM care_logs WHERE level IN ('L2','L3') GROUP BY elder_id").fetchall())
        for item in items:
            item['log_count'] = counts.get(item['id'], 0)
            item['alert_count'] = alerts.get(item['id'], 0)
        return items

    def elder(self, elder_id: str | None):
        eid = elder_id or DEFAULT_ELDER_ID
        row = self.db.execute('SELECT definition FROM elders WHERE id=?', (eid,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_elder(self, profile: dict):
        self.db.execute('INSERT INTO elders VALUES(?,?) ON CONFLICT(id) DO UPDATE SET definition=excluded.definition',
                        (profile['id'], json.dumps(profile, ensure_ascii=False)))
        self.commit()

    def delete_elder(self, elder_id: str):
        self.db.execute('DELETE FROM elders WHERE id=?', (elder_id,))
        self.commit()

    def add_care_log(self, *, elder_id: str, elder_name: str, run_id: str | None, session_id: str | None,
                     occurred_at: str, log_date: str, log_time: str, level: str, trigger_type: str,
                     room: str | None, room_label: str | None, posture: str | None,
                     risk_score: int, summary: str, detail: dict | None = None, source: str = 'live'):
        self.db.execute(
            '''INSERT INTO care_logs(elder_id,elder_name,run_id,session_id,occurred_at,log_date,log_time,
               level,level_label,trigger_type,room,room_label,posture,risk_score,summary,detail,source)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
            (elder_id, elder_name, run_id, session_id, occurred_at, log_date, log_time,
             level, LEVEL_LABELS.get(level, '常规巡检'), trigger_type, room, room_label, posture,
             int(risk_score or 0), summary,
             json.dumps(detail, ensure_ascii=False) if detail else None, source),
        )

    def care_logs(self, *, elder_id: str | None = None, log_date: str | None = None,
                  start_time: str | None = None, end_time: str | None = None,
                  level: str | None = None, limit: int = 50, offset: int = 0):
        where = ['1=1']
        args = []
        if elder_id:
            where.append('elder_id = ?')
            args.append(elder_id)

        s_hms = _normalize_hms(start_time, end=False)
        e_hms = _normalize_hms(end_time, end=True)

        if log_date:
            if s_hms and e_hms and s_hms > e_hms:
                # Overnight window e.g. 22:00 -> 06:00 spans log_date evening into next day morning
                next_day = (date_cls.fromisoformat(log_date) + timedelta(days=1)).isoformat()
                where.append('((log_date = ? AND log_time >= ?) OR (log_date = ? AND log_time <= ?))')
                args.extend([log_date, s_hms, next_day, e_hms])
            else:
                where.append('log_date = ?')
                args.append(log_date)
                if s_hms:
                    where.append('log_time >= ?')
                    args.append(s_hms)
                if e_hms:
                    where.append('log_time <= ?')
                    args.append(e_hms)
        else:
            if s_hms and e_hms and s_hms > e_hms:
                where.append('(log_time >= ? OR log_time <= ?)')
                args.extend([s_hms, e_hms])
            else:
                if s_hms:
                    where.append('log_time >= ?')
                    args.append(s_hms)
                if e_hms:
                    where.append('log_time <= ?')
                    args.append(e_hms)

        # Stats before level filter (so tabs/counters always show full breakdown for this elder+date+window)
        base_where = ' AND '.join(where)
        stat_rows = self.db.execute(
            f'SELECT level, COUNT(*) FROM care_logs WHERE {base_where} GROUP BY level',
            args,
        ).fetchall()
        stats = {'L0': 0, 'L1': 0, 'L2': 0, 'L3': 0}
        for lv, cnt in stat_rows:
            if lv in stats:
                stats[lv] = cnt

        if level == 'alerts':
            where.append("level IN ('L2', 'L3')")
        elif level == 'active':
            where.append("level IN ('L1', 'L2', 'L3')")
        elif level in LEVEL_LABELS:
            where.append('level = ?')
            args.append(level)

        full_where = ' AND '.join(where)
        total = self.db.execute(f'SELECT COUNT(*) FROM care_logs WHERE {full_where}', args).fetchone()[0]
        rows = self.db.execute(
            f'SELECT * FROM care_logs WHERE {full_where} ORDER BY log_date DESC, log_time DESC, id DESC LIMIT ? OFFSET ?',
            (*args, limit, offset),
        ).fetchall()

        date_query = 'SELECT DISTINCT log_date FROM care_logs WHERE elder_id = ? ORDER BY log_date DESC' if elder_id else \
                     'SELECT DISTINCT log_date FROM care_logs ORDER BY log_date DESC'
        dates = [r[0] for r in self.db.execute(date_query, (elder_id,) if elder_id else ()).fetchall()]

        items = []
        for row in rows:
            item = dict(row)
            item['detail'] = json.loads(item['detail']) if item['detail'] else None
            items.append(item)
        return {'items': items, 'total': total, 'stats': stats, 'available_dates': dates}

    def seed(self, run_id, prior_wakes=2, history_counts=(1,) * 7):
        for day, count in enumerate(history_counts, start=1):
            date = (BASE - timedelta(days=day)).date().isoformat()
            self.db.execute("INSERT INTO history_nights VALUES(?,?,?)", (run_id, date, count))
        for i in range(prior_wakes):
            time = f"{20 + i // 3:02d}:{10 + (i % 3) * 15:02d}:00"
            self.db.execute("INSERT INTO behavior_events VALUES(?,?,?,?,?)", (f"{run_id}:seed:{i}", run_id, "bed_exit", f"2026-09-15T{time}+08:00", '{"source":"seed"}'))

    def save(self, state):
        self.db.execute("INSERT INTO runs(id,state,retired) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state,retired=excluded.retired",
                        (state["run_id"], json.dumps(state, ensure_ascii=False), int(state["retired"])))

    def load(self, run_id):
        row = self.db.execute("SELECT state FROM runs WHERE id=?", (run_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def restore_active(self):
        return [json.loads(r[0]) for r in self.db.execute("SELECT state FROM runs WHERE retired=0")]

    def trace(self, run_id, seq, session_id, time, data):
        self.db.execute("INSERT INTO traces VALUES(?,?,?,?,?)", (run_id, seq, session_id, time, json.dumps(data, ensure_ascii=False)))

    def traces(self, run_id, after=0):
        return [json.loads(r[0]) for r in self.db.execute("SELECT payload FROM traces WHERE run_id=? AND seq>? ORDER BY seq", (run_id, after))]

    def scenes(self):
        return [json.loads(row[0]) for row in self.db.execute('SELECT definition FROM scene_library ORDER BY rowid DESC')]

    def scene(self, scene_id):
        row = self.db.execute('SELECT definition FROM scene_library WHERE id=?', (scene_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def save_scene(self, scene):
        self.db.execute('INSERT INTO scene_library VALUES(?,?) ON CONFLICT(id) DO UPDATE SET definition=excluded.definition',
                        (scene['id'], json.dumps(scene, ensure_ascii=False)))
        self.commit()

    def delete_scene(self, scene_id):
        self.db.execute('DELETE FROM scene_library WHERE id=?', (scene_id,))
        self.commit()

    def model_settings(self):
        row = self.db.execute("SELECT value FROM settings WHERE key='model'").fetchone()
        return json.loads(row[0]) if row else None

    def save_model_settings(self, settings):
        if settings is None:
            self.db.execute("DELETE FROM settings WHERE key='model'")
        else:
            self.db.execute("INSERT INTO settings VALUES('model',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (json.dumps(settings),))
        self.commit()

    def _elder_name(self, elder_id: str | None, fallback_name: str | None = None) -> str:
        if fallback_name:
            return fallback_name
        profile = self.elder(elder_id)
        return profile['name'] if profile else '张建国'

    def history_summary(self, row):
        session = json.loads(row['payload'])
        scene = json.loads(row['scene']) if row['scene'] else None
        elder_id = row['elder_id'] or DEFAULT_ELDER_ID
        elder_name = self._elder_name(elder_id, row['elder_name'])
        return {'id': row['id'], 'run_id': row['run_id'], 'elder_id': elder_id, 'elder_name': elder_name,
                'scene': scene, 'mode': row['mode'] or 'rule', 'status': row['outcome'],
                'recorded_at': session.get('recorded_at'), 'started_at': timestamp(session['out_since']),
                'ended_at': session.get('ended_at'), 'peak': session['peak'], 'risk': session.get('current_risk'),
                'feedback_source': session.get('feedback_source')}

    HISTORY_QUERY = '''
        SELECT s.id,s.run_id,s.payload,s.rowid AS sequence,
               coalesce(json_extract(r.state,'$.elder_id'), 'E001') AS elder_id,
               json_extract(r.state,'$.elder_name') AS elder_name,
               json_extract(r.state,'$.scene') AS scene,
               json_extract(r.state,'$.initial_options.mode') AS mode,
               CASE WHEN s.status='waiting_feedback' AND r.retired=1 THEN 'interrupted' ELSE s.status END AS outcome
        FROM sessions s JOIN runs r ON r.id=s.run_id
    '''

    def history(self, elder_id, scene, status, limit, offset, date=None):
        query = f'''FROM ({self.HISTORY_QUERY})
            WHERE (? IS NULL OR elder_id = ?)
              AND (? IS NULL OR instr(coalesce(json_extract(scene,'$.title'),'未命名场景'), ?) > 0
                             OR json_extract(scene,'$.id') = ?)
              AND (? IS NULL OR outcome = ?)
              AND (? IS NULL OR substr(coalesce(json_extract(payload,'$.recorded_at'),''), 1, 10) = ?)'''
        args = (elder_id, elder_id, scene, scene, scene, status, status, date, date)
        total = self.db.execute(f'SELECT COUNT(*) {query}', args).fetchone()[0]
        rows = self.db.execute(f'SELECT * {query} ORDER BY sequence DESC LIMIT ? OFFSET ?', (*args, limit, offset))
        return {'items': [self.history_summary(row) for row in rows], 'total': total}

    def history_detail(self, session_id):
        row = self.db.execute(f'{self.HISTORY_QUERY} WHERE s.id=?', (session_id,)).fetchone()
        if not row:
            return None
        record = self.history_summary(row)
        run = self.load(row['run_id'])
        entries = self.db.execute('SELECT payload FROM traces WHERE run_id=? AND session_id=? ORDER BY seq',
                                  (row['run_id'], session_id))
        options = run.get('initial_options', {}).copy()
        resident = run.get('world', {}).get('resident')
        if resident and 'seed' in resident:
            options['resident_seed'] = resident['seed']
        record.update(options=options, entries=[json.loads(entry[0]) for entry in entries])
        return record

    def behavior(self, run_id, event_id, behavior, seconds, payload):
        self.db.execute("INSERT OR IGNORE INTO behavior_events VALUES(?,?,?,?,?)", (event_id, run_id, behavior, timestamp(seconds), json.dumps(payload, ensure_ascii=False)))

    def memory(self, run_id, seconds):
        start = night_start(seconds)
        end = start + timedelta(hours=12)
        count = self.db.execute("SELECT COUNT(*) FROM behavior_events WHERE run_id=? AND behavior='bed_exit' AND occurred_at>=? AND occurred_at<?", (run_id, start.isoformat(), end.isoformat())).fetchone()[0]
        rows = list(self.db.execute("SELECT night,count FROM history_nights WHERE run_id=? AND night<? ORDER BY night DESC LIMIT 7", (run_id, start.date().isoformat())))
        mean = sum(r[1] for r in rows) / len(rows) if len(rows) >= 3 else None
        return {"wake_count": count, "night_id": start.date().isoformat(), "history": {"nights": len(rows), "mean": mean, "evidence": [dict(r) for r in rows]}}

    def session(self, run_id, session):
        self.db.execute("INSERT INTO sessions VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status,payload=excluded.payload", (session["id"], run_id, session["status"], json.dumps(session, ensure_ascii=False)))

    def assessment(self, run_id, session_id, result):
        self.db.execute("INSERT INTO assessments(run_id,session_id,payload) VALUES(?,?,?)", (run_id, session_id, json.dumps(result, ensure_ascii=False)))

    def action(self, run_id, session_id, key, result):
        self.db.execute("INSERT INTO actions VALUES(?,?,?,?)", (run_id, session_id, key, json.dumps(result, ensure_ascii=False)))

    def receipt(self, run_id, request_id):
        return self.db.execute("SELECT operation,result_run FROM commands WHERE run_id=? AND request_id=?", (run_id, request_id)).fetchone()

    def remember(self, run_id, request_id, operation, result_run):
        self.db.execute("INSERT INTO commands VALUES(?,?,?,?)", (run_id, request_id, operation, result_run))

    def commit(self):
        self.db.commit()

    def close(self):
        self.db.close()
