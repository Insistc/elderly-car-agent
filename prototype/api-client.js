// Transport only: the server owns motion, simulation time, risk, policy and tools.
function requestId(){
  if(typeof globalThis.crypto.randomUUID==='function')return globalThis.crypto.randomUUID();
  // Public HTTP origins expose getRandomValues, but not randomUUID.
  const bytes=globalThis.crypto.getRandomValues(new Uint8Array(16));
  bytes[6]=(bytes[6]&0x0f)|0x40;bytes[8]=(bytes[8]&0x3f)|0x80;
  const hex=Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join('');
  return `${hex.slice(0,8)}-${hex.slice(8,12)}-${hex.slice(12,16)}-${hex.slice(16,20)}-${hex.slice(20)}`;
}
export function pollDelayFor(state,hidden=false){
  if(hidden)return 3000;
  if(!state)return 1000;
  const actorState=state.actor?.state;
  const isMoving=['rising','walking','returning','lyingDown'].includes(actorState);
  const agentBusy=state.llm?.busy||state.llm?.pending||['queued','thinking'].includes(state.llm?.status);
  if(!state.paused&&(isMoving||agentBusy||state.resident_llm?.status==='thinking'))return 250;
  if(!state.paused&&state.session_status==='waiting_feedback')return 500;
  return 1500;
}
export class ApiClient {
  constructor(onState,onStatus){this.onState=onState;this.onStatus=onStatus;this.runId=localStorage.getItem('care-run-v2');this.version=-1;this.traceSeq=0;this.events=[];this.inFlight=false;this.generation=0;this.busy=false;this.epoch=null;this.oldEpochs=new Set();this.lastState=null;this.running=false;this.timer=null;}
  async request(path,body,{method=body?'POST':'GET',timeout=5000}={}){
    const response=await fetch('/api/v1'+path,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined,signal:AbortSignal.timeout(timeout)});
    if(!response.ok){let data;try{data=await response.json();}catch{}const e=new Error(data?.detail?.message||`接口返回 ${response.status}`);e.status=response.status;throw e;}
    return response.json();
  }
  select(state){this.runId=state.run_id;localStorage.setItem('care-run-v2',this.runId);this.version=-1;this.traceSeq=0;this.events=[];this.epoch=null;this.oldEpochs.clear();this.generation++;this.accept(state);}
  accept(state){
    if(state.run_id!==this.runId||this.oldEpochs.has(state.epoch))return;
    if(state.epoch&&state.epoch!==this.epoch){if(this.epoch)this.oldEpochs.add(this.epoch);this.epoch=state.epoch;this.version=-1;}
    if(state.version<this.version)return;
    this.version=state.version;this.lastState=state;this.onState({...state,events:this.events});
  }
  scheduleNext(delay){
    if(!this.running)return;
    clearTimeout(this.timer);
    const hidden=typeof document!=='undefined'&&document.visibilityState==='hidden';
    this.timer=setTimeout(()=>{this.timer=null;this.poll();},delay??pollDelayFor(this.lastState,hidden));
  }
  async poll(){
    if(this.inFlight||!this.runId)return;
    this.inFlight=true;const id=this.runId,generation=this.generation;
    try{
      const state=await this.request(`/runs/${id}/snapshot`);
      if(generation!==this.generation)return;
      if(state.retired){this.onStatus('此演示已在其他页面重置，请点击重置开始新演示',false);return;}
      // Most snapshots do not contain new events. Only fetch Trace when seq advances.
      if(state.seq>this.traceSeq){
        const trace=await this.request(`/runs/${id}/trace?after_seq=${this.traceSeq}`);
        if(generation!==this.generation)return;
        // Do not display traces newer than the paired snapshot; refetch them next poll.
        const ids=new Set(this.events.map(e=>e.id));
        for(const e of trace.entries)if(e.id<=state.seq&&!ids.has(e.id)){this.events.push(e);ids.add(e.id);this.traceSeq=Math.max(this.traceSeq,e.id);}
      }
      this.accept(state);this.onStatus('后端已连接 · 每轮记录保存至 SQLite',true);
    }catch(e){this.onStatus('后端连接中断，画面已冻结；连接恢复后同步最新状态',false);}
    finally{this.inFlight=false;this.scheduleNext();}
  }
  async start(options={},defaults={}){
    try{
      let saved;
      if(this.runId){
        try{saved=await this.request(`/runs/${this.runId}/snapshot`);}
        catch(error){if(error.status!==404)throw error;}
      }
      const layoutChanged=options.layout_id&&saved?.layout_id!==options.layout_id;
      if(saved&&!saved.retired&&(!layoutChanged||(saved.started&&!saved.terminated))){
        this.select(saved);
      }else{
        // Keep the previous run readable and create an idle preview for the new layout.
        const previousOptions=saved&&!saved.retired&&saved.scene?.id===options.scenario_id?saved.options:null;
        this.select(await this.request('/runs',{...defaults,...previousOptions,...options}));
      }
      await this.poll();
    }catch(e){this.onStatus('无法连接后端，请启动 Python 服务后点击重试连接',false);}
    this.running=true;this.scheduleNext();
  }
  async command(name,value){
    if(this.busy||!this.runId)return;this.busy=true;
    try{const state=await this.request(`/runs/${this.runId}/commands`,{request_id:requestId(),name,value});this.accept(state);await this.poll();return true;}
    catch(e){this.onStatus(e.message,false);return false;}finally{this.busy=false;}
  }
  async reset(options){
    if(this.busy)return;this.busy=true;
    try{const state=await this.request(this.runId?`/runs/${this.runId}/reset`:'/runs',this.runId?{...options,request_id:requestId()}:options);this.select(state);await this.poll();return true;}
    catch(e){if(e.status===404){this.runId=null;localStorage.removeItem('care-run-v2');}this.onStatus(e.message,false);return false;}finally{this.busy=false;}
  }
  stop(){this.running=false;clearTimeout(this.timer);this.timer=null;}
}
