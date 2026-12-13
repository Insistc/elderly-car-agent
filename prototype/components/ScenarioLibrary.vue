<script setup>
import { computed, ref } from 'vue';
import { ElMessageBox } from 'element-plus';

const props = defineProps({ items: Array, request: Function, error: String, monitorSceneId: String });
const emit = defineEmits(['updated', 'removed', 'use', 'reload']);
const template = {
  version: 1, title: '频繁起夜 · 延迟回床', description: '第三次离床，灯关闭，收到提醒后继续走动一段时间。',
  options: { prior_wakes: 2, history_counts: [1, 1, 1, 1, 1, 1, 1], light: false, fail_light: false,
    response: 'respond', reminder_delay_seconds: 90, self_return: false, self_return_seconds: 12, auto_walk: true,
    autonomous: false, initial_thirst: 66, initial_fatigue: 40, dark_caution: 75, reminder_sensitivity: 45 },
};
const needs = { initial_thirst: '初始口渴', initial_fatigue: '初始疲倦', dark_caution: '对黑暗的顾虑', reminder_sensitivity: '对提醒的敏感程度' };
const draft = ref(), historyText = ref(''), editingId = ref(null), busy = ref(false), error = ref(''), notice = ref('');
const heading = computed(() => editingId.value ? '编辑自定义场景' : '组合一个新场景');
const walkChoice = computed({
  get: () => draft.value.options.auto_walk === null ? 'default' : String(draft.value.options.auto_walk),
  set: value => { draft.value.options.auto_walk = value === 'default' ? null : value === 'true'; },
});
const visibleGroups = computed(() => [
  { title: '自主监护起点', items: props.items.filter(item => item.id === props.monitorSceneId) },
  { title: '固定测试用例', items: props.items.filter(item => item.built_in && item.id !== props.monitorSceneId) },
  { title: '已保存的场景', items: props.items.filter(item => !item.built_in) },
]);

function definition(scene) {
  return { version: 1, title: scene.title, description: scene.description, options: { ...template.options, ...scene.options } };
}
function loadDraft(scene, edit = false) {
  draft.value = definition(scene);
  historyText.value = scene.options.history_counts.join(', ');
  editingId.value = edit ? scene.id : null;
  error.value = '';
  notice.value = '';
}
loadDraft({ ...template, title: '', description: '' });

function download(scene, filename) {
  const blob = new Blob([JSON.stringify(definition(scene), null, 2) + '\n'], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function importFile(event) {
  const file = event.target.files[0];
  event.target.value = '';
  if (!file || busy.value) return;
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    if (file.size > 32 * 1024) throw new Error('场景 JSON 文件不能超过 32 KB');
    let payload;
    try { payload = JSON.parse((await file.text()).replace(/^\uFEFF/, '')); }
    catch { throw new Error('无法解析 JSON，请按下载的模板检查文件格式'); }
    loadDraft(await props.request('/scenarios/validate', payload, { method: 'POST' }));
    notice.value = '导入校验通过。确认下方条件后保存。';
  } catch (err) { error.value = err.message; }
  finally { busy.value = false; }
}

async function save() {
  if (busy.value) return;
  const raw = historyText.value.trim();
  const counts = raw ? raw.split(/[,，]/).map(value => value.trim()) : [];
  if (counts.length > 7 || counts.some(value => !/^(?:[0-9]|10)$/.test(value))) {
    error.value = '近 7 夜记录最多填 7 个 0 至 10 的整数，用逗号分隔';
    return;
  }
  if (!draft.value.title.trim()) { error.value = '请输入场景名称'; return; }
  const payload = definition(draft.value);
  payload.options.history_counts = counts.map(Number);
  const id = editingId.value;
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    const scene = await props.request(id ? `/scenarios/${id}` : '/scenarios', payload, { method: id ? 'PUT' : 'POST' });
    emit('updated', scene);
    loadDraft(scene, true);
    notice.value = '场景已保存，可以在 Agent 工作台选择测试。';
  } catch (err) { error.value = err.message; }
  finally { busy.value = false; }
}

async function remove(scene) {
  try { await ElMessageBox.confirm(`删除「${scene.title}」？已运行的演示记录仍可查看。`, '删除场景', { type: 'warning' }); }
  catch { return; }
  busy.value = true;
  error.value = '';
  notice.value = '';
  try {
    await props.request(`/scenarios/${scene.id}`, undefined, { method: 'DELETE' });
    emit('removed', scene.id);
    if (editingId.value === scene.id) loadDraft({ ...template, title: '', description: '' });
  } catch (err) { error.value = err.message; }
  finally { busy.value = false; }
}
</script>

