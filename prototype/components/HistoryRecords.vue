<script setup>
import { computed, onMounted, ref, watch } from 'vue';
import RiskChart from './RiskChart.vue';
import { actionRows, formatTime, riskPoints } from '../workbench.js';

const props = defineProps({
  request: { type: Function, required: true },
  elders: { type: Array, default: () => [] },
  initialElderId: { type: String, default: 'E001' },
});

const tab = ref('logs');

// --- Tab 1: Tiered Care Logs ---
const logElder = ref(props.initialElderId || 'E001');
const logDate = ref('');
const startTime = ref('');
const endTime = ref('');
const logLevel = ref('');
const logItems = ref([]);
const logTotal = ref(0);
const logStats = ref({ L0: 0, L1: 0, L2: 0, L3: 0 });
const availableDates = ref([]);
const logPage = ref(1);
const logLoading = ref(false);
const logError = ref('');
const logSize = 40;

const timePresets = [
  { id: 'all', label: '全天', start: '', end: '' },
  { id: 'overnight', label: '22:00–06:00', start: '22:00', end: '06:00' },
  { id: 'evening', label: '20:00–23:59', start: '20:00', end: '23:59' },
  { id: 'dawn', label: '00:00–06:00', start: '00:00', end: '06:00' },
];
const activePreset = ref('all');

const totalAllLevels = computed(() =>
  (logStats.value.L0 || 0) + (logStats.value.L1 || 0) + (logStats.value.L2 || 0) + (logStats.value.L3 || 0),
);

function applyTimePreset(preset) {
  activePreset.value = preset.id;
  startTime.value = preset.start;
  endTime.value = preset.end;
  loadLogs(1);
}

function selectQuickDate(d) {
  logDate.value = d;
  loadLogs(1);
}

function selectLevel(lv) {
  logLevel.value = lv;
  loadLogs(1);
}

async function loadLogs(targetPage = 1) {
  if (logLoading.value) return;
  logLoading.value = true;
  logError.value = '';
  try {
    const params = new URLSearchParams({ limit: logSize, offset: (targetPage - 1) * logSize });
    if (logElder.value) params.set('elder_id', logElder.value);
    if (logDate.value) params.set('date', logDate.value);
    if (startTime.value) params.set('start_time', startTime.value);
    if (endTime.value) params.set('end_time', endTime.value);
    if (logLevel.value) params.set('level', logLevel.value);
    const res = await props.request(`/care-logs?${params}`);
    logItems.value = res.items;
    logTotal.value = res.total;
    logStats.value = res.stats || { L0: 0, L1: 0, L2: 0, L3: 0 };
    availableDates.value = res.available_dates || [];
    logPage.value = targetPage;
  } catch (err) {
    logError.value = err.message;
  } finally {
    logLoading.value = false;
  }
}

// --- Tab 2: Intervention Sessions ---
const outcomes = { completed: '确认回床', waiting_feedback: '等待反馈', needs_attention: '需要处理', interrupted: '已结束' };
const tones = { completed: 'success', waiting_feedback: 'warning', needs_attention: 'danger', interrupted: 'info' };
const feedback = { simulated_reminder: '响应语音提醒回床', spontaneous: '自主回床', manual: '手动确认回床' };
const list = ref([]), total = ref(0), page = ref(1), loading = ref(false), error = ref('');
const elder = ref(props.initialElderId || 'E001'), scene = ref(''), status = ref(''), sessionDate = ref('');
const applied = ref({ elder_id: props.initialElderId || 'E001' });
const open = ref(false), detail = ref(null), detailError = ref(''), detailLoading = ref(false);
const size = 15;
let detailSequence = 0;

const world = computed(() => ({ session_id: detail.value?.id, events: detail.value?.entries || [] }));
const risks = computed(() => riskPoints(world.value));
const actions = computed(() => actionRows(world.value));
const models = computed(() => [...new Set(world.value.events.filter(e => e.type === '模型调用').map(e => e.output?.model).filter(Boolean))]);
const fallback = computed(() => world.value.events.some(e => e.type === '模式切换'));

