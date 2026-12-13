<script setup>
import {computed,onBeforeUnmount,onMounted,ref,watch} from 'vue';
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {formatTime} from '../workbench.js';
import {buildApartment,createRoute} from './apartmentScene.js';
import {createElderActor} from './elderActor.js';

const props=defineProps({
  world:{type:Object,required:true},
  layout:{type:Object,default:null},
  elder:{type:Object,default:null},
});
const host=ref();
const apartment=computed(()=>props.world.layout_id==='apartment-v1'&&props.layout?.id==='apartment-v1');
const showRoute=ref(false);
const showDevices=ref(false);
const showCane=ref(true);
const viewPreset=ref('iso');
const renderError=ref(false);

// Interactive HUD notifications triggered by real agent/world events
const voiceBanner=ref(null);
const familyCard=ref(null);
const faultRoom=ref(null);

let renderer,scene,camera,controls,elder,lamp,shade,ambient,sun,furniture,tableCup,animation,observer;
let previousFrame=0,apartmentRig=null,updateRoute,routeWorld,routeShown;
let voicePulse=0,notifyPulse=0,lastEventRun=null,lastEventId=0;
let cameraAnim=null;

const ISO_POS=new THREE.Vector3(5.3,8.9,9.6);
const ISO_TARGET=new THREE.Vector3(0,.28,.12);
const TOP_POS=new THREE.Vector3(.01,15.2,1.6);
const TOP_TARGET=new THREE.Vector3(0,0,0);

const outOfBed=computed(()=>props.world.outSince!=null||(props.world.actor?.state&&props.world.actor.state!=='lying'));
const litRoomsCount=computed(()=>{
  const map=props.world.lights;
  if(!map)return props.world.light?1:0;
  return Object.values(map).filter(Boolean).length;
});
const currentRoomLabel=computed(()=>{
  const id=props.world.current_room;
  return props.layout?.rooms?.[id]?.label||'卧室';
});
const doorAlertActive=computed(()=>{
  if(!apartment.value||!props.layout?.objects?.door)return false;
  const a=props.world.actor;
  if(a?.state==='looking')return true;
  if(props.world.current_room==='entry'){
    const d=props.layout.objects.door.access;
    return Math.hypot(a.x-d.x,a.z-d.z)<.9;
  }
  return false;
});
const voiceActive=ref(false);

function mesh(parent,geometry,color,x,y,z){
  const item=new THREE.Mesh(geometry,new THREE.MeshStandardMaterial({color,roughness:.82}));
  item.position.set(x,y,z);
  item.castShadow=item.receiveShadow=true;
  parent.add(item);
  return item;
}
function box(parent,w,h,d,color,x,y,z){
  return mesh(parent,new THREE.BoxGeometry(w,h,d),color,x,y,z);
}

function animateCameraTo(pos,target){
  if(!camera||!controls)return;
  cameraAnim={
    fromPos:camera.position.clone(),
    toPos:pos.clone(),
    fromTarget:controls.target.clone(),
    toTarget:target.clone(),
    t:0,
  };
}

function resetCamera(){
  viewPreset.value='iso';
  animateCameraTo(ISO_POS,ISO_TARGET);
}

function toggleTopView(){
  if(viewPreset.value==='top'){
    viewPreset.value='iso';
    animateCameraTo(ISO_POS,ISO_TARGET);
  }else{
    viewPreset.value='top';
    animateCameraTo(TOP_POS,TOP_TARGET);
  }
}

watch(showDevices,val=>{
  apartmentRig?.setDeviceLabelsVisible(val);
});
watch(showCane,val=>{
  elder?.setCaneVisible(val);
});
watch(()=>props.elder,profile=>{
  elder?.applyAppearance(profile||props.world.elder_profile);
},{deep:true});

