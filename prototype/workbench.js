const actionNames={turn_on_light:'打开卧室灯',voice_reminder:'语音提醒',notify_family:'通知家属（模拟）'};
export const stateNames={lying:'在床躺卧',rising:'正在起身',standing:'持续站立',walking:'正在行走',returning:'正在回床',lyingDown:'正在躺下',drinking:'正在喝水',seated:'坐下休息',looking:'在门边查看',using_bathroom:'在卫生间停留'};
export function formatTime(seconds){return new Date(Date.UTC(2026,8,15,23,48,8)+Math.round((seconds||0)*1000)).toISOString().slice(11,19);}
export function sessionEvents(world){return (world.events||[]).filter(e=>world.session_id&&e.session_id===world.session_id);}

const feedEvents={
  '开始演示':['观察','开始监护演示'],
  '离床事件':['观察','发现老人离床'],
  '回床事件':['反馈','确认老人回床'],
  '安排观察':['判断','安排下一次复查'],
  '任务完成':['反馈','本次看护完成'],
  '终止演示':['反馈','演示已终止'],
};
const wakeReasons={bed_exit:'确认离床，开始评估',doorway_arrival:'发现老人到达门口，重新评估',
  seated:'观察到老人在床外坐下，检查是否需要介入',followup_due:'到达复查时间，检查老人当前状态',
  room_entered:'老人进入新的房间，检查所在区域',using_bathroom:'观察到老人在卫生间停留',
  standing_still:'观察到老人持续站立，复查当前情况',drinking:'观察到老人正在喝水，复查当前情况',
  return_interrupted:'观察到老人中断回床，重新判断',
  returned_to_bed:'确认回床，重新评估',retry:'重新发起模型决策'};

function actionLabel(action,result){
  if(action?.tool==='turn_on_light'&&result?.room_label)return `打开${result.room_label}灯`;
  if(action?.tool==='voice_reminder'&&action.purpose==='escalation')return '再次语音提醒';
  return actionNames[action?.tool]||action?.tool;
}

