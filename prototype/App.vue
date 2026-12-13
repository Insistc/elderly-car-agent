<script setup>
import {computed,onBeforeUnmount,onMounted,reactive,ref,shallowRef,watch} from 'vue';
import {ElMessage} from 'element-plus';
import {Document,Menu as MenuIcon,Monitor,Setting,User} from '@element-plus/icons-vue';
import {ApiClient} from './api-client.js';import {present} from './presentation.js';import {comparisonRows,summarize} from './results.js';
import {actionRows,behaviorTimeline,decisionFeed,formatTime,reasoningSteps,riskPoints,stateNames} from './workbench.js';
import RoomScene from './components/RoomScene.vue';import AgentTrace from './components/AgentTrace.vue';import RiskChart from './components/RiskChart.vue';import BehaviorTimeline from './components/BehaviorTimeline.vue';
import ScenarioLibrary from './components/ScenarioLibrary.vue';
import HistoryRecords from './components/HistoryRecords.vue';
import ElderProfile from './components/ElderProfile.vue';
import ModelSettings from './components/ModelSettings.vue';

const defaultSceneId='autonomous-night';
const apartmentId='apartment-v1';
const initialOptions={prior_wakes:0,light:false,initial_thirst:66,initial_fatigue:40,dark_caution:75,reminder_sensitivity:45};
const initialNeedFields={initial_thirst:'初始口渴',initial_fatigue:'初始疲倦',initial_bathroom_need:'初始如厕需求'};
const residentConditions={dark_caution:'畏暗顾虑',reminder_sensitivity:'提醒响应'};
const emptyWorld={layout_id:apartmentId,current_room:'bedroom',actor:{x:0,z:0,state:'lying',progress:0},targets:[],time:0,light:false,paused:true,started:false,count:0,risk:0,peak:0,session_status:'idle',outSince:null,seq:0,events:[],speed:1,assessment:{factors:[]},options:initialOptions,llm:{status:'idle'}};
const world=ref(emptyWorld),connected=ref(false),transport=ref('正在连接'),modelInfo=ref(null),testSceneId=ref(null),mode=ref('dual'),launching=ref(false),settingsOpen=ref(false),logsOpen=ref(false),rawLogsOpen=ref(false),riskDrawerOpen=ref(false),developer=ref([]),currentRun=ref(null);
const settings=ref({});
const residentFields=computed(()=>settings.value.vary_initial_needs?residentConditions:{...initialNeedFields,...residentConditions});
const apartment=shallowRef(null),layoutError=ref(false);
const plannedSettings=reactive({});
let client,comparisonBase=null,comparisonRun=null;
const page=ref('monitor'), scenes=ref([]), sceneError=ref('');
const elders=ref([]), selectedElderId=ref('E001'), historyElderId=ref('E001');
const activeElder=computed(()=>elders.value.find(item=>item.id===selectedElderId.value)||world.value.elder_profile||{id:'E001',name:'张建国',age:78,room_no:'302 室',health_tags:['夜尿频繁','畏暗防跌倒']});
const displayElder=computed(()=>activeRun.value?(world.value.elder_profile||activeElder.value):activeElder.value);
const navigation=[
  {id:'monitor',title:'实时监护',icon:Monitor},
  {id:'history',title:'巡检记录',icon:Document},
  {id:'profile',title:'长者档案',icon:User},
  {id:'scenarios',title:'场景管理',icon:MenuIcon},
  {id:'model',title:'模型接入',icon:Setting},
];
try{const saved=JSON.parse(sessionStorage.getItem('care-comparison')||'null');comparisonBase=saved?.base||null;comparisonRun=saved?.run||null}catch{}
function saveComparison(){sessionStorage.setItem('care-comparison',JSON.stringify({base:comparisonBase,run:comparisonRun}))}
const isTestMode=computed(()=>page.value==='test');
const isMonitorPage=computed(()=>page.value==='monitor'||isTestMode.value);
const launchSceneId=computed(()=>isTestMode.value?testSceneId.value:defaultSceneId);
const scenario=computed(()=>scenes.value.find(item=>item.id===launchSceneId.value));
const initialConditions=computed(()=>({...initialOptions,...scenario.value?.options,...plannedSettings[launchSceneId.value]}));
const activeRun=computed(()=>world.value.started&&!world.value.terminated);
const apartmentRun=computed(()=>world.value.layout_id===apartmentId);
const currentRoomName=computed(()=>apartment.value?.rooms[world.value.current_room]?.label||'卧室');
const areaLight=computed(()=>world.value.area_light??world.value.light);
const sceneWorld=computed(()=>{
  if(world.value.run_id||!apartment.value)return world.value;
  const {x,z}=apartment.value.objects.bed;
  return {...world.value,actor:{...world.value.actor,x,z}};
});
const canAdjustSpeed=computed(()=>activeRun.value&&(world.value.options?.autonomous||world.value.session_status==='waiting_feedback'));
const modelSetupNeeded=computed(()=>mode.value!=='rule'&&modelInfo.value?.configured===false);
const vm=computed(()=>present(world.value)),actions=computed(()=>actionRows(world.value)),steps=computed(()=>reasoningSteps(world.value)),risks=computed(()=>riskPoints(world.value)),timeline=computed(()=>behaviorTimeline(world.value));
const latestAction=computed(()=>actions.value.at(-1));
const liveDecisions=shallowRef([]);
watch([()=>world.value.run_id,()=>world.value.events?.at(-1)?.id],()=>{
  liveDecisions.value=decisionFeed(world.value.events);
});
const duration=computed(()=>world.value.outSince==null?0:Math.max(0,Math.floor(world.value.time-world.value.outSince)));
const riskTone=computed(()=>world.value.risk>80?'critical':world.value.risk>60?'high':world.value.risk>30?'medium':'low');
const feedbackText=computed(()=>{
  const run=world.value;
  if(!run.session_id)return '正常待命';
  if(run.session_status==='completed')return {
    simulated_reminder:'响应提醒回床',spontaneous:'自主回床',manual:'已确认回床',
  }[run.feedback_source]||'已确认回床';
  if(run.session_status==='interrupted')return '监护已结束';
  if(['returning','lyingDown'].includes(run.actor?.state))return '正在回床';
  return '持续观察中';
});
const nextCheckText=computed(()=>{
  const run=world.value;
  if(run.paused||run.terminated||run.session_status!=='waiting_feedback'||run.next_check==null)return '';
  const seconds=Math.ceil(run.next_check-run.time);
  return seconds>0?`${seconds}s 后复查`:'即将复查';
});
const whyText=computed(()=>{
  const run=world.value;
  if(run.session_status==='completed')return run.assessment?.reason;
  if(run.effective_mode==='llm'&&run.llm?.decision?.care_note)return run.llm.decision.care_note;
  if(run.effective_mode==='llm'&&run.llm?.decision?.reason)return run.llm.decision.reason;
  return vm.value.why.join('。');
});
const comparison=computed(()=>comparisonBase&&comparisonRun===world.value.run_id&&summarize(world.value)?comparisonRows(comparisonBase,summarize(world.value)):[]);
const careMetrics=computed(()=>{
  const agent=world.value.llm||{};
  const usage=`请求 ${agent.calls||0} 次 · ${agent.tokens||0} tokens`;
  return agent.last_latency_ms?`${usage} · ${(agent.last_latency_ms/1000).toFixed(1)}s`:usage;
});