function processEvents(world){
  if(world.run_id!==lastEventRun){
    lastEventRun=world.run_id;
    lastEventId=0;
    voicePulse=0;
    notifyPulse=0;
    voiceBanner.value=null;
    familyCard.value=null;
    faultRoom.value=null;
    voiceActive.value=false;
  }
  const events=world.events||[];
  for(const ev of events){
    if(ev.id<=lastEventId)continue;
    lastEventId=ev.id;
    const tool=ev.output?.action?.tool;
    if(ev.type==='工具成功'&&tool==='voice_reminder'){
      voicePulse=6.0;
      voiceActive.value=true;
      const speech=ev.output?.result?.speech||ev.output?.action?.speech;
      voiceBanner.value={
        time:formatTime(ev.time),
        text:speech?`智能音箱播报：“${speech}”`:'智能音箱已柔声播报：夜间请注意防滑，早点回床休息',
      };
    }else if(ev.type==='工具成功'&&tool==='notify_family'){
      notifyPulse=8.5;
      familyCard.value={
        time:formatTime(ev.time),
        title:'家属端 App 预警通知已推送',
        detail:'老人夜间离床持续未回床，请及时关注或电话确认安全',
      };
    }else if(ev.type==='工具失败'&&tool==='turn_on_light'){
      faultRoom.value=ev.output?.action?.room||world.current_room||'bedroom';
    }else if(ev.type==='工具成功'&&tool==='turn_on_light'){
      if(faultRoom.value===(ev.output?.action?.room||world.current_room))faultRoom.value=null;
    }else if(ev.type==='回床事件'||ev.type==='任务完成'){
      faultRoom.value=null;
    }
  }
}

function fitRoom(){
  const {width,height}=host.value.getBoundingClientRect();
  if(!width||!height)return;
  if(apartment.value){
    camera.aspect=width/height;
    camera.updateProjectionMatrix();
  }else{
    const [left,back,right,front]=[-2.45,-2.05,2.45,2.05];
    const bounds=new THREE.Box3();
    for(const x of [left,right]){
      for(const y of [-.16,2.7]){
        for(const z of [back,front]){
          bounds.expandByPoint(new THREE.Vector3(x,y,z).applyMatrix4(camera.matrixWorldInverse));
        }
      }
    }
    const center=bounds.getCenter(new THREE.Vector3());
    const size=bounds.getSize(new THREE.Vector3());
    const aspect=width/height;
    const halfHeight=Math.max(size.y,size.x/aspect)*.53;
    camera.left=center.x-halfHeight*aspect;
    camera.right=center.x+halfHeight*aspect;
    camera.top=center.y+halfHeight;
    camera.bottom=center.y-halfHeight;
    camera.updateProjectionMatrix();
  }
  renderer.setSize(width,height);
}

function buildLegacyRoom(){
  box(scene,4.8,.14,4,'#b9936b',0,-.07,0);
  box(scene,4.8,2.7,.1,'#d8d5cf',0,1.35,-2);
  box(scene,.1,2.7,4,'#c9d3dc',-2.4,1.35,0);
  box(scene,1.2,.3,2.1,'#795b42',-1.3,.2,-.5);
  box(scene,1.2,.18,2.1,'#e6e9e7',-1.3,.44,-.5);
  box(scene,1.18,.07,1.45,'#879cb3',-1.3,.565,-.2);
  box(scene,.83,.12,.38,'#f3eee4',-1.3,.59,-1.24);
  box(scene,1.25,.95,.1,'#795b42',-1.3,.475,-1.58);
  box(scene,.45,.55,.45,'#997753',-.3,.275,-1.35);
  box(scene,1.2,2,.6,'#9a856c',1.5,1,-1.65);
  box(scene,.04,.28,.04,'#b9a07e',-.3,.71,-1.35);
  shade=mesh(scene,new THREE.ConeGeometry(.17,.24,24),'#ffe8b0',-.3,.92,-1.35);
  shade.material.emissive.setHex(0xffba50);
  lamp=new THREE.PointLight(0xffbf77,6,4,2);
  lamp.position.set(-.3,.95,-1.2);
  scene.add(lamp);
  box(scene,.13,.11,.77,'#7d6250',2.3,.055,1.25);
  box(scene,.12,.78,.09,'#86664d',2.3,.39,.87);
  box(scene,.12,.78,.09,'#86664d',2.3,.39,1.63);
  const marker=new THREE.Mesh(new THREE.RingGeometry(.13,.17,32),new THREE.MeshBasicMaterial({color:0x3f73b2,side:THREE.DoubleSide}));
  marker.rotation.x=-Math.PI/2;
  marker.position.set(1.75,.012,1.25);
  scene.add(marker);
}

