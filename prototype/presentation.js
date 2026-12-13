import {actionRows,sessionEvents} from './workbench.js';

// Summarize recorded facts for the viewer. Never choose actions or invent feedback.
export function present(world) {
  const autonomous=world.options?.autonomous;
  const events=sessionEvents(world);
  const firstRisk=events.find(e=>e.type==='风险评估')?.output;
  const memory=events.find(e=>e.type==='记忆查询')?.output;
  const environment=events.findLast(e=>e.type==='环境查询')?.output;
  const exit=events.find(e=>e.type==='离床事件');
  const returned=events.find(e=>e.type==='回床事件');
  const finished=events.find(e=>e.type==='任务完成');
  const actions=events.filter(e=>['工具成功','工具失败'].includes(e.type)&&e.output?.action);
  const actionItems=actionRows(world).map(({label,status,message})=>({label,status,reason:message}));
  const observing=events.some(e=>e.type==='策略选择'&&e.output?.decision==='observe')&&!actionItems.length;
  const failed=world.session_status==='needs_attention';
  const completed=world.session_status==='completed';
  const notified=actions.some(e=>e.output.action.tool==='notify_family'&&e.status!=='failed');
  const reminder=actions.some(e=>e.output.action.tool==='voice_reminder'&&e.status!=='failed');
  const source=world.feedback_source||returned?.output?.feedback_source||(events.some(e=>e.type==='仿真操作'&&e.message==='返回床上')?'manual':null);
  const returning=['returning','lyingDown'].includes(world.actor?.state);
  let headline='从一次夜间离床，看懂系统如何处理';
  let explanation='启动一个情境，观察系统判断、干预，以及老人反馈后的再次判断。';
  let outcome='尚未开始', next='选择下方情境开始。', tone='idle';
  if(world.actor?.state==='rising'){
    headline='老人正在起身，等待确认离床';explanation='动作完成前，不报告离床，也不提前触发护理。';outcome='等待行为输入';next='起身完成后，系统将自动检查历史与灯光。';tone='active';
  }else if(failed){
    headline='开灯未成功，需要处理';explanation='灯光没有改变，系统已暂停，不能将本轮标为处理完成。';outcome='闭环中断';next='在情境设置中关闭失败模拟，再重新开始。';tone='failed';
  }else if(completed){
    headline='已确认回床，本轮看护结束';
    explanation=source==='spontaneous'?(reminder?'老人自主回床，系统完成复评；本轮虽然发出过提醒，仿真反馈来源仍为自主回床。':'老人自主回床，系统确认在床并完成复评。本次没有执行提醒。'):source==='manual'?'本轮收到手动回床输入，已完成再次评估；不据此认定提醒产生了效果。':source==='simulated_reminder'?'模拟老人响应提醒并完成回床，系统再次评估后结束本轮看护。':'已收到回床反馈并完成再次评估；旧记录未标注反馈来源。';
    outcome=finished?'闭环已完成':'正在同步完成记录';next=finished?'本轮干预记录已保存，可展开下方依据核对。':'正在读取本轮保存结果。';tone='complete';
    if(autonomous)next='本次干预已记录。演示继续，等待下一次离床。';
  }else if(world.session_id){
    headline=returning?'老人正在回床，尚未确认在床':notified?'老人仍未回床，已升级通知':reminder?'已提醒，正在观察老人是否回床':observing?'本次起夜暂不需要提醒，保持观察':'发现夜间离床，正在判断';
    explanation=returning?'系统会等躺下动作完成后再判断，开始回床不等于已经回床。':notified?'已记录模拟家属通知，仍需等待后续反馈，任务尚未结束。':observing?'当前历史、照明与离床时长未触发护理动作；行为变化或观察计时到达后会重新判断。':'已执行护理动作，老人仍在床外；系统继续观察。';
    outcome='闭环进行中';tone='active';
    const checks=[world.next_check];
    if(!notified&&world.outSince!=null)checks.push(world.outSince+300);
    const nextTime=Math.min(...checks.filter(t=>t!=null&&t>=world.time));
    next=returning?'下一步：确认回床 → 重新评估 → 保存结果。':Number.isFinite(nextTime)?`下一次检查约在 ${Math.max(0,Math.ceil(nextTime-world.time))} 个模拟秒后；收到行为变化会提前判断。`:'等待后续行为反馈。';
  }
  if(world.terminated){
    headline='演示已终止';explanation='模拟时间已停止，历史记录已保存。';outcome='已终止';next='可以选择场景开始新演示。';tone='idle';
  }else if(autonomous&&world.started&&world.paused){
    headline='演示已暂停';explanation='点击继续后，老人和护理 Agent 将从当前状态继续运行。';outcome='已暂停';next='可以继续或终止演示。';tone='idle';
  }else if(autonomous&&world.started&&!world.session_id&&world.actor?.state==='lying'){
    headline='老人正在休息，护理 Agent 持续观察';explanation='老人会根据自身状态自主行动。';outcome='持续监护中';next='等待老人下一次行为变化。';tone='active';
  }else if((world.effective_mode||world.options?.mode)==='llm'&&world.llm?.status==='error'){
    headline=world.session_status==='needs_attention'?'模拟工具执行失败，已暂停':'模型暂未完成决策，已暂停';explanation=world.llm.error||'可以重试模型或回退规则模式。';outcome='需要处理';next='请在智能体卡片中处理异常。';tone='failed';
  }else if(!completed&&(world.effective_mode||world.options?.mode)==='llm'&&(world.llm?.busy||world.llm?.pending)){
    headline=world.actor?.state==='lying'?'已收到回床反馈，智能体正在复评':'智能体正在查询信息并选择处理方式';explanation=autonomous?'老人继续自主活动，护理动作执行前会检查最新状态。':'等待模型响应期间，仿真时钟暂时保持；工具结果返回后继续处理。';outcome='智能体决策中';next='模型将调用工具安排观察，或核验反馈后结束本轮。';tone='active';
  }
  const why=[];
  if(memory){
    const baseline=memory.history?.mean;
    why.push(`本夜已起床 ${memory.wake_count} 次${baseline!=null?`，${memory.wake_count>baseline?'多于':'对照'}平时（近 ${memory.history.nights} 夜平均 ${baseline} 次）`:'，历史样本不足'}`);
  }
  if((world.effective_mode||world.options?.mode)==='llm'&&world.llm?.decision?.reason)why.push('模型判断：'+world.llm.decision.reason);
  if(environment){
    const light=environment.area_light??environment.bedroom_light;
    const room=environment.room_label||'卧室';
    why.push(`查询时${room}灯${light?'已打开':'关闭'}`);
  }
  const scores=[];
  for(const e of events)if(e.output?.rule_version&&typeof e.output.total==='number'&&scores.at(-1)!==e.output.total)scores.push(e.output.total);
  const feedback=completed?(source==='spontaneous'?'自主回床（仿真），并非提醒效果':source==='manual'?'手动输入回床反馈':source==='simulated_reminder'?'响应提醒后回床（仿真）':'已确认回床，来源未标注'):returning?(source==='manual'?'手动触发回床，等待动作完成':'正在回床，等待动作完成'):world.session_id?'仍未收到回床确认':'尚无反馈';
  const steps=[
    {title:'发现离床',detail:exit?'已确认老人离开床位':'等待起身完成',status:exit?'done':world.actor?.state==='rising'?'current':'pending'},
    {title:'结合历史判断',detail:firstRisk?'已查询历史与环境，形成风险判断':'自动查询历史与环境，形成判断依据',status:firstRisk?'done':exit?'current':'pending'},
    {title:'选择处理方式',detail:failed?'动作执行失败，需处理':observing?'已选择保持观察，暂不打扰':actionItems.length?`${actionItems.length} 项护理动作已执行`:'根据判断选择并执行动作',status:failed?'failed':actionItems.length||observing?'done':firstRisk?'current':'pending'},
    {title:'观察老人反馈',detail:feedback,status:returned?'done':world.session_id&&!failed?'current':'pending'},
    {title:'再判断并记录',detail:finished?'回床后完成复评，干预记录已保存':failed?'未完成，等待处理':notified?'已升级干预，继续等待反馈':'确认回床后再评估并保存',status:finished?'done':completed?'current':'pending'}
  ];
  return {headline,explanation,outcome,next,tone,why,observing,actionItems,scores,steps,feedback,reminder,completed,failed};
}