export function decisionFeed(events=[]){
  const rows=[];
  const memorySeen=new Set();
  const lightBySession=new Map();
  const scoreBySession=new Map();
  for(const event of [...events].sort((a,b)=>a.id-b.id)){
    const {type,output,message,session_id}=event;
    let [category,title]=feedEvents[type]||[];
    let detail=message;
    let thought='', careNote='', speech='';
    if(output?.rule_version&&Number.isFinite(output.total)){
      if(scoreBySession.get(session_id)===output.total&&type!=='反馈再评估')continue;
      scoreBySession.set(session_id,output.total);
      category='判断';
      const assessment=type==='风险评估'?'风险评估':type==='反馈再评估'?'回床复评':'风险更新';
      title=`${assessment} · ${output.total} 分`;
      const factors=(output.factors||[]).filter(factor=>factor.score>0);
      detail=factors.length?factors.map(factor=>factor.label).join(' · '):output.reason||message;
    }else if(type==='老人决策'){
      category='老人计划';
      title=message;
      thought=output?.thought||'';
      detail=output?.planned_rooms?.length?`拟经过 ${output.planned_rooms.join(' → ')}`:'';
    }else if(type==='常规巡检'){
      category='巡检';
      title='L0 常规巡检（每2分钟）';
      detail=message;
    }else if(type==='行为观察'){
      category='观察';
      title=message;
      detail='';
    }else if(type==='模型异常'||type==='模式切换'||type==='老人模型回退'){
      category='提醒';
      title={'模型异常':'护理模型调用异常','模式切换':'护理已切换为规则判断','老人模型回退':'老人已切换为自主仿真'}[type];
      detail='';
    }else if(type==='智能体唤醒'){
      [category,title]=['护理','护理 Agent 开始判断'];
      detail=wakeReasons[output?.trigger]||message;
    }else if(type==='记忆查询'&&Number.isFinite(output?.wake_count)&&!memorySeen.has(session_id)){
      memorySeen.add(session_id);
      [category,title]=['依据','核对夜间离床记录'];
      const history=output.history;
      detail=`本夜 ${output.wake_count} 次离床 · ${history?.mean==null?'历史样本不足':`近 ${history.nights} 夜平均 ${history.mean} 次`}`;
    }else if(type==='环境查询'){
      const light=output?.area_light??output?.bedroom_light;
      const key=`${session_id}:${output?.room||'bedroom'}`;
      if(typeof light==='boolean'&&lightBySession.get(key)!==light){
        lightBySession.set(key,light);
        [category,title]=['依据',`检查${output?.room_label||'卧室'}照明`];
        detail=light?'灯已打开':'灯处于关闭状态';
      }
    }else if(type==='策略选择'){
      category=output?.policy_version==='llm-tools-v1'?'护理':'判断';
      title='护理判断';
      detail=output?.reason||message;
      careNote=output?.care_note||'';
    }else if(type==='工具成功'||type==='工具失败'){
      const action=output?.action;
      const name=actionLabel(action,output?.result);
      category=type==='工具失败'?'提醒':'执行';
      title=name?(type==='工具失败'?`${name}失败`:name):type;
      detail=output?.result?.message||message;
      speech=output?.result?.speech||action?.speech||'';
    }
    if(category)rows.push({id:event.id,time:formatTime(event.time),occurredAt:event.occurred_at,category,title,detail,thought,careNote,speech});
  }
  return rows;
}
export function actionRows(world){
  const seen=new Set();
  const rows=[];
  for(const event of sessionEvents(world)){
    const action=event.output?.action;
    if(!action||!['工具成功','工具失败'].includes(event.type))continue;
    const key=`${action.tool}:${action.purpose}:${action.room||''}`;
    if(seen.has(key))continue;
    seen.add(key);
    rows.push({label:actionLabel(action,event.output.result),time:formatTime(event.time),
      status:event.status==='failed'?'failed':'done',message:event.output.result?.message||event.message});
  }
  return rows;
}
export function riskPoints(world){return sessionEvents(world).filter(e=>e.output?.rule_version&&Number.isFinite(e.output.total)).map(e=>({time:formatTime(e.time),value:e.output.total,label:e.type})).filter((p,i,a)=>!i||p.value!==a[i-1].value);}
function find(events,types){return events.find(e=>types.includes(e.type));}
export function reasoningSteps(world){
  const e=sessionEvents(world), actions=actionRows(world), exit=find(e,['离床事件']), current=find(e,['检查目标','智能体唤醒']), memory=find(e,['记忆查询']), environment=find(e,['环境查询']), risk=find(e,['风险评估']), strategy=find(e,['策略选择']), follow=find(e,['安排观察']), reassess=find(e,['环境再评估','计时再评估','反馈再评估','规则再评估','智能体再评估']), finish=find(e,['任务完成']);
  const waiting=world.session_id&&!finish&&world.session_status!=='needs_attention';
  const actionEvent=e.find(x=>['工具成功','工具失败'].includes(x.type));
  const memoryData=memory?.output?.data||memory?.output;
  const history=memoryData?.history;
  const historyDetail=history
    ? `本夜已起床 ${memoryData.wake_count} 次，${history.mean==null?`已有 ${history.nights} 夜记录，历史样本不足`:`近 ${history.nights} 夜平均 ${history.mean} 次`}`
    : '等待历史查询';
  const rows=[['接收事件输入',exit,exit?.message||'等待确认老人离开床位'],['查询当前状态',current,current?.message||'读取位置、姿态和离床持续时间'],['查询历史行为',memory,historyDetail],['查询环境信息',environment,environment?.message||'等待环境查询'],['风险评估',risk,risk?`综合风险 ${risk.output?.total} 分（${risk.output?.level}风险）`:'等待风险评估'],['生成与选择策略',strategy,strategy?.message||'等待生成策略'],['执行护理动作',actionEvent||(strategy?.output?.decision==='observe'?strategy:null),actions.length?actions.map(x=>x.label).join(' + '):strategy?.output?.decision==='observe'?'保持观察，暂不打扰':'等待执行'],['等待老人反馈',finish||follow||((waiting&&strategy)?{time:world.time}:null),finish?'已收到回床反馈':waiting?'持续观察，行为变化会提前唤醒智能体':'尚未开始观察'],['重新评估风险',reassess,reassess?.message||'收到反馈后重新评估'],['记录本轮干预',finish,finish?.message||'闭环完成后写入 SQLite']];
  const doneIndex=rows.reduce((m,row,i)=>row[1]?i:m,-1), failed=world.session_status==='needs_attention';
  return rows.map((row,i)=>({title:row[0],detail:row[2],time:row[1]?formatTime(row[1].time):'',status:failed&&i===6?'failed':row[1]?'done':i===doneIndex+1&&world.started?'current':'pending'}));
}
export function behaviorTimeline(world){
  const prior=world.options?.prior_wakes??0, rows=[];if(prior)rows.push({time:'此前',label:`本夜已有 ${prior} 次离床`,status:'done'});
  for(const e of sessionEvents(world).filter(e=>['离床事件','行为观察','回床事件','工具成功','任务完成'].includes(e.type))){const status=e.type==='回床事件'||e.type==='任务完成'?'done':e.type==='工具成功'?'handled':e.type==='离床事件'?'alert':'active';rows.push({time:formatTime(e.time),label:e.type==='行为观察'?e.message:e.type==='工具成功'?(actionLabel(e.output?.action,e.output?.result)||e.message):e.type,status});}
  if(world.next_check!=null&&world.session_status==='waiting_feedback')rows.push({time:formatTime(world.next_check),label:'计划复查',status:'pending'});return rows.slice(-8);
}
