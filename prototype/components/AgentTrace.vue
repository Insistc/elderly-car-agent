<script setup>
import {computed,nextTick,onMounted,ref,watch} from 'vue';

const props=defineProps({
  entries:{type:Array,default:()=>[]},
  runId:String,
  dualMode:{type:Boolean,default:false},
  residentThought:{type:String,default:''},
  residentAction:{type:String,default:''},
  careHeadline:{type:String,default:''},
});

const track=ref('care'); // 'care' | 'resident' | 'all'
const viewport=ref(null);
const reviewedThrough=ref(null);

const isNoopContinue=e=>e.title==='护理判断'&&!e.careNote&&e.detail==='继续观察；已成功动作不重复执行';

const residentEntries=computed(()=>props.entries.filter(e=>e.category==='老人计划'));
const careEntries=computed(()=>props.entries.filter(e=>e.category!=='老人计划'&&!isNoopContinue(e)));
const mergedEntries=computed(()=>props.entries.filter(e=>!isNoopContinue(e)));

const activeEntries=computed(()=>
  track.value==='resident'?residentEntries.value:track.value==='all'?mergedEntries.value:careEntries.value,
);

const latestId=computed(()=>activeEntries.value.at(-1)?.id??null);
const newCount=computed(()=>reviewedThrough.value==null?0:activeEntries.value.filter(entry=>entry.id>reviewedThrough.value).length);
const visibleEntries=computed(()=>{
  const visible=reviewedThrough.value==null?activeEntries.value:activeEntries.value.filter(entry=>entry.id<=reviewedThrough.value);
  return visible.slice(-120);
});

function dotClass(entry){
  if(entry.category==='老人计划')return 'dot-resident';
  if(entry.category==='提醒')return 'dot-danger';
  if(entry.category==='执行'||entry.category==='护理')return 'dot-brand';
  if(entry.category==='巡检')return 'dot-muted';
  if(entry.category==='反馈')return 'dot-ok';
  return 'dot-neutral';
}

function tagLabel(entry){
  return {
    '老人计划':'住户',
    '护理':'护理',
    '执行':'执行',
    '观察':'感知',
    '依据':'核查',
    '判断':'评估',
    '反馈':'闭环',
    '提醒':'预警',
    '巡检':'巡检',
  }[entry.category]||entry.category;
}

function scrollToLatest(){
  if(viewport.value)viewport.value.scrollTop=viewport.value.scrollHeight;
}
async function followLatest(){
  reviewedThrough.value=null;
  await nextTick();
  scrollToLatest();
}
function onScroll(event){
  const element=event.currentTarget;
  const nearBottom=element.scrollHeight-element.clientHeight-element.scrollTop<=24;
  if(nearBottom){
    if(reviewedThrough.value!=null)followLatest();
  }else if(reviewedThrough.value==null){
    reviewedThrough.value=latestId.value;
  }
}

watch(()=>props.runId,()=>{reviewedThrough.value=null});
watch(track,()=>{reviewedThrough.value=null;nextTick(scrollToLatest)});
watch(visibleEntries,()=>{if(reviewedThrough.value==null)scrollToLatest()},{flush:'post'});
onMounted(scrollToLatest);
</script>