function addLegacyFurniture(objects){
  const {water,chair}=objects;
  furniture=new THREE.Group();
  scene.add(furniture);
  const table=new THREE.Group();
  const seat=new THREE.Group();
  table.position.set(water.x,0,water.z);
  seat.position.set(chair.x,0,chair.z);
  furniture.add(table,seat);
  box(table,.58,.09,.52,'#9f7751',0,.64,0);
  for(const x of [-.22,.22]){
    for(const z of [-.19,.19]){
      box(table,.06,.6,.06,'#77583f',x,.3,z);
      box(seat,.06,.39,.06,'#735b49',x*.8,.195,z*.8);
    }
  }
  tableCup=mesh(table,new THREE.CylinderGeometry(.085,.063,.14,16),'#62b8d0',-.12,.755,.08);
  box(seat,.44,.08,.43,'#ad8058',0,.43,0);
  box(seat,.44,.4,.08,'#9b724e',0,.65,.18);
}

function draw(frameTime){
  const w=props.world;
  const a=w.actor;
  const isApartment=apartment.value;
  const objects=isApartment?props.layout.objects:w.room_objects||{};
  if(!isApartment&&!furniture&&objects.water&&objects.chair)addLegacyFurniture(objects);
  if(furniture)furniture.visible=!!objects.water;
  if(tableCup)tableCup.visible=a.state!=='drinking';

  const seconds=Math.min(.06,(frameTime-(previousFrame||frameTime))/1000);
  previousFrame=frameTime;
  const realSec=frameTime/1000;

  processEvents(w);
  if(voicePulse>0){
    voicePulse=Math.max(0,voicePulse-seconds);
    if(voicePulse===0){
      voiceActive.value=false;
      voiceBanner.value=null;
    }
  }
  if(notifyPulse>0){
    notifyPulse=Math.max(0,notifyPulse-seconds);
  }

  // Smooth camera transition when clicking reset/top view
  if(cameraAnim&&controls){
    cameraAnim.t=Math.min(1,cameraAnim.t+seconds*2.8);
    const u=cameraAnim.t*cameraAnim.t*(3-2*cameraAnim.t);
    camera.position.lerpVectors(cameraAnim.fromPos,cameraAnim.toPos,u);
    controls.target.lerpVectors(cameraAnim.fromTarget,cameraAnim.toTarget,u);
    if(cameraAnim.t>=1)cameraAnim=null;
  }
  controls?.update();

  elder.applyAppearance(props.elder||w.elder_profile);
  elder.update(w,objects,isApartment,seconds,realSec);

  if(isApartment&&apartmentRig){
    apartmentRig.updateEnvironment(w,realSec,seconds,{
      voicePulse,
      notifyPulse,
      doorAlert:doorAlertActive.value,
      faultRoom:faultRoom.value,
    });
    apartmentRig.updateCutaway(camera);
    if(w!==routeWorld||showRoute.value!==routeShown){
      routeWorld=w;
      routeShown=showRoute.value;
      const moving=['walking','returning'].includes(a.state);
      const destination=w.targets?.at(-1);
      const water=objects.water.access;
      const goingForWater=destination&&Math.hypot(destination.x-water.x,destination.z-water.z)<.08;
      updateRoute(a,w.targets,moving&&routeShown,goingForWater?'#f59e0b':'#2dd4bf');
    }
  }else if(lamp){
    lamp.intensity=w.light?6:0;
    shade.material.emissiveIntensity=w.light?1:0;
    ambient.intensity=w.light?2:1.05;
    sun.intensity=w.light?1.8:.85;
  }

  renderer.render(scene,camera);
  animation=requestAnimationFrame(draw);
}

