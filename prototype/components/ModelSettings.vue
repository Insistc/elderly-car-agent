<script setup>
import { onMounted, reactive, ref } from 'vue';
import { ElMessageBox } from 'element-plus';

const props = defineProps({ request: Function });
const emit = defineEmits(['updated']);
const current = ref(null), busy = ref(''), error = ref(''), notice = ref('');
const fields = reactive({ base_url: '', model: '', api_key: '', disable_thinking: false });
const canConfigure = location.protocol === 'https:' || ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);

function accept(settings) {
  current.value = settings;
  Object.assign(fields, { base_url: settings.base_url, model: settings.model, api_key: '', disable_thinking: settings.disable_thinking });
}

async function run(action) {
  if (busy.value) return;
  if (action === 'restore') {
    try { await ElMessageBox.confirm('恢复服务器环境配置？已保存的自定义模型配置将被移除。', '恢复服务器配置', { type: 'warning' }); }
    catch { return; }
  }
  busy.value = action;
  error.value = '';
  notice.value = '';
  try {
    if (action === 'test') {
      await props.request('/model-settings/test', { ...fields }, { timeout: 25000 });
      notice.value = '连接成功，模型返回了测试工具调用。';
    } else {
      const settings = await props.request('/model-settings', action === 'save' ? { ...fields } : undefined,
        { method: { load: 'GET', save: 'PUT', restore: 'DELETE' }[action], timeout: 7000 });
      accept(settings);
      if (action !== 'load') {
        emit('updated', settings);
        notice.value = action === 'save' ? '配置已保存，下一次模型决策将使用此配置。' : '已恢复服务器环境配置。';
      }
    }
  } catch (err) { error.value = err.message; }
  finally { busy.value = ''; }
}
onMounted(() => run('load'));
</script>

<template>
  <div class="feature-page">
    <div class="feature-intro"><h2>模型接入</h2><p>兼容 OpenAI 接口的推理服务配置</p></div>
    <section class="feature-card model-settings-card">
      <p v-if="current"><el-tag :type="current.configured ? 'success' : 'info'">{{ current.configured ? '已配置' : '未配置' }}</el-tag> {{ current.source === 'custom' ? '自定义配置' : '服务器环境配置' }}</p>
      <p v-if="!canConfigure" class="feature-error" role="alert">请通过 HTTPS 或本机地址打开工作台后配置模型。</p>
      <el-form v-if="current" label-position="top" @submit.prevent="run('save')">
        <el-form-item label="API 根地址"><el-input v-model="fields.base_url" maxlength="500" placeholder="https://provider.example/v1" autocomplete="off" /></el-form-item>
        <el-form-item label="模型名称"><el-input v-model="fields.model" maxlength="160" placeholder="填写服务商提供的模型 ID" /></el-form-item>
        <el-form-item label="API Key"><el-input v-model="fields.api_key" maxlength="4096" type="password" autocomplete="new-password" :placeholder="current.has_key ? '已设置，同一 API 地址下留空可保留' : '填写服务商 API Key'" :disabled="!canConfigure" /></el-form-item>
        <el-form-item label="兼容选项"><el-checkbox v-model="fields.disable_thinking">发送关闭思考参数（部分模型需要）</el-checkbox></el-form-item>
        <p class="feature-muted">API Key 仅保存在服务端。测试连接会请求一次模型，检查它能否返回工具调用。</p>
        <div class="feature-actions">
          <el-button type="primary" native-type="submit" :loading="busy === 'save'" :disabled="!!busy || !canConfigure">保存配置</el-button>
          <el-button :loading="busy === 'test'" :disabled="!!busy || !canConfigure" @click="run('test')">测试连接</el-button>
          <el-button v-if="current.source === 'custom'" :disabled="!!busy || !canConfigure" @click="run('restore')">恢复服务器配置</el-button>
        </div>
      </el-form>
      <p v-if="busy === 'load'">正在读取模型配置…</p>
      <p v-if="error" class="feature-error" role="alert">{{ error }} <el-button v-if="!current" link @click="run('load')">重试</el-button></p>
      <p v-if="notice" class="feature-notice" role="status">{{ notice }}</p>
    </section>
  </div>
</template>
