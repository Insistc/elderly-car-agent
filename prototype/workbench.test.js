import test from 'node:test';import assert from 'node:assert/strict';import {actionRows,decisionFeed,reasoningSteps,riskPoints} from './workbench.js';
const event=(id,type,output={},extra={})=>({id,time:id,type,output,session_id:'s',status:'succeeded',message:type,...extra});
test('工作台只读取当前会话的真实动作与评分',()=>{const world={session_id:'s',events:[event(1,'风险评估',{total:55,rule_version:'v'}),event(2,'工具成功',{action:{tool:'turn_on_light',purpose:'initial'},result:{message:'灯已打开'}}),event(3,'工具成功',{action:{tool:'notify_family',purpose:'escalation'},result:{message:'已记录'}},{session_id:'old'})]};assert.deepEqual(riskPoints(world).map(x=>x.value),[55]);assert.deepEqual(actionRows(world).map(x=>x.label),['打开卧室灯']);});
test('保持观察也完成执行步骤，回床后反馈和记录步骤完成',()=>{const world={session_id:'s',session_status:'completed',started:true,time:30,actor:{state:'lying'},events:[event(1,'离床事件'),event(2,'检查目标'),event(3,'记忆查询',{wake_count:1,history:{nights:7,mean:1}}),event(4,'环境查询'),event(5,'风险评估',{total:30,level:'低'}),event(6,'策略选择',{decision:'observe'},{message:'保持观察'}),event(7,'反馈再评估'),event(8,'任务完成')]};const steps=reasoningSteps(world);assert.equal(steps[6].status,'done');assert.equal(steps[7].status,'done');assert.equal(steps[9].status,'done');});

test('实时决策流按顺序展示多轮观察、判断、执行和回床反馈',()=>{
  const memory={wake_count:3,history:{nights:7,mean:1}};
  const rows=decisionFeed([
    event(1,'离床事件'),
    event(2,'记忆查询',memory),
    event(3,'记忆查询',memory),
    event(4,'模型调用',{discarded:true,tools:['send_reminder']}),
    event(5,'风险评估',{rule_version:'demo-risk-v1',total:65,factors:[{label:'黑暗环境',score:10}]}),
    event(6,'策略选择',{policy_version:'llm-tools-v1',reason:'离床频率偏高，发出提醒'}),
    event(7,'工具成功',{action:{tool:'voice_reminder',purpose:'initial'},result:{message:'提醒已发送'}}),
    event(8,'行为观察',{behavior:'seated'},{message:'老人坐在椅子上休息'}),
    event(9,'智能体唤醒',{trigger:'followup_due'}),
    event(10,'任务完成'),
    event(11,'离床事件',{}, {session_id:'s2'}),
    event(12,'记忆查询',memory,{session_id:'s2'}),
  ]);
  assert.deepEqual(rows.map(row=>row.id),[1,2,5,6,7,8,9,10,11,12]);
  assert.equal(rows[2].detail,'黑暗环境');
  assert.equal(rows[3].title,'护理判断');
  assert.equal(rows[4].detail,'提醒已发送');
  assert.equal(rows[5].category,'观察');
  assert.equal(rows[5].title,'老人坐在椅子上休息');
  assert.match(rows[6].detail,/复查时间/);
  assert.equal(rows[7].category,'反馈');
});

test('同一秒的记录按序号显示，保留风险变化与回床复评',()=>{
  const assessment=total=>({rule_version:'demo-risk-v1',total});
  const sameTime={time:30};
  const events=[
    event(4,'行为再评估',assessment(0),sameTime),
    event(2,'行为再评估',assessment(65),sameTime),
    event(5,'反馈再评估',assessment(0),sameTime),
    event(1,'风险评估',assessment(65),sameTime),
    event(3,'回床事件',{},sameTime),
  ];
  const rows=decisionFeed(events);
  assert.deepEqual(rows.map(row=>row.id),[1,3,4,5]);
  assert.deepEqual(rows.map(row=>row.title),['风险评估 · 65 分','确认老人回床','风险更新 · 0 分','回床复评 · 0 分']);
  assert.deepEqual(events.map(item=>item.id),[4,2,5,1,3]);
});

test('决策流展示老人选择的动作和面向用户的模型状态',()=>{
  const rows=decisionFeed([
    event(1,'老人决策',{}, {message:'走向水杯'}),
    event(2,'工具拒绝',{}, {message:'工具参数不符合接口'}),
    event(3,'老人模型回退',{}, {message:'模型返回的动作格式无效'}),
    event(4,'模型异常',{}, {message:'模型请求超时'}),
  ]);
  assert.deepEqual(rows.map(({id,category,title,detail})=>[id,category,title,detail]),[
    [1,'老人计划','走向水杯',''],
    [3,'提醒','老人已切换为自主仿真',''],
    [4,'提醒','护理模型调用异常',''],
  ]);
});

test('一轮离床中的照明查询和开灯动作按区域记录',()=>{
  const entries=[
    event(1,'环境查询',{room:'bedroom',room_label:'卧室',bedroom_light:false,area_light:false}),
    event(2,'工具成功',{action:{tool:'turn_on_light',purpose:'initial',room:'bedroom'},result:{room_label:'卧室'}}),
    event(3,'环境查询',{room:'hall',room_label:'走廊',bedroom_light:true,area_light:false}),
    event(4,'工具成功',{action:{tool:'turn_on_light',purpose:'initial',room:'hall'},result:{room_label:'走廊'}}),
  ];
  const feed=decisionFeed(entries);
  assert.deepEqual(feed.map(row=>row.title),['检查卧室照明','打开卧室灯','检查走廊照明','打开走廊灯']);
  assert.equal(feed[2].detail,'灯处于关闭状态');
  assert.deepEqual(actionRows({session_id:'s',events:entries}).map(row=>row.label),['打开卧室灯','打开走廊灯']);
});