onMounted(()=>{
  const isApartment=apartment.value;
  scene=new THREE.Scene();
  scene.background=new THREE.Color(isApartment?'#222c38':'#dce6ed');

  if(isApartment){
    camera=new THREE.PerspectiveCamera(34,1.5,.5,65);
    camera.position.copy(ISO_POS);
    camera.lookAt(ISO_TARGET);
  }else{
    camera=new THREE.OrthographicCamera(-1,1,1,-1,.1,100);
    camera.position.set(3.1,8.9,8.5);
    camera.lookAt(0,.45,0);
  }
  camera.updateMatrixWorld();

  try{
    renderer=new THREE.WebGLRenderer({antialias:true});
  }catch{
    renderError.value=true;
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,2));
  renderer.shadowMap.enabled=true;
  renderer.shadowMap.type=THREE.PCFSoftShadowMap;
  host.value.appendChild(renderer.domElement);

  if(isApartment){
    // Soft nighttime architectural lighting: readable moonlight + warm floor bounce
    ambient=new THREE.HemisphereLight(0xc2d8f2,0x776b5e,1.32);
    sun=new THREE.DirectionalLight(0xd8e8fa,1.02);
    sun.position.set(-5.5,13.5,8.2);
    sun.castShadow=true;
    sun.shadow.mapSize.set(2048,2048);
    Object.assign(sun.shadow.camera,{left:-7.5,right:7.5,top:7,bottom:-7,near:2,far:32});
    sun.shadow.bias=-.0004;
    sun.shadow.normalBias=.035;
    const fill=new THREE.DirectionalLight(0xffe8cc,.38);
    fill.position.set(7,6,-5);
    scene.add(ambient,sun,fill);

    renderer.toneMapping=THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure=1.12;

    apartmentRig=buildApartment(scene,props.layout);
    tableCup=apartmentRig.cup;
    updateRoute=createRoute(scene);

    controls=new OrbitControls(camera,renderer.domElement);
    controls.target.copy(ISO_TARGET);
    controls.enableDamping=true;
    controls.dampingFactor=.08;
    controls.minPolarAngle=.12;
    controls.maxPolarAngle=Math.PI*.43;
    controls.minDistance=5.2;
    controls.maxDistance=25;
    controls.addEventListener('start',()=>{cameraAnim=null;});
    controls.update();
  }else{
    ambient=new THREE.HemisphereLight(0xe0ebff,0x665442,2);
    sun=new THREE.DirectionalLight(0xffffff,2);
    sun.position.set(3,7,4);
    sun.castShadow=true;
    scene.add(ambient,sun);
    buildLegacyRoom();
  }

  elder=createElderActor(scene);
  elder.setCaneVisible(showCane.value);
  elder.applyAppearance(props.elder||props.world.elder_profile);

  fitRoom();
  observer=new ResizeObserver(fitRoom);
  observer.observe(host.value);
  animation=requestAnimationFrame(draw);
});

onBeforeUnmount(()=>{
  cancelAnimationFrame(animation);
  observer?.disconnect();
  controls?.dispose();
  const materials=new Set(),geometries=new Set(),textures=new Set();
  scene?.traverse(object=>{
    if(object.geometry)geometries.add(object.geometry);
    for(const material of [object.material].flat().filter(Boolean)){
      materials.add(material);
      if(material.map)textures.add(material.map);
    }
    object.shadow?.dispose();
  });
  for(const resource of [...textures,...materials,...geometries])resource.dispose();
  renderer?.dispose();
  renderer?.domElement.remove();
});
</script>