function request(...args){return client.request(...args)}
async function loadScenarios(){
  sceneError.value='';
  try{scenes.value=(await request('/scenarios')).items;}
  catch(err){sceneError.value=err.message}
}
async function loadApartment(){
  layoutError.value=false;
  try{apartment.value=await request(`/layouts/${apartmentId}`);}
  catch{layoutError.value=true;}
}
async function loadElders(){
  try{
    elders.value=(await request('/elders')).items||[];
    if(elders.value.length&&!elders.value.some(e=>e.id===selectedElderId.value)){
      selectedElderId.value=elders.value[0].id;
    }
  }catch{}
}
function selectElder(elder){
  selectedElderId.value=elder.id;
  page.value='monitor';
}
function viewElderHistory(elderId){
  historyElderId.value=elderId;
  page.value='history';
}
function updateScene(scene){
  const index=scenes.value.findIndex(item=>item.id===scene.id);
  if(index<0) scenes.value.push(scene);
  else scenes.value.splice(index,1,scene);
}
function removeScene(id){
  scenes.value=scenes.value.filter(item=>item.id!==id);
  delete plannedSettings[id];
  if(testSceneId.value===id) testSceneId.value=null;
}
function useScene(id){
  testSceneId.value=id===defaultSceneId?null:id;
  page.value=testSceneId.value?'test':'monitor';
  if(mode.value==='dual'&&!initialConditions.value.autonomous)mode.value='llm';
}
function setModelInfo(info){
  modelInfo.value={configured:info.configured??info.llm_configured,model:info.model};
}
async function startScenario(){
  if(launching.value||!scenario.value||!apartment.value||(mode.value==='dual'&&!initialConditions.value.autonomous))return;
  launching.value=true;
  try{
    const id=scenario.value.id;
    const dual=mode.value==='dual';
    if(await client.reset({...plannedSettings[id],scenario_id:id,elder_id:selectedElderId.value,mode:dual?'llm':mode.value,resident_mode:dual?'llm':'utility',layout_id:apartmentId})){
      comparisonBase=comparisonRun=null;
      saveComparison();
      await client.command('start_demo');
    }
  }finally{launching.value=false}
}
function openSettings(){
  settings.value={...initialConditions.value};
  settings.value.initial_bathroom_need??=50;
  settingsOpen.value=true;
}
function applySettings(){
  const invalid=settings.value.autonomous&&Object.keys(residentFields.value).some(key=>{
    const value=settings.value[key];
    return !Number.isInteger(value)||value<0||value>100;
  });
  if(invalid){
    ElMessage.warning('请填写 0 至 100 的整数');
    return;
  }
  plannedSettings[launchSceneId.value]={...settings.value};
  settingsOpen.value=false;
}
async function command(name,value){await client.command(name,value)}
async function startComparison(){const baseline=summarize(world.value);if(!baseline||launching.value)return;const cfg={...world.value.options};if(scenes.value.some(item=>item.id===world.value.scene?.id))cfg.scenario_id=world.value.scene.id;if(experiment.value==='light')cfg.light=!cfg.light;else if(experiment.value==='mode')cfg.mode=cfg.mode==='llm'?'rule':'llm';else cfg.prior_wakes=cfg.prior_wakes===0?2:0;launching.value=true;try{if(await client.reset(cfg)){comparisonBase=baseline;comparisonRun=client.runId;saveComparison();await client.command('start_demo')}}finally{launching.value=false}}
const experiment=ref('light');
function navigate(id){
  if(id==='history') historyElderId.value=selectedElderId.value;
  page.value=id;
}
function navActive(id){return page.value===id||(isTestMode.value&&id==='scenarios')}
function eventTime(event){return formatTime(event.time)}