<template>
  <section class="trace-root" aria-label="监护动态">
    <header class="trace-head">
      <div class="trace-tabs" role="tablist">
        <button type="button" role="tab" :aria-selected="track==='care'" :class="{active:track==='care'}" @click="track='care'">
          护理决策
          <span v-if="careEntries.length" class="tab-count">{{careEntries.length}}</span>
        </button>
        <button v-if="dualMode||residentEntries.length" type="button" role="tab" :aria-selected="track==='resident'" :class="{active:track==='resident'}" @click="track='resident'">
          住户动态
          <span v-if="residentEntries.length" class="tab-count">{{residentEntries.length}}</span>
        </button>
        <button v-if="dualMode||residentEntries.length" type="button" role="tab" :aria-selected="track==='all'" :class="{active:track==='all'}" @click="track='all'">
          协同合流
        </button>
      </div>
      <span v-if="latestId!=null&&reviewedThrough==null" class="live-indicator">实时</span>
      <button v-else-if="reviewedThrough!=null" type="button" class="jump-latest" @click="followLatest">
        {{newCount?`${newCount} 条新动态`:'回到底部'}}
      </button>
    </header>

    <!-- Separated Twin Live Summary (visible when dual-agent has active state) -->
    <div v-if="dualMode&&(residentThought||residentAction||careHeadline)" class="twin-strip">
      <div class="twin-item">
        <span class="twin-label"><i class="dot dot-resident"></i>住户端</span>
        <p>{{residentThought?`「${residentThought}」`:(residentAction||'静卧休息中')}}</p>
      </div>
      <div class="twin-item">
        <span class="twin-label"><i class="dot dot-brand"></i>护理端</span>
        <p>{{careHeadline||'正常待命'}}</p>
      </div>
    </div>

    <div ref="viewport" class="trace-viewport" tabindex="0" aria-label="监护记录列表" @scroll.passive="onScroll">
      <div v-if="!visibleEntries.length" class="trace-empty">
        {{track==='resident'?'暂无住户自主动态':'暂无监护记录'}}
      </div>
      <ol v-else class="trace-list" role="log" aria-live="polite" aria-relevant="additions">
        <li v-for="entry in visibleEntries" :key="entry.id" class="trace-row" :class="{'is-latest':entry.id===latestId,'is-routine':entry.category==='巡检'}">
          <div class="trace-rail">
            <i class="dot" :class="dotClass(entry)"></i>
          </div>
          <div class="trace-content">
            <div class="trace-top">
              <span class="trace-tag" :class="dotClass(entry)">{{tagLabel(entry)}}</span>
              <strong class="trace-title">{{entry.title}}</strong>
              <span v-if="entry.id===latestId" class="latest-float-badge">最新</span>
              <time class="trace-time" :datetime="entry.occurredAt">{{entry.time}}</time>
            </div>
            <p v-if="entry.thought" class="trace-thought">「{{entry.thought}}」</p>
            <p v-if="entry.detail" class="trace-detail">{{entry.detail}}</p>
            <p v-if="entry.careNote" class="trace-note">{{entry.careNote}}</p>
          </div>
        </li>
      </ol>
    </div>
  </section>
</template>

<style scoped>
.trace-root { display: flex; flex-direction: column; height: 100%; }
.trace-head {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 10px 12px; border-bottom: 1px solid #eff1f4;
}
.trace-tabs {
  display: inline-flex; background: #f3f4f6; padding: 3px; border-radius: 8px; gap: 2px;
}
.trace-tabs button {
  border: 0; background: transparent; padding: 4px 10px; border-radius: 6px;
  font-size: 12px; font-weight: 500; color: #4b5563; cursor: pointer;
  display: inline-flex; align-items: center; gap: 5px; transition: all .14s;
}
.trace-tabs button.active {
  background: #fff; color: #111827; font-weight: 600;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .08);
}
.tab-count {
  font-size: 10.5px; color: #6b7280; font-variant-numeric: tabular-nums;
}
.live-indicator {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 11px; color: #0f766e; font-weight: 500;
}
.live-indicator::before {
  content: ""; width: 6px; height: 6px; border-radius: 50%; background: #10b981;
}
.jump-latest {
  border: 0; background: #f0fdfa; color: #0f766e; font-size: 11px; font-weight: 600;
  padding: 3px 8px; border-radius: 6px; cursor: pointer;
}