function localDate(value) { return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'; }
function simulated(value) { return value?.slice(11, 19) || '—'; }

async function loadSessions(targetPage) {
  if (loading.value) return;
  loading.value = true;
  error.value = '';
  try {
    const query = new URLSearchParams({ ...applied.value, limit: size, offset: (targetPage - 1) * size });
    const result = await props.request(`/history?${query}`);
    list.value = result.items;
    total.value = result.total;
    page.value = targetPage;
  } catch (err) { error.value = err.message; }
  finally { loading.value = false; }
}

function filterSessions() {
  if (loading.value) return;
  applied.value = Object.fromEntries(
    Object.entries({ elder_id: elder.value, scene: scene.value.trim(), status: status.value, date: sessionDate.value }).filter(([, v]) => v),
  );
  loadSessions(1);
}

async function showSession(sessionId) {
  if (!sessionId) return;
  const sequence = ++detailSequence;
  open.value = true;
  detail.value = null;
  detailError.value = '';
  detailLoading.value = true;
  try {
    const result = await props.request(`/history/${sessionId}`);
    if (sequence === detailSequence) detail.value = result;
  } catch (err) { if (sequence === detailSequence) detailError.value = err.message; }
  finally { if (sequence === detailSequence) detailLoading.value = false; }
}

watch(() => props.initialElderId, id => {
  if (!id) return;
  logElder.value = id;
  elder.value = id;
  applied.value = { elder_id: id };
  loadLogs(1);
  loadSessions(1);
});

onMounted(() => {
  loadLogs(1);
  loadSessions(1);
});
</script>

<template>
  <div class="feature-page">
    <div class="feature-intro history-head">
      <div>
        <h2>巡检记录</h2>
        <p>按长者、日期与时间段检索常规巡检与风险处置记录</p>
      </div>
      <div class="seg-tabs" role="tablist">
        <button type="button" :class="{ active: tab === 'logs' }" @click="tab = 'logs'">巡检日志</button>
        <button type="button" :class="{ active: tab === 'sessions' }" @click="tab = 'sessions'">干预会话</button>
      </div>
    </div>

    <!-- TAB 1: Tiered Care Logs -->
    <section v-if="tab === 'logs'" class="feature-card">
      <form class="log-filters" @submit.prevent="loadLogs(1)">
        <label>
          <span>长者</span>
          <el-select v-model="logElder" size="small" style="width: 158px" @change="loadLogs(1)">
            <el-option label="全部长者" value="" />
            <el-option v-for="e in elders" :key="e.id" :label="`${e.name}（${e.id}）`" :value="e.id" />
          </el-select>
        </label>
        <label>
          <span>日期</span>
          <el-date-picker v-model="logDate" size="small" type="date" value-format="YYYY-MM-DD" placeholder="全部日期" clearable style="width: 146px" @change="loadLogs(1)" />
        </label>
        <label>
          <span>起始时间</span>
          <input v-model="startTime" type="time" class="time-input" @change="activePreset = ''" />
        </label>
        <label>
          <span>截止时间</span>
          <input v-model="endTime" type="time" class="time-input" @change="activePreset = ''" />
        </label>
        <el-button type="primary" size="small" native-type="submit" :loading="logLoading">查询</el-button>
      </form>

      <div class="quick-bar">
        <div class="quick-group">
          <span class="quick-label">时段</span>
          <button v-for="p in timePresets" :key="p.id" type="button" class="quick-pill" :class="{ active: activePreset === p.id }" @click="applyTimePreset(p)">
            {{ p.label }}
          </button>
        </div>
        <div v-if="availableDates.length" class="quick-group">
          <span class="quick-label">近期日期</span>
          <button type="button" class="quick-pill" :class="{ active: !logDate }" @click="selectQuickDate('')">全部</button>
          <button v-for="d in availableDates.slice(0, 5)" :key="d" type="button" class="quick-pill" :class="{ active: logDate === d }" @click="selectQuickDate(d)">
            {{ d }}
          </button>
        </div>
      </div>

      <!-- Clean Hairline Tier KPI Bar -->
      <div class="tier-strip">
        <button type="button" class="tier-cell" :class="{ active: logLevel === '' }" @click="selectLevel('')">
          <span>全部</span><strong>{{ totalAllLevels }}</strong>
        </button>
        <button type="button" class="tier-cell" :class="{ active: logLevel === 'L0' }" @click="selectLevel('L0')">
          <span><i class="dot l0"></i>L0 常规巡检</span><strong>{{ logStats.L0 }}</strong>
        </button>
        <button type="button" class="tier-cell" :class="{ active: logLevel === 'L1' }" @click="selectLevel('L1')">
          <span><i class="dot l1"></i>L1 日常行为</span><strong>{{ logStats.L1 }}</strong>
        </button>
        <button type="button" class="tier-cell" :class="{ active: logLevel === 'L2' }" @click="selectLevel('L2')">
          <span><i class="dot l2"></i>L2 风险关注</span><strong>{{ logStats.L2 }}</strong>
        </button>
        <button type="button" class="tier-cell" :class="{ active: logLevel === 'L3' }" @click="selectLevel('L3')">
          <span><i class="dot l3"></i>L3 高危预警</span><strong>{{ logStats.L3 }}</strong>
        </button>
        <button type="button" class="tier-cell" :class="{ active: logLevel === 'alerts' }" @click="selectLevel('alerts')">
          <span>关注与预警</span><strong>{{ (logStats.L2 || 0) + (logStats.L3 || 0) }}</strong>
        </button>
      </div>

      <p v-if="logError" class="feature-error" role="alert">{{ logError }}</p>
      <p v-else-if="!logLoading && !logItems.length" class="empty-logs">所选时段暂无巡检记录</p>

      <ol v-else class="care-log-list">
        <li v-for="item in logItems" :key="item.id" class="care-log-row" :class="{ routine: item.level === 'L0' }">
          <div class="log-time-col">
            <strong>{{ item.log_time }}</strong>
            <small>{{ item.log_date }}</small>
          </div>
          <div class="log-level-col">
            <span class="level-tag" :data-level="item.level">
              <i class="dot" :class="item.level.toLowerCase()"></i>{{ item.level_label }}
            </span>
          </div>
          <div class="log-main-col">
            <div class="log-summary">{{ item.summary }}</div>
            <div class="log-meta-line">
              <span>{{ item.elder_name }}</span>
              <span v-if="item.room_label">· {{ item.room_label }}</span>
              <span :class="{ 'risk-high': item.risk_score > 60, 'risk-mid': item.risk_score > 30 && item.risk_score <= 60 }">
                · 风险 {{ item.risk_score }} 分
              </span>
            </div>
            <p v-if="item.detail?.speech" class="log-speech">语音播报：「{{ item.detail.speech }}」</p>
          </div>
          <div class="log-action-col">
            <el-button v-if="item.session_id" size="small" link type="primary" @click="showSession(item.session_id)">复盘</el-button>
          </div>
        </li>
      </ol>

      <div class="history-pager">
        <span>共 {{ logTotal }} 条 · 第 {{ logPage }} 页</span>
        <el-button size="small" :disabled="logLoading || logPage <= 1" @click="loadLogs(logPage - 1)">上一页</el-button>
        <el-button size="small" :disabled="logLoading || logPage * logSize >= logTotal" @click="loadLogs(logPage + 1)">下一页</el-button>
      </div>
    </section>

    <!-- TAB 2: Intervention Sessions -->
    <section v-else class="feature-card">
      <form class="history-filters" @submit.prevent="filterSessions">
        <label>长者
          <el-select v-model="elder" size="small" style="width: 158px" aria-label="长者">
            <el-option label="全部长者" value="" />
            <el-option v-for="e in elders" :key="e.id" :label="`${e.name}（${e.id}）`" :value="e.id" />
          </el-select>
        </label>
        <label>日期<el-date-picker v-model="sessionDate" size="small" type="date" value-format="YYYY-MM-DD" placeholder="全部日期" clearable style="width: 146px" /></label>
        <label>场景<el-input v-model="scene" size="small" maxlength="80" placeholder="按名称筛选" style="width: 160px" /></label>
        <label>状态
          <el-select v-model="status" size="small" placeholder="全部" style="width: 120px" aria-label="状态">
            <el-option label="全部" value="" />
            <el-option v-for="(label, key) in outcomes" :key="key" :label="label" :value="key" />
          </el-select>
        </label>
        <el-button type="primary" size="small" native-type="submit" :loading="loading">查询</el-button>
      </form>
      <p v-if="error" class="feature-error" role="alert">{{ error }}</p>
      <el-table :data="list" :empty-text="loading ? '读取中…' : '暂无干预会话记录'" row-key="id">
        <el-table-column label="记录时间" min-width="175"><template #default="{ row }"><div>{{ localDate(row.recorded_at) }}</div><small style="color:#9ca3af">事件 {{ simulated(row.started_at) }}</small></template></el-table-column>
        <el-table-column label="长者" min-width="120"><template #default="{ row }">{{ row.elder_name }}（{{ row.elder_id }}）</template></el-table-column>
        <el-table-column label="场景" min-width="155"><template #default="{ row }">{{ row.scene?.title || '日常监护' }}</template></el-table-column>
        <el-table-column label="引擎" min-width="105"><template #default="{ row }">{{ row.mode === 'llm' ? '智能体' : '规则引擎' }}</template></el-table-column>
        <el-table-column label="峰值 / 终值风险" min-width="120"><template #default="{ row }">{{ row.risk == null ? '—' : `${row.peak} / ${row.risk}` }}</template></el-table-column>
        <el-table-column label="结果" min-width="105"><template #default="{ row }"><el-tag size="small" :type="tones[row.status]">{{ outcomes[row.status] }}</el-tag></template></el-table-column>
        <el-table-column label="操作" width="80"><template #default="{ row }"><el-button link type="primary" size="small" @click="showSession(row.id)">详情</el-button></template></el-table-column>
      </el-table>
      <div class="history-pager">
        <span>共 {{ total }} 条 · 第 {{ page }} 页</span>
        <el-button size="small" :disabled="loading || page <= 1" @click="loadSessions(page - 1)">上一页</el-button>
        <el-button size="small" :disabled="loading || page * size >= total" @click="loadSessions(page + 1)">下一页</el-button>
      </div>
    </section>

    <el-drawer v-model="open" title="干预会话复盘" size="min(640px, 100vw)">
      <p v-if="detailLoading" class="feature-muted">正在读取…</p>
      <p v-else-if="detailError" class="feature-error" role="alert">{{ detailError }}</p>
      <template v-else-if="detail">
        <div class="history-detail-head"><h3>{{ detail.scene?.title || '夜间监护' }}</h3><el-tag size="small" :type="tones[detail.status]">{{ outcomes[detail.status] }}</el-tag></div>
        <p class="feature-muted">{{ detail.elder_name }}（{{ detail.elder_id }}） · 离床 {{ simulated(detail.started_at) }} · 结束 {{ simulated(detail.ended_at) }}</p>
        <p><strong>回床反馈：</strong>{{ feedback[detail.feedback_source] || '尚未回床' }}</p>
        <p><strong>推理引擎：</strong>{{ detail.mode === 'llm' ? '智能体' : '规则引擎' }}{{ models.length ? ` · ${models.join('、')}` : '' }}{{ fallback ? ' · 曾回退规则' : '' }}</p>
        <h4 style="margin:14px 0 6px;font-size:13px">风险趋势 · 峰值 {{ detail.peak }} 分</h4>
        <RiskChart v-if="risks.length" :points="risks" /><p v-else class="feature-muted">暂无评分</p>
        <h4 style="margin:14px 0 6px;font-size:13px">执行动作</h4>
        <p v-if="!actions.length" class="feature-muted">未触发设备干预</p>
        <ul v-else class="history-action-list"><li v-for="action in actions" :key="action.label">{{ action.time }} · {{ action.label }} · {{ action.status === 'done' ? '成功' : '失败' }}<small>{{ action.message }}</small></li></ul>
        <el-collapse>
          <el-collapse-item name="trace" :title="`完整轨迹（${detail.entries.length} 条）`">
            <el-timeline><el-timeline-item v-for="event in detail.entries" :key="event.id" :timestamp="formatTime(event.time)" :type="event.status === 'failed' ? 'danger' : 'primary'">
              <strong>{{ event.type }}</strong><div>{{ event.message }}</div>
            </el-timeline-item></el-timeline>
          </el-collapse-item>
        </el-collapse>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.history-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
.seg-tabs { display: inline-flex; background: #e8ecf0; padding: 3px; border-radius: 8px; gap: 2px; }
.seg-tabs button {
  border: 0; background: transparent; padding: 5px 14px; border-radius: 6px;
  font-size: 12.5px; font-weight: 500; color: #4b5563; cursor: pointer; transition: all .14s;
}
.seg-tabs button.active { background: #fff; color: #111827; font-weight: 600; box-shadow: 0 1px 2px rgba(15, 23, 42, .08); }

.log-filters { display: flex; flex-wrap: wrap; gap: 10px 12px; align-items: flex-end; margin-bottom: 12px; }
.log-filters label { display: flex; flex-direction: column; gap: 4px; font-size: 11.5px; font-weight: 500; color: #6b7280; }
.time-input {
  height: 24px; padding: 0 8px; border: 1px solid #e2e6ec; border-radius: 6px;
  font: inherit; font-size: 12px; color: #111827; background: #fff;
}

.quick-bar {
  display: flex; flex-wrap: wrap; gap: 8px 20px; align-items: center;
  margin-bottom: 14px; padding-bottom: 12px; border-bottom: 1px solid #eff1f4;
}
.quick-group { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }
.quick-label { font-size: 11.5px; color: #9ca3af; }
.quick-pill {
  border: 1px solid #e5e7eb; background: #fff; color: #4b5563; border-radius: 6px;
  padding: 2px 9px; font-size: 11.5px; cursor: pointer; transition: all .14s;
}
.quick-pill:hover { border-color: #cbd5e1; color: #111827; }
.quick-pill.active { background: #111827; border-color: #111827; color: #fff; }

.tier-strip {
  display: grid; grid-template-columns: repeat(6, 1fr);
  border: 1px solid #e5e7eb; border-radius: 10px; overflow: hidden; margin-bottom: 14px;
}
.tier-cell {
  border: 0; background: #fff; padding: 10px 12px; text-align: left; cursor: pointer;
  display: flex; flex-direction: column; gap: 3px; transition: background .14s;
}
.tier-cell + .tier-cell { border-left: 1px solid #eff1f4; }
.tier-cell:hover { background: #fafbfc; }
.tier-cell.active { background: #f0fdfa; }
.tier-cell span { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; color: #6b7280; }
.tier-cell strong { font-size: 18px; font-weight: 700; color: #111827; font-variant-numeric: tabular-nums; }

.dot { display: inline-block; width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
.dot.l0 { background: #9ca3af; }
.dot.l1 { background: #2563eb; }
.dot.l2 { background: #d97706; }
.dot.l3 { background: #dc2626; }

.empty-logs { text-align: center; padding: 40px 12px; color: #9ca3af; margin: 0; font-size: 13px; }
.care-log-list { list-style: none; margin: 0; padding: 0; border-top: 1px solid #eff1f4; }
.care-log-row {
  display: grid; grid-template-columns: 86px 104px minmax(0, 1fr) auto; gap: 14px; align-items: start;
  padding: 12px 6px; border-bottom: 1px solid #f1f3f5;
  transition: background .12s;
}
.care-log-row:hover { background: #fafbfc; }
.care-log-row.routine { opacity: .78; }

.log-time-col strong { display: block; font-size: 13.5px; font-weight: 600; font-variant-numeric: tabular-nums; color: #111827; }
.log-time-col small { font-size: 11px; color: #9ca3af; }

.level-tag {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; font-weight: 500; color: #374151;
}
.level-tag[data-level='L2'] { color: #b45309; font-weight: 600; }
.level-tag[data-level='L3'] { color: #b91c1c; font-weight: 600; }

.log-summary { font-size: 13.5px; color: #111827; line-height: 1.5; }
.log-meta-line { margin-top: 2px; font-size: 11.5px; color: #6b7280; display: flex; gap: 5px; flex-wrap: wrap; }
.risk-mid { color: #b45309; font-weight: 500; }
.risk-high { color: #b91c1c; font-weight: 600; }
.log-speech {
  margin: 5px 0 0; font-size: 12px; color: #0f766e;
  background: #f0fdfa; padding: 4px 9px; border-radius: 6px; display: inline-block;
}

@media (max-width: 860px) {
  .tier-strip { grid-template-columns: repeat(3, 1fr); }
  .care-log-row { grid-template-columns: 1fr; gap: 4px; }
}
</style>