<template>
  <section class="room-scene">
    <div class="scene-head">
      <div class="scene-head-left">
        <strong class="scene-title">{{apartment?`${(elder?.name||world.elder_name||'张建国')} · 居室实景`:'卧室实景'}}</strong>
        <span class="scene-clock">{{formatTime(world.time)}}<template v-if="world.speed>1"> · {{world.speed}}×</template></span>
      </div>
      <div v-if="apartment" class="scene-controls">
        <label class="scene-route-control"><input v-model="showDevices" type="checkbox"> 设施标注</label>
        <label class="scene-route-control"><input v-model="showRoute" type="checkbox"> 动线</label>
        <label class="scene-route-control"><input v-model="showCane" type="checkbox"> 拐杖</label>
        <button type="button" class="scene-cam-btn" @click="toggleTopView">{{viewPreset==='top'?'立体视角':'平面俯视'}}</button>
        <button type="button" class="scene-cam-btn" @click="resetCamera">复位</button>
      </div>
    </div>
    <div ref="host" class="viewport" :class="{'apartment-viewport':apartment}" role="img"
      :aria-label="apartment?'适老化一居室三维剖切场景':'卧室固定俯视场景'">
      <p v-if="renderError" class="scene-render-error">当前浏览器无法加载 3D 场景</p>

      <template v-if="apartment&&!renderError">
        <!-- Smart speaker voice broadcast banner -->
        <transition name="hud-fade">
          <div v-if="voiceBanner" class="hud-voice-banner" role="status">
            <span class="voice-bars" aria-hidden="true"><i></i><i></i><i></i></span>
            <div>
              <b>{{voiceBanner.text}}</b>
              <small>{{voiceBanner.time}}</small>
            </div>
          </div>
        </transition>

        <!-- Family mobile push notification card -->
        <transition name="hud-fade">
          <div v-if="familyCard" class="hud-family-card" role="alert">
            <div class="hud-family-head">
              <span class="hud-family-badge">家属通知</span>
              <time>{{familyCard.time}}</time>
              <button type="button" class="hud-close" aria-label="关闭通知" @click="familyCard=null">×</button>
            </div>
            <strong>{{familyCard.title}}</strong>
            <p>{{familyCard.detail}}</p>
          </div>
        </transition>

        <!-- Compact live sensor & care facility status strip -->
        <div class="hud-sensor-bar">
          <span class="sensor-chip" :class="{warn:outOfBed,ok:!outOfBed}">
            <i></i>离床垫 {{outOfBed?'离床':'在床'}}
          </span>
          <span class="sensor-chip active">
            <i></i>雷达 · {{currentRoomLabel}}
          </span>
          <span class="sensor-chip" :class="{warm:litRoomsCount>0}">
            <i></i>夜灯 {{litRoomsCount}}/6
          </span>
          <span v-if="voiceActive" class="sensor-chip active">
            <i></i>音箱播报中
          </span>
          <span class="sensor-chip" :class="{danger:doorAlertActive,ok:!doorAlertActive}">
            <i></i>门磁 {{doorAlertActive?'接近预警':'正常'}}
          </span>
        </div>

        <div class="hud-orbit-hint">拖拽旋转 · 滚轮缩放</div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.scene-head{
  display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;
  padding:9px 14px;background:#1a232e;border-bottom:1px solid rgba(255,255,255,.07);
  color:#d4dde6;font-size:12px;
}
.scene-head-left{display:flex;align-items:center;gap:10px}
.scene-title{white-space:nowrap;color:#f1f5f9;font-size:13px;font-weight:600}
.scene-clock{font-variant-numeric:tabular-nums;color:#94a3b8;font-size:12px}
.apartment-viewport{position:relative;height:auto;aspect-ratio:1.56;background:#222c38;overflow:hidden;cursor:grab}
.apartment-viewport:active{cursor:grabbing}
.scene-controls{display:flex;align-items:center;justify-content:flex-end;gap:6px 10px;flex-wrap:wrap}
.scene-route-control{display:inline-flex;align-items:center;gap:4px;white-space:nowrap;cursor:pointer;color:#cbd5e1;font-size:11.5px}
.scene-route-control input{margin:0;accent-color:#14b8a6}
.scene-cam-btn{padding:3px 9px;border:1px solid rgba(255,255,255,.14);border-radius:6px;background:rgba(255,255,255,.06);color:#e2e8f0;font-size:11.5px;cursor:pointer;line-height:1.4;transition:background .14s}
.scene-cam-btn:hover{background:rgba(255,255,255,.14);border-color:rgba(255,255,255,.26)}
.scene-render-error{margin:0;padding:1.1rem;color:#c7d3db;font-size:.9rem}

.hud-voice-banner{
  position:absolute;top:12px;right:12px;z-index:4;
  display:flex;align-items:center;gap:10px;
  padding:8px 13px;border-radius:10px;
  background:rgba(15,43,52,.88);border:1px solid rgba(56,189,248,.5);
  color:#e8f8ff;backdrop-filter:blur(6px);box-shadow:0 6px 20px rgba(0,0,0,.28);
  pointer-events:none;max-width:340px;
}
.hud-voice-banner b{display:block;font-size:12px;font-weight:600;line-height:1.35}
.hud-voice-banner small{font-size:10px;color:#93d5f0}
.voice-bars{display:inline-flex;align-items:flex-end;gap:2.5px;height:16px}
.voice-bars i{display:block;width:3px;border-radius:2px;background:#38bdf8;animation:vbar .9s ease-in-out infinite}
.voice-bars i:nth-child(2){animation-delay:.18s}
.voice-bars i:nth-child(3){animation-delay:.36s}
@keyframes vbar{0%,100%{height:5px;opacity:.6}50%{height:15px;opacity:1}}

.hud-family-card{
  position:absolute;right:12px;bottom:40px;z-index:5;width:250px;
  padding:10px 12px;border-radius:11px;
  background:rgba(36,24,28,.92);border:1px solid rgba(239,68,68,.55);
  color:#fff2f0;backdrop-filter:blur(8px);box-shadow:0 8px 24px rgba(0,0,0,.35);
}
.hud-family-head{display:flex;align-items:center;gap:6px;margin-bottom:4px;font-size:10px;color:#fca5a5}
.hud-family-badge{padding:1px 6px;border-radius:999px;background:#dc2626;color:#fff;font-weight:600}
.hud-close{margin-left:auto;border:0;background:transparent;color:#fca5a5;font-size:15px;line-height:1;cursor:pointer;padding:0 2px}
.hud-family-card strong{display:block;font-size:12px;margin-bottom:2px}
.hud-family-card p{margin:0;font-size:11px;color:#fbd5d5;line-height:1.4}

.hud-sensor-bar{
  position:absolute;left:10px;bottom:10px;z-index:3;
  display:flex;flex-wrap:wrap;gap:6px;pointer-events:none;
}
.sensor-chip{
  display:inline-flex;align-items:center;gap:5px;
  padding:3px 8px;border-radius:999px;
  background:rgba(16,23,32,.74);border:1px solid rgba(255,255,255,.12);
  color:#d9e4ec;font-size:11px;backdrop-filter:blur(5px);
}
.sensor-chip i{width:6px;height:6px;border-radius:50%;background:#7c8a96}
.sensor-chip.ok i{background:#34d399;box-shadow:0 0 6px #34d399}
.sensor-chip.active i{background:#38bdf8;box-shadow:0 0 6px #38bdf8}
.sensor-chip.warm i{background:#fbbf24;box-shadow:0 0 6px #fbbf24}
.sensor-chip.warn i{background:#f59e0b;box-shadow:0 0 6px #f59e0b}
.sensor-chip.danger{border-color:rgba(239,68,68,.55);color:#ffe4e4}
.sensor-chip.danger i{background:#ef4444;box-shadow:0 0 8px #ef4444}

.hud-orbit-hint{
  position:absolute;right:10px;bottom:10px;z-index:3;
  padding:2px 8px;border-radius:6px;
  background:rgba(16,23,32,.56);color:#a6b6c4;font-size:10px;pointer-events:none;
}

.hud-fade-enter-active,.hud-fade-leave-active{transition:opacity .28s ease,transform .28s ease}
.hud-fade-enter-from,.hud-fade-leave-to{opacity:0;transform:translateY(-6px)}
</style>
