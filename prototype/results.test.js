import test from 'node:test';
import assert from 'node:assert/strict';
import {summarize,comparisonRows} from './results.js';
const event=(type,output,session_id='s')=>({type,output,session_id});
const base={run_id:'r',session_id:'s',session_status:'waiting_feedback',options:{prior_wakes:0,light:true},actor:{state:'standing'},time:20,outSince:4,next_check:124,events:[event('风险评估',{total:30}),event('策略选择',{decision:'observe',actions:[]})]};
test('对比固定首次判断，不混入后续升级评分与其他会话',()=>{
 const current=summarize({...base,events:[...base.events,event('计时再评估',{total:75}),event('策略选择',{actions:[{tool:'notify_family'}]}),event('风险评估',{total:99},'old')]});
 assert.equal(current.initialRisk,30);assert.equal(current.initialDecision,'保持观察，暂不打扰');assert.equal(current.complete,false);
});
test('等待完整的首次判断，不将未同步结果当成零分',()=>{assert.equal(summarize({...base,events:[base.events[0]]}),null);});
test('改变灯光后的对比展示真实首次处理',()=>{
 const before=summarize(base),after=summarize({...base,options:{...base.options,light:false},events:[event('风险评估',{total:40}),event('策略选择',{actions:[{tool:'turn_on_light'},{tool:'voice_reminder'}]})]});
 assert.deepEqual(comparisonRows(before,after).find(row=>row[0]==='初始灯光'),['初始灯光','打开','关闭']);
 assert.deepEqual(comparisonRows(before,after).find(row=>row[0]==='首次处理选择'),['首次处理选择','保持观察，暂不打扰','开灯、语音提醒']);
});
