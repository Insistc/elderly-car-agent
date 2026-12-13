// Archived V0.1 browser-only experiment. V0.2 uses backend/app; main.js does not import this file.
export const P0 = {x:-0.35,z:0.15};
export const ROUTE = [P0,{x:0.45,z:0.65},{x:1.75,z:1.25}];
const dist=(a,b)=>Math.hypot(a.x-b.x,a.z-b.z);
export class World {
  constructor({response='respond',light=false}={}) {
    this.response=response;this.light=light;this.time=0;this.paused=false;
    this.actor={x:-1.3,z:-.5,state:'lying',progress:0};this.events=[];this.count=2;this.risk=0;this.peak=0;
    this.session='待触发';this.outSince=null;this.responseAt=null;this.notified=false;this.started=false;this.seq=0;
    this.log('初始化','已载入本夜2次起床、历史夜均值1次');
  }
  log(type,message){this.events.push({id:++this.seq,time:this.time,type,message});}
  rise(){if(this.actor.state!=='lying'||this.paused)return;this.started=true;this.actor.state='rising';this.actor.progress=0;this.log('动作开始','老人开始起身，尚未产生离床事件');}
  walk(){if(this.paused||this.outSince===null||['rising','lyingDown','returning'].includes(this.actor.state))return;this.actor.state='walking';this.targets=ROUTE.filter(p=>p.x>this.actor.x+0.01).map(p=>({...p}));this.log('行为','前往门口');}
  stop(){if(this.paused||this.actor.state!=='walking')return;this.actor.state='standing';this.targets=[];this.log('行为','停止移动，保持站立');}
  returnToBed(){if(this.paused||this.outSince===null||['returning','lyingDown'].includes(this.actor.state))return;this.responseAt=null;this.actor.state='returning';this.targets=ROUTE.filter(p=>p.x<this.actor.x-0.01).reverse().map(p=>({...p}));if(!this.targets.length||dist(this.targets.at(-1),P0)>.01)this.targets.push({...P0});this.log('行为','开始回床，等待躺下完成');}
  assess(){if(this.outSince===null){this.risk=0;return;}const dur=this.time-this.outSince;this.risk=20+10+(dur>=300?20:dur>=120?10:dur>=60?5:0)+(this.count>=3?15:5)+10+(this.light?0:10);this.peak=Math.max(this.peak,this.risk);}
  bedExit(){Object.assign(this.actor,P0,{state:'standing',progress:0});this.count++;this.outSince=this.time;this.session='等待反馈';this.nextCheck=this.time+120;this.notified=false;this.log('离床事件','起身完成且到达床外落脚点');this.log('查询',`本夜${this.count}次 / 历史均值1 / 灯${this.light?'开':'关'}`);this.assess();this.log('风险评估',`${this.risk}分`);if(!this.light){this.light=true;this.log('工具成功','打开卧室灯');}else this.log('跳过工具','灯已打开，不重复开灯');this.log('工具成功','发送语音提醒（模拟）');this.assess();this.log('环境再评估',`${this.risk}分，继续等待反馈`);if(this.response==='respond')this.responseAt=this.time+2;}
  tick(dt){if(this.paused)return;this.time+=dt;const a=this.actor;
    if(a.state==='rising'){a.progress=Math.min(1,a.progress+dt/4);if(a.progress>=1)this.bedExit();}
    else if(['walking','returning'].includes(a.state)){
      const goal=this.targets[0];if(goal){const distance=dist(a,goal),step=.45*dt;if(distance<=step){a.x=goal.x;a.z=goal.z;this.targets.shift();}else{a.x+=(goal.x-a.x)/distance*step;a.z+=(goal.z-a.z)/distance*step;}}
      if(!this.targets.length){if(a.state==='returning'){a.state='lyingDown';a.progress=0;}else{a.state='standing';this.log('到达区域','到达门口区域，站立');}}
    }else if(a.state==='lyingDown'){a.progress=Math.min(1,a.progress+dt/4);if(a.progress>=1){Object.assign(a,{x:-1.3,z:-.5,state:'lying',progress:0});this.outSince=null;this.responseAt=null;this.session='本轮干预完成';this.assess();this.log('回床事件','躺下动作完成，确认在床');this.log('任务完成',`当前离床风险0；峰值${this.peak}`);}}
    if(this.responseAt!==null&&this.time>=this.responseAt)this.returnToBed();
    if(this.outSince!==null){const age=this.time-this.outSince;if(this.time>=this.nextCheck){this.assess();this.log('观察计时',`离床${Math.floor(age)}秒，风险${this.risk}，继续观察`);this.nextCheck+=120;}if(age>=300&&!this.notified){this.assess();this.notified=true;this.log('升级干预','再次提醒并模拟通知家属');}}
  }
}