<template>
  <div class="feature-page">
    <div class="feature-intro"><h2>场景管理</h2><p>夜间看护测试场景与边界用例配置</p></div>
    <p v-if="props.error" class="feature-error" role="alert">{{ props.error }} <el-button link @click="emit('reload')">重新加载</el-button></p>
    <div class="feature-split">
      <section class="feature-card">
        <div v-for="group in visibleGroups" :key="group.title" class="scene-group">
          <h3>{{ group.title }}</h3>
          <p v-if="!group.items.length" class="feature-muted">{{ group.title === '已保存的场景' ? '暂无已保存场景' : '等待加载场景' }}</p>
          <article v-for="item in group.items" :key="item.id" class="scene-option">
            <h4>{{ item.title }}</h4><p>{{ item.description || '未填写简介' }}</p>
            <div class="feature-actions">
              <el-button size="small" type="primary" plain @click="emit('use', item.id)">{{ item.id === props.monitorSceneId ? '去实时监护' : '打开测试工作台' }}</el-button>
              <el-button size="small" :disabled="busy" @click="loadDraft(item, !item.built_in)">{{ item.built_in ? '用作起点' : '编辑' }}</el-button>
              <el-button size="small" link @click="download(item, 'care-scenario.json')">导出 JSON</el-button>
              <el-button v-if="!item.built_in" size="small" link type="danger" :disabled="busy" @click="remove(item)">删除</el-button>
            </div>
          </article>
        </div>
      </section>
      <section class="feature-card">
        <h3>{{ heading }}</h3>
        <div class="feature-actions import-actions">
          <el-button size="small" @click="download(template, 'care-scenario-template.json')">下载 JSON 模板</el-button>
          <label class="file-label">导入 JSON<input type="file" accept=".json,application/json" :disabled="busy" @change="importFile" /></label>
          <el-button v-if="editingId" size="small" :disabled="busy" @click="loadDraft({ ...draft, title: `${draft.title.slice(0, 56)} 副本` })">另存副本</el-button>
        </div>
        <el-form label-position="top" @submit.prevent="save">
          <el-form-item label="场景名称"><el-input v-model="draft.title" maxlength="60" placeholder="例如：老人到门口后延迟回床" /></el-form-item>
          <el-form-item label="场景简介"><el-input v-model="draft.description" type="textarea" maxlength="500" :rows="2" /></el-form-item>
          <div class="feature-fields">
            <el-form-item label="本夜已离床次数"><el-select v-model="draft.options.prior_wakes"><el-option v-for="n in 7" :key="n" :label="`${n-1} 次`" :value="n-1" /></el-select></el-form-item>
            <el-form-item label="此前各夜离床次数"><el-input v-model="historyText" placeholder="如 1, 0, 2，留空表示无记录" /></el-form-item>
            <el-form-item label="初始照明"><el-switch v-model="draft.options.light" active-text="开灯" inactive-text="关灯" /></el-form-item>
            <el-form-item label="模拟灯具故障"><el-switch v-model="draft.options.fail_light" :disabled="draft.options.light" /></el-form-item>
            <el-form-item label="持续自主活动"><el-switch v-model="draft.options.autonomous" /></el-form-item>
            <template v-if="draft.options.autonomous">
              <el-form-item v-for="(label, key) in needs" :key="key" :label="label + '（0–100）'">
                <input class="feature-number" v-model.number="draft.options[key]" :aria-label="label" type="number" min="0" max="100" required />
              </el-form-item>
            </template>
            <template v-else>
            <el-form-item label="离床后走向门口"><el-select v-model="walkChoice"><el-option label="随自主回床设置" value="default" /><el-option label="走向门口" value="true" /><el-option label="停在床边" value="false" /></el-select></el-form-item>
            <el-form-item label="是否自行回床"><el-switch v-model="draft.options.self_return" /></el-form-item>
            <el-form-item label="离床后多久自行回床（模拟秒）"><input class="feature-number" v-model.number="draft.options.self_return_seconds" type="number" min="2" max="600" :disabled="!draft.options.self_return" /></el-form-item>
            <el-form-item label="提醒后的反应"><el-select v-model="draft.options.response"><el-option label="响应提醒" value="respond" /><el-option label="暂不响应" value="ignore" /></el-select></el-form-item>
            <el-form-item label="收到提醒后多久开始回床（模拟秒）"><input class="feature-number" v-model.number="draft.options.reminder_delay_seconds" type="number" min="1" max="600" :disabled="draft.options.response==='ignore'" /></el-form-item>
            </template>
          </div>
          <p class="feature-muted">{{ draft.options.autonomous ? '初始需求影响老人的选择。护理 Agent 根据观察到的行为做决策。' : '历史次数按最近一夜到较早一夜排列。延迟和响应由模拟老人使用。' }}</p>
          <p v-if="error" class="feature-error" role="alert">{{ error }}</p>
          <p v-if="notice" class="feature-notice" role="status">{{ notice }}</p>
          <el-button type="primary" native-type="submit" :loading="busy">保存场景</el-button>
        </el-form>
      </section>
    </div>
  </div>
</template>
