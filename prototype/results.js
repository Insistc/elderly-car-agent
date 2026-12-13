import {present} from './presentation.js';

export function summarize(world) {
  const events=(world.events||[]).filter(e=>e.session_id===world.session_id&&world.session_id);
  const initial=events.find(e=>e.type==='风险评估');
  const firstDecision=events.find(e=>e.type==='策略选择');
  const decision=firstDecision?.output?.turn_id?events.filter(e=>e.type==='策略选择'&&e.output?.turn_id===firstDecision.output.turn_id).at(-1):firstDecision;
  if(!initial||!decision)return null;
  const vm=present(world);
  const labels={turn_on_light:'开灯',voice_reminder:'语音提醒',notify_family:'模拟通知家属'};
  return {runId:world.run_id,sessionId:world.session_id,options:{...world.options},
    initialRisk:initial.output.total,initialDecision:decision.output.actions.length?decision.output.actions.map(a=>labels[a.tool]||a.tool).join('、'):'保持观察，暂不打扰',
    why:vm.why.join('；'),actions:vm.actionItems.map(a=>a.label+(a.status==='failed'?'（失败）':'')).join('、')||(vm.observing?'保持观察，暂不打扰':'暂无'),
    feedback:vm.feedback,outcome:vm.outcome,explanation:vm.explanation,complete:vm.completed};
}

export function comparisonRows(before,after){
  if(!before||!after)return [];
  return [
    ['决策模式',before.options.mode==='llm'?'LLM智能体':'规则模式',after.options.mode==='llm'?'LLM智能体':'规则模式'],
    ['本夜起床次数',`第 ${(before.options.prior_wakes??2)+1} 次`,`第 ${(after.options.prior_wakes??2)+1} 次`],
    ['初始灯光',before.options.light?'打开':'关闭',after.options.light?'打开':'关闭'],
    ['首次评分',`${before.initialRisk} 分`,`${after.initialRisk} 分`],
    ['首次处理选择',before.initialDecision,after.initialDecision]
  ];
}
