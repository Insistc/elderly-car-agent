<script setup>
import { computed, reactive, ref, watch } from 'vue';
import { ElMessage, ElMessageBox } from 'element-plus';
import ElderPortrait3D from './ElderPortrait3D.vue';

const props = defineProps({
  elders: { type: Array, default: () => [] },
  activeElderId: { type: String, default: 'E001' },
  request: { type: Function, required: true },
});
const emit = defineEmits(['select', 'view-history', 'reload']);

const selectedId = ref(null);
const selectedElder = computed(() => props.elders.find(e => e.id === selectedId.value) || null);
const recentLogs = ref([]);
const logsLoading = ref(false);

const drawerOpen = ref(false);
const saving = ref(false);
const editingId = ref(null);
const tagsInput = ref('');
const form = reactive({
  name: '',
  age: 78,
  gender: '男',
  room_no: '302 室',
  personality: '',
  care_notes: '',
  emergency_contact: '',
  baseline_wakes: 1.2,
  dark_caution: 75,
  reminder_sensitivity: 60,
  wandering_risk: false,
  cane_default: true,
});

function avatarPalette(elder) {
  if (elder.id === 'E002' || (elder.gender === '女' && elder.age >= 80)) {
    return { bg: '#fdf2f4', shirt: '#9c6676', hair: '#edf0f3', bun: true, bob: false, glasses: true };
  }
  if (elder.id === 'E003' || elder.gender === '女') {
    return { bg: '#f0f7f4', shirt: '#567c6b', hair: '#b8bec6', bun: false, bob: true, glasses: false };
  }
  return { bg: '#eff5f8', shirt: '#4f6f7f', hair: '#dce0e4', bun: false, bob: false, glasses: true };
}

function appearanceDesc(elder) {
  if (elder.id === 'E002') return '梅子藕粉开衫 · 银白盘发发髻 · 细框眼镜';
  if (elder.id === 'E003') return '鼠尾草青绿开衫 · 灰白齐耳短发 · 轻便居家装';
  if (elder.id === 'E001') return '蓝灰针织开衫 · 银白短发 · 金框老花镜';
  return elder.gender === '女' ? '针织居家开衫 · 银发温和造型' : '沉稳针织开衫 · 银白短发造型';
}

async function openDetail(elder) {
  selectedId.value = elder.id;
  logsLoading.value = true;
  recentLogs.value = [];
  try {
    const res = await props.request(`/care-logs?elder_id=${elder.id}&limit=6&offset=0`);
    recentLogs.value = res.items || [];
  } catch {
    recentLogs.value = [];
  } finally {
    logsLoading.value = false;
  }
}

watch(() => props.elders, list => {
  if (selectedId.value && !list.some(e => e.id === selectedId.value)) {
    selectedId.value = null;
  }
});

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    name: '',
    age: 76,
    gender: '男',
    room_no: '309 室',
    personality: '作息较规律，夜间偶有起夜饮水习惯。',
    care_notes: '优先保证夜间柔和照明，关注离床时长与卫生间安全。',
    emergency_contact: '',
    baseline_wakes: 1.2,
    dark_caution: 72,
    reminder_sensitivity: 65,
    wandering_risk: false,
    cane_default: true,
  });
  tagsInput.value = '畏暗防跌倒, 夜间起夜';
  drawerOpen.value = true;
}

function openEdit(elder) {
  editingId.value = elder.id;
  Object.assign(form, {
    name: elder.name,
    age: elder.age,
    gender: elder.gender,
    room_no: elder.room_no || '302 室',
    personality: elder.personality || '',
    care_notes: elder.care_notes || '',
    emergency_contact: elder.emergency_contact || '',
    baseline_wakes: elder.baseline_wakes ?? 1.2,
    dark_caution: elder.dark_caution ?? 75,
    reminder_sensitivity: elder.reminder_sensitivity ?? 60,
    wandering_risk: Boolean(elder.wandering_risk),
    cane_default: elder.cane_default !== false,
  });
  tagsInput.value = (elder.health_tags || []).join('，');
  drawerOpen.value = true;
}