onMounted(()=>{
  client=new ApiClient(state=>{
    if(currentRun.value!==state.run_id){
      const firstRun=!currentRun.value;
      currentRun.value=state.run_id;
      if(firstRun){
        if(state.elder_id)selectedElderId.value=state.elder_id;
        mode.value=state.options?.resident_mode==='llm'&&state.options.mode==='llm'?'dual':state.options?.mode||'rule';
        if(state.scene?.id===defaultSceneId){
          const savedConditions={...state.options};
          delete savedConditions.mode;
          if(!('vary_initial_needs' in savedConditions)){
            const standardNeeds=Object.keys(initialNeedFields).every(key=>savedConditions[key]===initialOptions[key]);
            savedConditions.vary_initial_needs=standardNeeds&&savedConditions.resident_seed==null;
          }
          plannedSettings[defaultSceneId]=savedConditions;
        }
      }
    }
    world.value=state;
  },(message,ok)=>{
    connected.value=ok;
    transport.value=ok?'在线':message;
  });
  client.start({scenario_id:defaultSceneId,layout_id:apartmentId,elder_id:selectedElderId.value},{mode:'llm',resident_mode:'llm'});
  loadApartment();
  loadScenarios();
  loadElders();
  request('/health').then(setModelInfo).catch(()=>{});
});
onBeforeUnmount(()=>client?.stop());
</script>