.twin-strip {
  display: grid; grid-template-columns: 1fr 1fr; gap: 0;
  border-bottom: 1px solid #eff1f4; background: #fafbfc;
}
.twin-item { padding: 8px 12px; min-width: 0; }
.twin-item + .twin-item { border-left: 1px solid #eff1f4; }
.twin-label {
  display: inline-flex; align-items: center; gap: 5px;
  font-size: 11px; font-weight: 600; color: #6b7280; margin-bottom: 2px;
}
.twin-item p {
  margin: 0; font-size: 12px; color: #1f2937; line-height: 1.4;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}

.trace-viewport {
  height: clamp(360px, calc(100vh - 214px), 700px);
  overflow-y: auto; padding: 4px 0;
}
.trace-empty {
  height: 100%; display: grid; place-items: center;
  color: #9ca3af; font-size: 12.5px; padding: 24px;
}
.trace-list { list-style: none; margin: 0; padding: 0; }
.trace-row {
  display: grid; grid-template-columns: 18px minmax(0, 1fr); gap: 8px;
  padding: 10px 14px; border-bottom: 1px solid #f3f4f6;
  transition: background .18s, box-shadow .18s, transform .18s;
}
.trace-row:last-child { border-bottom: 0; }
.trace-row.is-latest {
  margin: 5px 8px 6px; padding: 10px 11px;
  border-radius: 10px; border: 1px solid #99f6e4;
  background: linear-gradient(90deg, #f0fdfa 0%, #ffffff 78%);
  box-shadow: 0 3px 12px rgba(15, 118, 110, .10);
}
.trace-row.is-latest .dot {
  position: relative;
  box-shadow: 0 0 0 3px rgba(15, 118, 110, .18);
  animation: latestPulse 2s ease-in-out infinite;
}
.trace-row.is-routine { opacity: .72; }

.latest-float-badge {
  display: inline-flex; align-items: center; gap: 3px;
  padding: 1px 6px; border-radius: 999px; flex-shrink: 0;
  background: #0f766e; color: #fff; font-size: 10px; font-weight: 600;
  box-shadow: 0 2px 6px rgba(15, 118, 110, .28);
  animation: latestFloat 2.2s ease-in-out infinite;
}
@keyframes latestFloat {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-2px); }
}
@keyframes latestPulse {
  0%, 100% { box-shadow: 0 0 0 2px rgba(15, 118, 110, .16); }
  50% { box-shadow: 0 0 0 5px rgba(15, 118, 110, .32); }
}

.trace-rail { display: flex; justify-content: center; padding-top: 6px; }
.dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.dot-brand { background: #0f766e; }
.dot-resident { background: #d97706; }
.dot-danger { background: #dc2626; }
.dot-ok { background: #10b981; }
.dot-muted { background: #9ca3af; }
.dot-neutral { background: #64748b; }

.trace-top { display: flex; align-items: baseline; gap: 6px; }
.trace-tag {
  font-size: 10.5px; font-weight: 600; padding: 0 5px; border-radius: 4px;
  background: #f3f4f6; color: #4b5563; flex-shrink: 0; line-height: 1.6;
}
.trace-tag.dot-brand { background: #f0fdfa; color: #0f766e; }
.trace-tag.dot-resident { background: #fffbeb; color: #b45309; }
.trace-tag.dot-danger { background: #fef2f2; color: #b91c1c; }
.trace-tag.dot-ok { background: #ecfdf5; color: #047857; }
.trace-title { font-size: 13px; font-weight: 600; color: #111827; min-width: 0; overflow-wrap: anywhere; }
.trace-time {
  margin-left: auto; font-size: 11px; color: #9ca3af;
  font-variant-numeric: tabular-nums; flex-shrink: 0;
}
.trace-thought {
  margin: 4px 0 0; font-size: 12px; color: #92400e;
  background: #fffbeb; padding: 4px 8px; border-radius: 6px; line-height: 1.45;
}
.trace-detail {
  margin: 3px 0 0; font-size: 12px; color: #4b5563; line-height: 1.45; overflow-wrap: anywhere;
}
.trace-note {
  margin: 4px 0 0; font-size: 12px; color: #0f766e;
  background: #f0fdfa; padding: 4px 8px; border-radius: 6px; line-height: 1.45;
}
</style>
