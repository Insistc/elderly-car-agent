import test from 'node:test';
import assert from 'node:assert/strict';
import {ApiClient,pollDelayFor} from './api-client.js';
import {webcrypto} from 'node:crypto';
test('公网HTTP没有randomUUID时，重置和起床指令仍能发出且请求ID不同',async()=>{
  storage();const descriptor=Object.getOwnPropertyDescriptor(globalThis,'crypto');
  Object.defineProperty(globalThis,'crypto',{configurable:true,value:{getRandomValues:bytes=>webcrypto.getRandomValues(bytes)}});
  try{
    const calls=[];const client=new ApiClient(()=>{},()=>{});
    client.select({run_id:'old',version:0});client.poll=async()=>{};
    client.request=async(path,body)=>{calls.push({path,body});return {run_id:path.endsWith('/reset')?'new':'new',version:1};};
    assert.equal(await client.reset({mode:'rule'}),true);
    assert.equal(await client.command('rise'),true);
    assert.deepEqual(calls.map(c=>c.path),['/runs/old/reset','/runs/new/commands']);
    assert.equal(calls[1].body.name,'rise');
    for(const call of calls)assert.match(call.body.request_id,/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/);
    assert.notEqual(calls[0].body.request_id,calls[1].body.request_id);
  }finally{if(descriptor)Object.defineProperty(globalThis,'crypto',descriptor);else delete globalThis.crypto;}
});
function storage(){const values=new Map();globalThis.localStorage={getItem:k=>values.get(k)||null,setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};}
test('后端重启的较低检查点版本可恢复，旧进程响应不能覆盖',()=>{storage();let visible;const c=new ApiClient(s=>visible=s,()=>{});c.select({run_id:'a',epoch:'before',version:100});c.accept({run_id:'a',epoch:'after',version:90,paused:true});assert.equal(visible.paused,true);c.accept({run_id:'a',epoch:'before',version:101});assert.equal(visible.epoch,'after');});
test('旧版本与旧演示响应不能覆盖当前状态',()=>{storage();let visible;const c=new ApiClient(s=>visible=s,()=>{});c.select({run_id:'a',version:5});c.accept({run_id:'a',version:4});assert.equal(visible.version,5);c.select({run_id:'b',version:0});c.accept({run_id:'a',version:9});assert.equal(visible.run_id,'b');});
test('刷新恢复同一演示并补齐Trace，不创建新run',async()=>{storage();localStorage.setItem('care-run-v2','saved');let creates=0,visible;const c=new ApiClient(s=>visible=s,()=>{});c.request=async(path,body)=>{if(body)creates++;return path.endsWith('snapshot')?{run_id:'saved',version:10,seq:2,retired:false}:{entries:[{id:1},{id:2}],last_seq:2};};try{await c.start({});assert.equal(creates,0);assert.equal(visible.run_id,'saved');assert.equal(visible.events.length,2);await c.poll();assert.equal(visible.events.length,2);}finally{c.stop();}});
test('刷新已终止的旧卧室演示时，创建同配置的一居室预览',async()=>{
  storage();
  localStorage.setItem('care-run-v2','old');
  const saved={run_id:'old',version:8,seq:0,started:true,terminated:true,layout_id:'bedroom',
    scene:{id:'autonomous-night'},options:{mode:'llm',resident_mode:'llm',prior_wakes:2,layout_id:'bedroom'}};
  const preview={run_id:'new',version:0,seq:0,started:false,layout_id:'apartment-v1'};
  const requests=[];
  let visible;
  const client=new ApiClient(state=>{visible=state},()=>{});
  client.request=async(path,body)=>{
    requests.push({path,body});
    return path==='/runs/old/snapshot'?saved:preview;
  };
  try{
    await client.start({scenario_id:'autonomous-night',layout_id:'apartment-v1'});
    assert.deepEqual(requests.map(({path})=>path),['/runs/old/snapshot','/runs','/runs/new/snapshot']);
    assert.deepEqual(requests[1].body,{...saved.options,scenario_id:'autonomous-night',layout_id:'apartment-v1'});
    assert.equal(visible.layout_id,'apartment-v1');
    assert.equal(localStorage.getItem('care-run-v2'),'new');
  }finally{client.stop();}
});
test('刷新进行中的旧卧室演示时继续恢复该轮',async()=>{
  storage();
  localStorage.setItem('care-run-v2','old');
  const client=new ApiClient(()=>{},()=>{});
  const paths=[];
  client.request=async path=>{
    paths.push(path);
    return {run_id:'old',version:2,seq:0,started:true,paused:true,layout_id:'bedroom'};
  };
  try{
    await client.start({scenario_id:'autonomous-night',layout_id:'apartment-v1'});
    assert.deepEqual(paths,['/runs/old/snapshot','/runs/old/snapshot']);
    assert.equal(client.lastState.layout_id,'bedroom');
  }finally{client.stop();}
});
test('重置时旧的在途快照与Trace都被丢弃',async()=>{storage();let visible,resolve;const c=new ApiClient(s=>visible=s,()=>{});c.select({run_id:'old',version:1});c.request=path=>path.endsWith('snapshot')?new Promise(r=>resolve=r):Promise.resolve({entries:[{id:10}],last_seq:10});const pending=c.poll();c.select({run_id:'new',version:0});resolve({run_id:'old',version:100,seq:10});await pending;assert.equal(visible.run_id,'new');assert.equal(c.events.length,0);});
test('轮询频率随运行状态降低，后台页面最慢',()=>{
  assert.equal(pollDelayFor({paused:false,actor:{state:'walking'},llm:{}},false),250);
  assert.equal(pollDelayFor({paused:false,actor:{state:'standing'},session_status:'waiting_feedback',llm:{}},false),500);
  assert.equal(pollDelayFor({paused:true,actor:{state:'standing'},session_status:'waiting_feedback',llm:{}},false),1500);
  assert.equal(pollDelayFor({paused:false,actor:{state:'walking'},llm:{}},true),3000);
});
test('没有新序号时不请求Trace，有新事件时才增量读取',async()=>{
  storage();const c=new ApiClient(()=>{},()=>{});c.select({run_id:'a',version:0,seq:4});c.traceSeq=4;const calls=[];
  c.request=async path=>{calls.push(path);return {run_id:'a',version:1,seq:4,retired:false,actor:{state:'standing'}}};
  await c.poll();assert.deepEqual(calls,['/runs/a/snapshot']);
  c.request=async path=>{calls.push(path);return path.includes('/trace')?{entries:[{id:5}]}:{run_id:'a',version:2,seq:5,retired:false,actor:{state:'standing'}}};
  await c.poll();assert.equal(calls.at(-1),'/runs/a/trace?after_seq=4');assert.equal(c.traceSeq,5);
});