<template>
<div class="app-shell">
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-mark">护</div>
      <div><strong>智护伴</strong><small>夜间智能看护</small></div>
    </div>
    <nav aria-label="主导航">
      <button v-for="item in navigation" :key="item.id" :class="{active:navActive(item.id)}" :aria-current="navActive(item.id)?'page':undefined"
        :aria-label="item.title" @click="navigate(item.id)">
        <el-icon><component :is="item.icon"/></el-icon><b>{{item.title}}</b>
      </button>
    </nav>
    <button type="button" class="sidebar-elder-btn" @click="navigate('profile')" title="查看长者档案">
      <span class="sidebar-elder-avatar">{{(activeElder.name||'张').slice(0,1)}}</span>
      <div><strong>{{activeElder.name||'张建国'}}</strong><small>{{activeElder.id}} · {{activeElder.age||78}}岁</small></div>
    </button>
  </aside>

  <div class="workspace">
    <ScenarioLibrary v-if="page==='scenarios'" :items="scenes" :request="request" :error="sceneError" :monitor-scene-id="defaultSceneId"
      @updated="updateScene" @removed="removeScene" @use="useScene" @reload="loadScenarios"/>
    <HistoryRecords v-else-if="page==='history'" :request="request" :elders="elders" :initial-elder-id="historyElderId"/>
    <ElderProfile v-else-if="page==='profile'" :elders="elders" :active-elder-id="selectedElderId" :request="request"
      @select="selectElder" @view-history="viewElderHistory" @reload="loadElders"/>
    <ModelSettings v-else-if="page==='model'" :request="request" @updated="setModelInfo"/>

    <!-- Live Monitor View -->
    <template v-else>
      <header class="monitor-topbar">
        <div class="topbar-left">
          <h1 class="topbar-title">{{isTestMode?(scenario?.title||'场景测试'):'实时监护'}}</h1>
          <span class="topbar-divider"></span>
          <el-select v-model="selectedElderId" size="small" style="width:142px" aria-label="选择长者">
            <el-option v-for="e in elders" :key="e.id" :label="`${e.name} · ${e.age}岁`" :value="e.id"/>
          </el-select>
          <el-select v-model="mode" size="small" style="width:162px" aria-label="监护模式">
            <el-option label="双 Agent 协同" value="dual" :disabled="!initialConditions.autonomous"/>
            <el-option label="护理 Agent" value="llm"/>
            <el-option label="规则引擎" value="rule"/>
          </el-select>
          <span class="topbar-chip" :title="transport">
            <i class="status-dot" :class="{offline:!connected}"></i>
            {{connected?'在线':'离线'}}
          </span>
        </div>

        <div class="topbar-right">
          <el-button v-if="canAdjustSpeed" size="small" :type="world.speed===10?'warning':''" :plain="world.speed===10" :disabled="!connected" @click="command('speed',world.speed===10?1:10)">
            {{world.speed===10?'10× 倍速中':'10× 倍速'}}
          </el-button>
          <el-button size="small" :disabled="!scenario" @click="openSettings">参数</el-button>
          <template v-if="activeRun">
            <el-button size="small" :disabled="!connected||launching" @click="command(world.paused?'resume':'pause')">{{world.paused?'继续':'暂停'}}</el-button>
            <el-button size="small" type="danger" plain :disabled="!connected||launching" @click="command('end_demo')">结束</el-button>
          </template>
          <el-button size="small" type="primary" :loading="launching" :disabled="!connected||!scenario||!apartment||(mode==='dual'&&!initialConditions.autonomous)" @click="startScenario">
            {{activeRun?'重新启动':'启动监护'}}
          </el-button>
          <el-button size="small" text @click="logsOpen=true">运行详情</el-button>
        </div>
      </header>

      <div class="monitor-body">
        <!-- Contextual issue notices (only shown when action is actually needed) -->
        <div v-if="modelSetupNeeded||layoutError||sceneError" class="alert-strip warn">
          <span>{{modelSetupNeeded?'尚未配置大模型接口，请先完成模型接入':'部分配置暂未加载完成'}}</span>
          <div class="alert-strip-actions">
            <el-button v-if="modelSetupNeeded" size="small" type="primary" plain @click="navigate('model')">前往配置</el-button>
            <el-button v-if="layoutError" size="small" @click="loadApartment">重试户型</el-button>
            <el-button v-if="sceneError" size="small" @click="loadScenarios">重试场景</el-button>
          </div>
        </div>
        <div v-if="world.llm?.status==='error'&&world.session_status!=='needs_attention'&&!world.terminated" class="alert-strip">
          <span>{{world.llm.error||'推理服务响应异常，已暂停等待处理'}}</span>
          <div class="alert-strip-actions">
            <el-button size="small" type="primary" :disabled="!connected" @click="command('retry_llm')">重试推理</el-button>
            <el-button size="small" :disabled="!connected" @click="command('use_rules')">切换规则引擎</el-button>
          </div>
        </div>

        <main class="monitor-grid">
          <div class="monitor-stage">
            <!-- Clean Unified 4-Cell Telemetry Strip -->
            <section class="telemetry-strip" aria-label="当前监护指标">
              <div class="telemetry-cell">
                <div class="telemetry-label">
                  <span>住户状态</span>
                  <span>{{currentRoomName}}</span>
                </div>
                <div class="telemetry-value">
                  <span>{{stateNames[world.actor?.state]||'在床躺卧'}}</span>
                  <el-tag v-if="world.outSince!=null" size="small" type="warning" effect="plain">离床 {{duration}}s</el-tag>
                </div>
                <div class="telemetry-sub">{{world.elder_name||activeElder.name}} · 今晚离床 {{world.count}} 次</div>
              </div>

              <div class="telemetry-cell">
                <div class="telemetry-label"><span>区域照明</span><span>{{currentRoomName}}</span></div>
                <div class="telemetry-value">
                  <span><i class="light-dot" :class="{on:areaLight}"></i>{{areaLight?'已开启':'关闭'}}</span>
                </div>
                <div class="telemetry-sub">{{areaLight?'柔和夜灯照明中':'夜间低照度状态'}}</div>
              </div>

              <div class="telemetry-cell clickable" role="button" tabindex="0" @click="riskDrawerOpen=true" @keydown.enter="riskDrawerOpen=true" title="点击查看风险构成与趋势">
                <div class="telemetry-label">
                  <span>风险评分</span>
                  <span class="risk-pill-tag" :class="riskTone">{{world.assessment?.level||'低'}}风险</span>
                </div>
                <div class="telemetry-value">
                  <span class="risk-val" :class="riskTone">{{world.risk}}</span>
                  <span class="telemetry-sub">峰值 {{world.peak}} · 详情 ›</span>
                </div>
                <div class="telemetry-sub">{{whyText||'状态平稳'}}</div>
              </div>

              <div class="telemetry-cell">
                <div class="telemetry-label">
                  <span>最新处置</span>
                  <span v-if="nextCheckText">{{nextCheckText}}</span>
                </div>
                <div class="telemetry-value">
                  <span>{{latestAction?latestAction.label:(vm.observing?'安静观察':'待命')}}</span>
                </div>
                <div class="telemetry-sub">{{feedbackText}}</div>
              </div>
            </section>

            <!-- 3D Apartment Hero Diorama -->
            <RoomScene v-if="!apartmentRun||apartment" :key="world.layout_id||'bedroom'"
              :world="sceneWorld" :layout="apartmentRun?apartment:null" :elder="displayElder"/>
            <section v-else class="room-loading" aria-live="polite">
              {{layoutError?'户型数据暂未加载':'正在加载居室模型…'}}
            </section>

            <!-- Test-mode manual tools (only visible in test mode) -->
            <el-collapse v-if="isTestMode" v-model="developer" class="developer-area">
              <el-collapse-item name="tools" title="测试控制与条件对比">
                <div v-if="world.scene?.id===launchSceneId&&!world.options?.autonomous&&!world.terminated" class="manual-controls">
                  <el-button size="small" @click="command('rise')">起身</el-button>
                  <el-button size="small" @click="command('walk')">前往门口</el-button>
                  <el-button size="small" @click="command('stop')">停留</el-button>
                  <el-button size="small" @click="command('return')">回床</el-button>
                  <el-select :model-value="world.speed" size="small" style="width:84px" @change="command('speed',$event)">
                    <el-option label="1×" :value="1"/><el-option label="10×" :value="10"/>
                  </el-select>
                </div>
                <div class="review-panel">
                  <section>
                    <h4>本轮摘要</h4>
                    <p class="feature-muted">{{summarize(world)?.explanation||'等待首次评估。'}}</p>
                  </section>
                  <section>
                    <h4>变量对比</h4>
                    <div class="experiment">
                      <el-select v-model="experiment" size="small">
                        <el-option label="切换初始灯光" value="light"/>
                        <el-option label="切换规则 / Agent" value="mode"/>
                        <el-option label="切换起夜频次" value="frequency"/>
                      </el-select>
                      <el-button size="small" :disabled="!summarize(world)" @click="startComparison">开始对比</el-button>
                    </div>
                    <el-table v-if="comparison.length" :data="comparison.map(x=>({item:x[0],before:x[1],after:x[2]}))" size="small">
                      <el-table-column prop="item" label="对比项"/>
                      <el-table-column prop="before" label="改变前"/>
                      <el-table-column prop="after" label="改变后"/>
                    </el-table>
                  </section>
                </div>
              </el-collapse-item>
            </el-collapse>
          </div>

          <!-- Right Column: Separated Dual-Track Panel -->
          <aside class="trace-panel">
            <ul v-if="world.resident_llm?.status==='fallback'||world.llm?.status==='fallback'" class="care-notices">
              <li v-if="world.resident_llm?.status==='fallback'">住户端已切换为本地自主行为</li>
              <li v-if="world.llm?.status==='fallback'">护理端已切换为规则引擎</li>
            </ul>
            <AgentTrace
              :entries="liveDecisions"
              :run-id="world.run_id"
              :dual-mode="mode==='dual'||!!world.resident_llm"
              :resident-thought="world.resident_llm?.thought||''"
              :resident-action="world.resident_llm?.action||''"
              :care-headline="vm.headline"
            />
          </aside>
        </main>
      </div>
    </template>
  </div>

  <!-- Risk Breakdown & Trend Drawer -->
  <el-drawer v-model="riskDrawerOpen" title="风险构成与干预详情" size="min(460px, 94vw)">
    <div v-if="whyText" class="feature-notice">{{whyText}}</div>
    <h4 style="margin:12px 0 6px;font-size:13px">风险趋势（当前 {{world.risk}} / 峰值 {{world.peak}}）</h4>
    <RiskChart v-if="risks.length" :points="risks"/>
    <p v-else class="feature-muted">尚无离床评分记录</p>
    <h4 style="margin:14px 0 6px;font-size:13px">分项依据</h4>
    <ul v-if="(world.assessment?.factors||[]).length" class="risk-factors-list">
      <li v-for="factor in world.assessment.factors" :key="factor.code">
        <strong>{{factor.label}}</strong> +{{factor.score}} · {{factor.reason}}
      </li>
    </ul>
    <p v-else class="feature-muted">当前处于安全状态</p>
    <h4 style="margin:14px 0 6px;font-size:13px">已执行动作</h4>
    <ul v-if="actions.length" class="action-list">
      <li v-for="action in actions" :key="action.label">
        <span>{{action.status==='done'?'✓':'!'}}</span>
        <b>{{action.label}}</b>
        <time>{{action.time}}</time>
      </li>
    </ul>
    <p v-else class="feature-muted">本轮未执行设备干预</p>
  </el-drawer>

  <!-- Initial Parameters Drawer -->
  <el-drawer v-model="settingsOpen" title="监护参数设置" size="min(400px, 94vw)">
    <el-form v-if="scenario" label-position="top">
      <el-form-item label="本夜已有离床次数"><el-select v-model="settings.prior_wakes"><el-option v-for="n in 7" :key="n" :label="`${n-1} 次`" :value="n-1"/></el-select></el-form-item>
      <el-form-item label="初始照明"><el-switch v-model="settings.light" active-text="开启" inactive-text="关闭"/></el-form-item>
      <template v-if="settings.autonomous">
        <el-form-item label="初始生理需求">
          <el-switch v-model="settings.vary_initial_needs" active-text="随机分布" inactive-text="手动指定"/>
        </el-form-item>
        <el-form-item v-for="(label,key) in residentFields" :key="key" :label="label + '（0–100）'">
          <input class="feature-number" v-model.number="settings[key]" :aria-label="label" type="number" min="0" max="100" />
        </el-form-item>
      </template>
      <template v-else>
        <el-form-item label="提醒响应"><el-select v-model="settings.response"><el-option label="返回床上" value="respond"/><el-option label="暂不响应" value="ignore"/></el-select></el-form-item>
        <el-form-item><el-checkbox v-model="settings.self_return">短暂停留后自主回床</el-checkbox></el-form-item>
      </template>
      <el-form-item v-if="isTestMode"><el-checkbox v-model="settings.fail_light">模拟灯具故障</el-checkbox></el-form-item>
    </el-form>
    <template #footer><el-button @click="settingsOpen=false">取消</el-button><el-button type="primary" @click="applySettings">保存</el-button></template>
  </el-drawer>

  <!-- Runtime Diagnostics Drawer -->
  <el-drawer v-model="logsOpen" title="运行详情与原始轨迹" size="min(640px,94vw)" destroy-on-close @close="rawLogsOpen=false">
    <dl class="diagnostic-summary">
      <div><dt>服务状态</dt><dd>{{connected?'正常在线':transport}}</dd></div>
      <div v-if="currentRun"><dt>会话标识</dt><dd>{{currentRun}}</dd></div>
      <div v-if="modelInfo?.configured"><dt>推理模型</dt><dd>{{modelInfo.model}}</dd></div>
      <div v-if="world.options?.mode==='llm'"><dt>护理侧调用</dt><dd>{{careMetrics}}</dd></div>
      <div v-if="world.resident_llm"><dt>住户侧调用</dt><dd>请求 {{world.resident_llm.calls||0}} 次 · {{world.resident_llm.tokens||0}} tokens</dd></div>
      <div v-if="world.llm?.error"><dt>护理侧异常</dt><dd>{{world.llm.error}}</dd></div>
      <div v-if="world.resident_llm?.error"><dt>住户侧异常</dt><dd>{{world.resident_llm.error}}</dd></div>
    </dl>
    <details class="diagnostic-section">
      <summary>闭环阶段</summary>
      <ol class="reasoning-flow">
        <li v-for="(step,index) in steps" :key="step.title" :class="step.status">
          <span class="step-dot">{{step.status==='done'?'✓':step.status==='failed'?'!':index+1}}</span>
          <div><strong>{{step.title}}</strong><time v-if="step.time">{{step.time}}</time><p>{{step.detail}}</p></div>
        </li>
      </ol>
    </details>
    <details class="diagnostic-section">
      <summary>行为时间轴</summary>
      <BehaviorTimeline :items="timeline"/>
    </details>
    <details class="diagnostic-section" @toggle="rawLogsOpen=$event.currentTarget.open">
      <summary>原始结构化日志</summary>
      <div v-if="!world.events.length" class="feature-muted">暂无记录</div>
      <el-timeline v-else-if="rawLogsOpen">
        <el-timeline-item v-for="event in world.events" :key="event.id" :timestamp="eventTime(event)"
          placement="top" :type="event.status==='failed'?'danger':'primary'">
          <strong>{{event.type}}</strong><p>{{event.message}}</p>
          <el-collapse v-if="event.output">
            <el-collapse-item title="JSON 数据"><pre>{{JSON.stringify(event.output,null,2)}}</pre></el-collapse-item>
          </el-collapse>
        </el-timeline-item>
      </el-timeline>
    </details>
  </el-drawer>
</div>
</template>