async function save() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写长者姓名');
    return;
  }
  saving.value = true;
  try {
    const health_tags = tagsInput.value
      .split(/[,，、;\s]+/)
      .map(s => s.trim())
      .filter(Boolean)
      .slice(0, 8);
    const body = { ...form, name: form.name.trim(), health_tags };
    if (editingId.value) {
      await props.request(`/elders/${editingId.value}`, body, { method: 'PUT' });
      ElMessage.success('档案已更新');
    } else {
      await props.request('/elders', body, { method: 'POST' });
      ElMessage.success('已新建长者档案');
    }
    drawerOpen.value = false;
    emit('reload');
  } catch (err) {
    ElMessage.error(err.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

async function remove(elder) {
  try {
    await ElMessageBox.confirm(`确认删除「${elder.name}」的档案吗？历史巡检记录仍将保留。`, '删除档案', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    });
    await props.request(`/elders/${elder.id}`, null, { method: 'DELETE' });
    ElMessage.success('已删除');
    selectedId.value = null;
    emit('reload');
  } catch (err) {
    if (err !== 'cancel' && err?.message) ElMessage.error(err.message);
  }
}
</script>

<template>
  <div class="feature-page">
    <!-- DETAIL VIEW: Full Interactive 3D Elder Showcase + Complete Care Profile -->
    <template v-if="selectedElder">
      <div class="detail-topbar">
        <button type="button" class="back-btn" @click="selectedId = null">← 返回长者列表</button>
        <div class="detail-top-actions">
          <el-button size="small" type="primary" @click="emit('select', selectedElder)">
            {{ selectedElder.id === activeElderId ? '返回实时监护' : '设为当前监护' }}
          </el-button>
          <el-button size="small" @click="emit('view-history', selectedElder.id)">全部巡检记录</el-button>
          <el-button size="small" @click="openEdit(selectedElder)">编辑档案</el-button>
          <el-button v-if="!selectedElder.built_in" size="small" type="danger" plain @click="remove(selectedElder)">删除</el-button>
        </div>
      </div>

      <div class="detail-layout">
        <!-- Left: Live Interactive 3D Elder Showcase -->
        <aside class="detail-portrait-col">
          <ElderPortrait3D :elder="selectedElder" />
          <div class="portrait-caption">
            <strong>{{ selectedElder.name }}</strong>
            <span>{{ appearanceDesc(selectedElder) }}</span>
          </div>
        </aside>

        <!-- Right: Structured Profile, Metrics & Recent Logs -->
        <div class="detail-info-col">
          <section class="detail-card">
            <div class="detail-hero-head">
              <div>
                <div class="elder-name-row">
                  <h2>{{ selectedElder.name }}</h2>
                  <span class="elder-id">{{ selectedElder.id }}</span>
                  <span v-if="selectedElder.id === activeElderId" class="status-badge active">监护中</span>
                  <span v-if="selectedElder.wandering_risk" class="status-badge warn">防走失重点</span>
                </div>
                <p class="elder-meta">{{ selectedElder.gender }} · {{ selectedElder.age }} 岁 · {{ selectedElder.room_no }} · 紧急联系人：{{ selectedElder.emergency_contact || '未登记' }}</p>
              </div>
            </div>

            <div class="elder-tags">
              <span v-for="tag in selectedElder.health_tags" :key="tag" class="tag-chip">{{ tag }}</span>
            </div>

            <div class="detail-bars">
              <div class="bar-item">
                <div class="bar-head"><span>近 7 夜起夜基线</span><strong>{{ selectedElder.baseline_wakes }} 次 / 夜</strong></div>
                <div class="bar-track"><i :style="{ width: Math.min(100, (selectedElder.baseline_wakes / 4) * 100) + '%' }"></i></div>
              </div>
              <div class="bar-item">
                <div class="bar-head"><span>畏暗顾虑指数</span><strong>{{ selectedElder.dark_caution }} / 100</strong></div>
                <div class="bar-track"><i :style="{ width: selectedElder.dark_caution + '%' }"></i></div>
              </div>
              <div class="bar-item">
                <div class="bar-head"><span>语音提醒响应度</span><strong>{{ selectedElder.reminder_sensitivity }} / 100</strong></div>
                <div class="bar-track"><i :style="{ width: selectedElder.reminder_sensitivity + '%' }"></i></div>
              </div>
            </div>

            <dl class="detail-notes">
              <div>
                <dt>夜间作息与习惯</dt>
                <dd>{{ selectedElder.personality }}</dd>
              </div>
              <div>
                <dt>重点照护方案</dt>
                <dd>{{ selectedElder.care_notes }}</dd>
              </div>
            </dl>
          </section>

          <section class="detail-card">
            <div class="detail-subhead">
              <h3>近期巡检动态</h3>
              <el-button size="small" link type="primary" @click="emit('view-history', selectedElder.id)">查看全部 ›</el-button>
            </div>
            <p v-if="logsLoading" class="feature-muted">正在加载…</p>
            <p v-else-if="!recentLogs.length" class="feature-muted">暂无巡检记录</p>
            <ol v-else class="mini-log-list">
              <li v-for="item in recentLogs" :key="item.id">
                <span class="mini-time">{{ item.log_date.slice(5) }} {{ item.log_time }}</span>
                <span class="mini-lv" :data-level="item.level">{{ item.level_label }}</span>
                <span class="mini-sum">{{ item.summary }}</span>
              </li>
            </ol>
          </section>
        </div>
      </div>
    </template>

    <!-- LIST VIEW: Clean Concise Elder Cards (Click to enter Detail Showcase) -->
    <template v-else>
      <div class="feature-intro elder-intro">
        <div>
          <h2>长者档案</h2>
          <p>点击任意长者卡片查看三维形象与完整照护档案</p>
        </div>
        <el-button type="primary" size="small" @click="openCreate">新建档案</el-button>
      </div>

      <div class="elder-grid">
        <article v-for="elder in elders" :key="elder.id" class="elder-card" :class="{ active: elder.id === activeElderId }"
          role="button" tabindex="0" @click="openDetail(elder)" @keydown.enter="openDetail(elder)">
          <div class="card-portrait-row">
            <!-- Crisp stylized vector portrait preview matching the elder's 3D look -->
            <div class="card-portrait-thumb" :style="{ background: avatarPalette(elder).bg }">
              <svg viewBox="0 0 80 80" width="66" height="66" aria-hidden="true">
                <!-- Bun behind head for E002 -->
                <circle v-if="avatarPalette(elder).bun" cx="56" cy="24" r="9" :fill="avatarPalette(elder).hair" />
                <circle v-if="avatarPalette(elder).bun" cx="52" cy="25" r="3" fill="#7d3c47" />
                <!-- Bob hair back for E003 -->
                <rect v-if="avatarPalette(elder).bob" x="22" y="20" width="36" height="28" rx="14" :fill="avatarPalette(elder).hair" />
                <!-- Cardigan shoulders -->
                <path d="M16 78 C16 58, 64 58, 64 78 Z" :fill="avatarPalette(elder).shirt" />
                <path d="M35 61 L40 72 L45 61 Z" fill="#f4efe6" />
                <!-- Neck & Face -->
                <rect x="35" y="48" width="10" height="12" rx="4" fill="#e2ba9a" />
                <ellipse cx="40" cy="34" rx="14" ry="16" fill="#e6c0a0" />
                <!-- Hair top -->
                <path d="M25 32 C25 16, 55 16, 55 32 C51 24, 29 24, 25 32 Z" :fill="avatarPalette(elder).hair" />
                <!-- Eyes & Glasses -->
                <circle cx="34.5" cy="34" r="1.6" fill="#3a2f2a" />
                <circle cx="45.5" cy="34" r="1.6" fill="#3a2f2a" />
                <g v-if="avatarPalette(elder).glasses" stroke="#8c744c" stroke-width="1.4" fill="none">
                  <circle cx="34.5" cy="34" r="4.5" />
                  <circle cx="45.5" cy="34" r="4.5" />
                  <line x1="39" y1="34" x2="41" y2="34" />
                </g>
                <!-- Gentle smile -->
                <path d="M36 42 Q40 45.5 44 42" stroke="#a66356" stroke-width="1.6" fill="none" stroke-linecap="round" />
              </svg>
            </div>
            <div class="elder-title">
              <div class="elder-name-row">
                <h3>{{ elder.name }}</h3>
                <span class="elder-id">{{ elder.id }}</span>
                <span v-if="elder.id === activeElderId" class="status-badge active">监护中</span>
                <span v-if="elder.wandering_risk" class="status-badge warn">防走失</span>
              </div>
              <p class="elder-meta">{{ elder.gender }} · {{ elder.age }} 岁 · {{ elder.room_no }}</p>
              <div class="elder-tags compact">
                <span v-for="tag in (elder.health_tags || []).slice(0, 3)" :key="tag" class="tag-chip">{{ tag }}</span>
              </div>
            </div>
          </div>

          <p class="card-summary">{{ elder.care_notes }}</p>

          <div class="elder-metrics compact">
            <div><span>近7夜均值</span><strong>{{ elder.baseline_wakes }} 次</strong></div>
            <div><span>累计巡检</span><strong>{{ elder.log_count || 0 }} 条</strong></div>
            <div><span>预警关注</span><strong>{{ elder.alert_count || 0 }} 次</strong></div>
          </div>

          <footer class="elder-card-foot" @click.stop>
            <span class="card-detail-link" @click="openDetail(elder)">查看 3D 形象与详情 ›</span>
            <div class="elder-actions">
              <el-button size="small" type="primary" :plain="elder.id === activeElderId" @click="emit('select', elder)">
                {{ elder.id === activeElderId ? '进入监护' : '设为监护' }}
              </el-button>
              <el-button size="small" @click="emit('view-history', elder.id)">巡检</el-button>
            </div>
          </footer>
        </article>
      </div>
    </template>

    <el-drawer v-model="drawerOpen" :title="editingId ? '编辑长者档案' : '新建长者档案'" size="min(460px, 96vw)">
      <el-form label-position="top">
        <div class="elder-form-row">
          <el-form-item label="姓名" required><el-input v-model="form.name" maxlength="32" /></el-form-item>
          <el-form-item label="年龄"><el-input-number v-model="form.age" :min="50" :max="110" /></el-form-item>
          <el-form-item label="性别">
            <el-select v-model="form.gender"><el-option label="男" value="男" /><el-option label="女" value="女" /></el-select>
          </el-form-item>
        </div>
        <el-form-item label="居室"><el-input v-model="form.room_no" maxlength="40" /></el-form-item>
        <el-form-item label="健康标签（逗号分隔）"><el-input v-model="tagsInput" placeholder="夜尿频繁, 畏暗防跌倒" /></el-form-item>
        <el-form-item label="夜间作息与习惯">
          <el-input v-model="form.personality" type="textarea" :rows="3" maxlength="300" />
        </el-form-item>
        <el-form-item label="照护重点">
          <el-input v-model="form.care_notes" type="textarea" :rows="3" maxlength="300" />
        </el-form-item>
        <el-form-item label="紧急联系人"><el-input v-model="form.emergency_contact" placeholder="姓名（关系）· 电话" maxlength="80" /></el-form-item>
        <div class="elder-form-row">
          <el-form-item label="畏暗顾虑 (0-100)"><el-slider v-model="form.dark_caution" /></el-form-item>
          <el-form-item label="提醒响应 (0-100)"><el-slider v-model="form.reminder_sensitivity" /></el-form-item>
        </div>
        <el-form-item label="防走失重点监护">
          <el-switch v-model="form.wandering_risk" active-text="开启" inactive-text="常规" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="drawerOpen = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="save">保存</el-button>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.elder-intro { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
.elder-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 16px; }
.elder-card {
  background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 16px 18px;
  display: flex; flex-direction: column; gap: 12px; cursor: pointer;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .04);
  transition: border-color .16s, box-shadow .16s, transform .16s;
}
.elder-card:hover { border-color: #99f6e4; box-shadow: 0 6px 20px rgba(15, 118, 110, .08); transform: translateY(-1px); }
.elder-card.active { border-color: #0f766e; }

.card-portrait-row { display: flex; gap: 14px; align-items: center; }
.card-portrait-thumb {
  width: 68px; height: 68px; border-radius: 14px; flex-shrink: 0;
  display: grid; place-items: center; border: 1px solid #edf0f4; overflow: hidden;
}
.elder-title { min-width: 0; flex: 1; }
.elder-name-row { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; }
.elder-name-row h3, .elder-name-row h2 { margin: 0; font-size: 16px; font-weight: 600; color: #111827; }
.elder-name-row h2 { font-size: 20px; }
.elder-id { font-size: 11px; color: #9ca3af; font-family: ui-monospace, monospace; }
.status-badge { font-size: 10.5px; font-weight: 600; padding: 1px 7px; border-radius: 999px; }
.status-badge.active { background: #f0fdfa; color: #0f766e; }
.status-badge.warn { background: #fef2f2; color: #b91c1c; }
.elder-meta { margin: 2px 0 0; font-size: 12px; color: #6b7280; }
.elder-tags { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
.tag-chip { font-size: 11px; padding: 1px 7px; border-radius: 5px; background: #f3f4f6; color: #374151; }

.card-summary {
  margin: 0; font-size: 12.5px; color: #4b5563; line-height: 1.5;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}

.elder-metrics.compact {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px;
  padding: 9px 0; border-top: 1px solid #f1f3f5; border-bottom: 1px solid #f1f3f5;
}
.elder-metrics div { text-align: center; }
.elder-metrics span { display: block; font-size: 11px; color: #9ca3af; }
.elder-metrics strong { font-size: 13.5px; color: #111827; font-variant-numeric: tabular-nums; }

.elder-card-foot { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-top: auto; }
.card-detail-link { font-size: 12px; font-weight: 600; color: #0f766e; }
.elder-actions { display: flex; align-items: center; gap: 6px; }

/* --- Detail View --- */
.detail-topbar {
  display: flex; justify-content: space-between; align-items: center; gap: 12px;
  margin-bottom: 16px; flex-wrap: wrap;
}
.back-btn {
  border: 1px solid #e5e7eb; background: #fff; color: #374151; border-radius: 8px;
  padding: 6px 12px; font-size: 13px; font-weight: 500; cursor: pointer;
}
.back-btn:hover { background: #f9fafb; border-color: #cbd5e1; color: #111827; }
.detail-top-actions { display: flex; gap: 8px; flex-wrap: wrap; }

.detail-layout { display: grid; grid-template-columns: 330px minmax(0, 1fr); gap: 18px; align-items: start; }
.detail-portrait-col { display: flex; flex-direction: column; gap: 10px; }
.portrait-caption {
  background: #fff; border: 1px solid #e5e7eb; border-radius: 10px; padding: 11px 14px;
}
.portrait-caption strong { display: block; font-size: 14px; color: #111827; }
.portrait-caption span { font-size: 12px; color: #6b7280; }

.detail-info-col { display: flex; flex-direction: column; gap: 14px; min-width: 0; }
.detail-card {
  background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 18px 20px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .04);
}
.detail-bars { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 16px 0; padding: 14px 0; border-top: 1px solid #f1f3f5; border-bottom: 1px solid #f1f3f5; }
.bar-head { display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 6px; color: #6b7280; }
.bar-head strong { color: #111827; }
.bar-track { height: 6px; border-radius: 999px; background: #f1f5f9; overflow: hidden; }
.bar-track i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #0f766e, #14b8a6); }

.detail-notes { margin: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.detail-notes > div { background: #fafbfc; border: 1px solid #f1f3f5; border-radius: 8px; padding: 12px 14px; }
.detail-notes dt { font-size: 11.5px; font-weight: 600; color: #6b7280; margin-bottom: 4px; }
.detail-notes dd { margin: 0; font-size: 13px; color: #1f2937; line-height: 1.6; }

.detail-subhead { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.detail-subhead h3 { margin: 0; font-size: 14.5px; color: #111827; }
.mini-log-list { list-style: none; margin: 0; padding: 0; border-top: 1px solid #f1f3f5; }
.mini-log-list li {
  display: grid; grid-template-columns: 106px 76px minmax(0, 1fr); gap: 10px; align-items: baseline;
  padding: 9px 2px; border-bottom: 1px solid #f3f4f6; font-size: 12.5px;
}
.mini-log-list li:last-child { border-bottom: 0; }
.mini-time { font-variant-numeric: tabular-nums; color: #6b7280; font-size: 12px; }
.mini-lv { font-size: 11.5px; font-weight: 600; color: #4b5563; }
.mini-lv[data-level='L2'] { color: #b45309; }
.mini-lv[data-level='L3'] { color: #b91c1c; }
.mini-sum { color: #1f2937; }

.elder-form-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(120px, 1fr)); gap: 10px; }

@media (max-width: 960px) {
  .detail-layout, .detail-notes, .detail-bars { grid-template-columns: 1fr; }
}
</style>
