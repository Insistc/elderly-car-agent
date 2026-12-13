import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';

function smoothstep(edge0,edge1,x){
  const t=THREE.MathUtils.clamp((x-edge0)/(edge1-edge0),0,1);
  return t*t*(3-2*t);
}

function makeCanvasTexture(draw,w=256,h=256){
  const canvas=document.createElement('canvas');
  canvas.width=w;
  canvas.height=h;
  draw(canvas.getContext('2d'),w,h);
  const tex=new THREE.CanvasTexture(canvas);
  tex.colorSpace=THREE.SRGBColorSpace;
  tex.anisotropy=4;
  return tex;
}

function createFaceTexture(female=false){
  return makeCanvasTexture((ctx,w,h)=>{
    const grad=ctx.createLinearGradient(0,0,0,h);
    grad.addColorStop(0,female?'#edd0b7':'#e8c6a8');
    grad.addColorStop(.55,female?'#e5bfa1':'#e0b695');
    grad.addColorStop(1,female?'#d4ab8c':'#cfa382');
    ctx.fillStyle=grad;
    ctx.fillRect(0,0,w,h);

    const cx=w*0.5, cy=h*0.52;

    // Gentle cheek warmth
    for(const dir of [-1,1]){
      const cg=ctx.createRadialGradient(cx+dir*44,cy+22,4,cx+dir*44,cy+22,36);
      cg.addColorStop(0,female?'rgba(222,126,118,0.28)':'rgba(216,136,120,0.22)');
      cg.addColorStop(1,'rgba(216,136,120,0)');
      ctx.fillStyle=cg;
      ctx.beginPath();
      ctx.arc(cx+dir*44,cy+22,36,0,Math.PI*2);
      ctx.fill();
    }

    // Subtle forehead creases
    ctx.strokeStyle='rgba(155,108,82,0.26)';
    ctx.lineWidth=2.0;
    ctx.lineCap='round';
    for(const dy of [-52,-42]){
      ctx.beginPath();
      ctx.moveTo(cx-32,cy+dy);
      ctx.quadraticCurveTo(cx,cy+dy-4,cx+32,cy+dy);
      ctx.stroke();
    }

    // Eyebrows (thinner, softer arch for female elders)
    ctx.strokeStyle=female?'#969ca2':'#9ea3a8';
    ctx.lineWidth=female?4.2:6;
    for(const dir of [-1,1]){
      ctx.beginPath();
      ctx.moveTo(cx+dir*14,cy-22);
      ctx.quadraticCurveTo(cx+dir*32,cy-(female?32:29),cx+dir*49,cy-19);
      ctx.stroke();
    }

    // Kind eyes
    for(const dir of [-1,1]){
      const ex=cx+dir*31, ey=cy-4;
      ctx.fillStyle='rgba(145,102,78,0.14)';
      ctx.beginPath();
      ctx.ellipse(ex,ey+1,18,12,0,0,Math.PI*2);
      ctx.fill();
      ctx.fillStyle='#f7f3ee';
      ctx.beginPath();
      ctx.ellipse(ex,ey,12,7.8,0,0,Math.PI*2);
      ctx.fill();
      ctx.fillStyle='#3b2f2a';
      ctx.beginPath();
      ctx.arc(ex,ey,5.6,0,Math.PI*2);
      ctx.fill();
      ctx.fillStyle='#ffffff';
      ctx.beginPath();
      ctx.arc(ex-2,ey-2,1.8,0,Math.PI*2);
      ctx.fill();
      ctx.strokeStyle='#5a4236';
      ctx.lineWidth=2.4;
      ctx.beginPath();
      ctx.arc(ex,ey+2,13,Math.PI*1.12,Math.PI*1.88);
      ctx.stroke();
      ctx.strokeStyle='rgba(145,98,74,0.32)';
      ctx.lineWidth=1.7;
      for(const a of [-0.25,0.1,0.45]){
        ctx.beginPath();
        ctx.moveTo(ex+dir*14,ey+1);
        ctx.lineTo(ex+dir*23,ey+1+a*15);
        ctx.stroke();
      }
      ctx.strokeStyle='rgba(150,100,76,0.26)';
      ctx.lineWidth=2.2;
      ctx.beginPath();
      ctx.moveTo(cx+dir*16,cy+15);
      ctx.quadraticCurveTo(cx+dir*30,cy+30,cx+dir*26,cy+47);
      ctx.stroke();
    }

    // Gentle warm smile
    ctx.strokeStyle=female?'#b5645c':'#a86657';
    ctx.lineWidth=3.6;
    ctx.beginPath();
    ctx.moveTo(cx-19,cy+41);
    ctx.quadraticCurveTo(cx,cy+50,cx+19,cy+41);
    ctx.stroke();
  },512,512);
}

function createKnitTexture(baseHex,stripeHex){
  return makeCanvasTexture((ctx,w,h)=>{
    ctx.fillStyle=baseHex;
    ctx.fillRect(0,0,w,h);
    ctx.strokeStyle=stripeHex;
    ctx.lineWidth=2;
    for(let y=0;y<h;y+=8){
      for(let x=0;x<w;x+=10){
        ctx.beginPath();
        ctx.moveTo(x,y);
        ctx.lineTo(x+4,y+5);
        ctx.lineTo(x+8,y);
        ctx.stroke();
      }
    }
  },256,256);
}

function createHairTexture(){
  return makeCanvasTexture((ctx,w,h)=>{
    ctx.fillStyle='#cfd4da';
    ctx.fillRect(0,0,w,h);
    for(let i=0;i<360;i++){
      const x=(i*37)%w;
      const shade=i%3===0?'#eaedf0':i%3===1?'#b5bcc4':'#dde1e6';
      ctx.strokeStyle=shade;
      ctx.lineWidth=1.5+(i%2);
      ctx.beginPath();
      ctx.moveTo(x,0);
      ctx.bezierCurveTo(x+6,h*.35,x-6,h*.7,x+2,h);
      ctx.stroke();
    }
  },256,256);
}

const APPEARANCES={
  E001:{
    // 张建国：78岁男，沉稳蓝灰针织开衫、银白短发、细金框眼镜
    female:false,
    scale:1.02,
    stoop:.085,
    skin:'#e0b695',
    cardigan:'#4f6f7f',
    cuff:'#3c5664',
    shirt:'#ece6db',
    pants:'#3c4a59',
    slipper:'#7d5d47',
    hair:'#dce0e4',
    hairStyle:'short_male',
    glasses:true,
    cane:'#6e492e',
  },
  E002:{
    // 李桂兰：82岁女，温婉梅子藕粉开衫、雪白盘发发髻、细框眼镜、略娇小轻驼
    female:true,
    scale:.94,
    stoop:.115,
    skin:'#e5bfa1',
    cardigan:'#9c6676',
    cuff:'#7a4c5b',
    shirt:'#f6efe8',
    pants:'#4d535c',
    slipper:'#8f4f53',
    hair:'#edf0f3',
    hairStyle:'bun_female',
    glasses:true,
    cane:'#8c6647',
  },
  E003:{
    // 王秀英：75岁女，淡雅鼠尾草青绿开衫、灰白齐耳短发、无眼镜
    female:true,
    scale:.96,
    stoop:.078,
    skin:'#e6c1a3',
    cardigan:'#567c6b',
    cuff:'#3f5e50',
    shirt:'#f4efe4',
    pants:'#595248',
    slipper:'#8a7056',
    hair:'#b8bec6',
    hairStyle:'bob_female',
    glasses:false,
    cane:'#78573b',
  },
};

function resolveAppearance(profile){
  if(!profile)return APPEARANCES.E001;
  if(APPEARANCES[profile.id])return APPEARANCES[profile.id];
  if(profile.gender==='女'){
    return (profile.age||76)>=80?APPEARANCES.E002:APPEARANCES.E003;
  }
  return APPEARANCES.E001;
}

/**
 * Compute natural sleep turning curve (returns roll in radians, -0.7..+0.7).
 * Cycle: 42 seconds -> supine -> turn right -> rest -> supine -> turn left -> rest -> supine.
 */
function sleepTurnProfile(t){
  const c=((t%42)+42)%42;
  let roll=0;
  if(c>=8&&c<12){
    roll=smoothstep(8,12,c)*.74;
  }else if(c>=12&&c<21){
    roll=.74;
  }else if(c>=21&&c<25){
    roll=(1-smoothstep(21,25,c))*.74;
  }else if(c>=29&&c<33){
    roll=-smoothstep(29,33,c)*.68;
  }else if(c>=33&&c<38){
    roll=-.68;
  }else if(c>=38&&c<42){
    roll=-(1-smoothstep(38,42,c))*.68;
  }
  return roll;
}

export function createElderActor(scene){
  const root=new THREE.Group();
  root.name='elder-actor';
  scene.add(root);

  const maleFaceTex=createFaceTexture(false);
  const femaleFaceTex=createFaceTexture(true);
  const knitPatternTex=createKnitTexture('#ffffff','rgba(0,0,0,0.08)');
  const hairTex=createHairTexture();

  const skinMat=new THREE.MeshStandardMaterial({color:'#e0b695',roughness:.72});
  const faceMat=new THREE.MeshStandardMaterial({map:maleFaceTex,roughness:.7});
  const hairMat=new THREE.MeshStandardMaterial({map:hairTex,color:'#dce0e4',roughness:.82});
  const hairPinMat=new THREE.MeshStandardMaterial({color:'#7d3c47',roughness:.45,metalness:.2});
  const cardiganMat=new THREE.MeshStandardMaterial({map:knitPatternTex,color:'#4f6f7f',roughness:.88});
  const cuffMat=new THREE.MeshStandardMaterial({color:'#3c5664',roughness:.88});
  const shirtMat=new THREE.MeshStandardMaterial({color:'#ece6db',roughness:.86});
  const pantsMat=new THREE.MeshStandardMaterial({map:knitPatternTex,color:'#3c4a59',roughness:.88});
  const sockMat=new THREE.MeshStandardMaterial({color:'#dbd3c4',roughness:.9});
  const slipperMat=new THREE.MeshStandardMaterial({color:'#7d5d47',roughness:.86});
  const soleMat=new THREE.MeshStandardMaterial({color:'#3b3530',roughness:.92});
  const buttonMat=new THREE.MeshStandardMaterial({color:'#433226',roughness:.5,metalness:.1});
  const metalMat=new THREE.MeshStandardMaterial({color:'#9f8a64',roughness:.35,metalness:.75});
  const lensMat=new THREE.MeshStandardMaterial({color:'#e8f2f5',transparent:true,opacity:.26,roughness:.15,metalness:.1});
  const caneWoodMat=new THREE.MeshStandardMaterial({color:'#6e492e',roughness:.58});
  const rubberMat=new THREE.MeshStandardMaterial({color:'#2c2c2c',roughness:.9});

  function addMesh(parent,geo,mat,x=0,y=0,z=0){
    const m=new THREE.Mesh(geo,mat);
    m.position.set(x,y,z);
    m.castShadow=true;
    m.receiveShadow=true;
    parent.add(m);
    return m;
  }

  // Body pivot sits at pelvis height (~0.84m standing)
  const body=new THREE.Group();
  body.position.set(0,.84,0);
  root.add(body);

  // Intermediate sleepRoll pivot allows rolling around spine axis while supine on bed!
  const sleepRoll=new THREE.Group();
  body.add(sleepRoll);

  // Pelvis / hips
  addMesh(sleepRoll,new RoundedBoxGeometry(.29,.15,.19,3,.05),pantsMat,0,0,0);

  // Spine / Torso
  const spine=new THREE.Group();
  spine.position.set(0,.06,0);
  sleepRoll.add(spine);

  addMesh(spine,new RoundedBoxGeometry(.31,.24,.20,3,.055),cardiganMat,0,.11,0);
  addMesh(spine,new RoundedBoxGeometry(.34,.27,.21,3,.06),cardiganMat,0,.31,-.005);
  addMesh(spine,new RoundedBoxGeometry(.325,.05,.21,2,.02),cuffMat,0,0,0);
  addMesh(spine,new RoundedBoxGeometry(.10,.26,.04,2,.015),shirtMat,0,.33,.093);
  for(const dir of [-1,1]){
    addMesh(spine,new RoundedBoxGeometry(.032,.40,.032,2,.01),cuffMat,dir*.045,.21,.098);
    addMesh(spine,new RoundedBoxGeometry(.088,.082,.018,2,.012),cuffMat,dir*.095,.10,.103);
  }
  for(const by of [.08,.16,.24,.32]){
    addMesh(spine,new THREE.CylinderGeometry(.011,.011,.012,10),buttonMat,.032,by,.115).rotation.x=Math.PI/2;
  }
  const collar=addMesh(spine,new THREE.TorusGeometry(.088,.024,8,18),cuffMat,0,.445,-.005);
  collar.rotation.x=Math.PI/2+.16;

  // Neck
  addMesh(spine,new THREE.CylinderGeometry(.048,.054,.095,14),skinMat,0,.475,.006);

  // Head pivot
  const head=new THREE.Group();
  head.position.set(0,.585,.018);
  spine.add(head);

  const cranium=addMesh(head,new THREE.SphereGeometry(.118,28,22),faceMat,0,0,0);
  cranium.scale.set(.93,1.06,.98);
  cranium.rotation.y=-Math.PI/2;

  const nose=addMesh(head,new THREE.ConeGeometry(.017,.044,10),skinMat,0,-.006,.116);
  nose.rotation.x=Math.PI/2+.15;
  nose.scale.set(.85,1,.75);

  for(const dir of [-1,1]){
    const ear=addMesh(head,new THREE.SphereGeometry(.024,10,8),skinMat,dir*.108,-.004,-.005);
    ear.scale.set(.52,1.1,.75);
  }

  // Base silver hair cap
  const hairCap=addMesh(head,new THREE.SphereGeometry(.124,24,16,0,Math.PI*2,0,Math.PI*.56),hairMat,0,.014,-.008);
  hairCap.scale.set(.96,1.04,1.02);
  hairCap.rotation.x=-.22;
  const hairBack=addMesh(head,new THREE.SphereGeometry(.116,18,12),hairMat,0,.008,-.032);
  hairBack.scale.set(.97,.95,.88);

  // Male short side-part wave
  const hairMaleGroup=new THREE.Group();
  head.add(hairMaleGroup);
  const hairFront=addMesh(hairMaleGroup,new RoundedBoxGeometry(.16,.042,.085,3,.02),hairMat,-.008,.102,.042);
  hairFront.rotation.set(.22,.08,-.06);
  for(const dir of [-1,1]){
    const temple=addMesh(hairMaleGroup,new RoundedBoxGeometry(.032,.072,.082,2,.015),hairMat,dir*.099,.028,-.01);
    temple.rotation.z=dir*.12;
  }

  // Female bun hairstyle (李桂兰: 优雅盘发 + 脑后银白发髻 + 发圈)
  const hairBunGroup=new THREE.Group();
  hairBunGroup.visible=false;
  head.add(hairBunGroup);
  addMesh(hairBunGroup,new THREE.SphereGeometry(.066,18,14),hairMat,0,.02,-.135);
  const bunBand=addMesh(hairBunGroup,new THREE.TorusGeometry(.054,.011,8,18),hairPinMat,0,.02,-.105);
  bunBand.rotation.x=.12;
  for(const dir of [-1,1]){
    const sideWave=addMesh(hairBunGroup,new THREE.SphereGeometry(.062,14,12),hairMat,dir*.092,.022,-.005);
    sideWave.scale.set(.55,1.25,1.15);
  }
  const bangsSoft=addMesh(hairBunGroup,new RoundedBoxGeometry(.17,.044,.075,3,.022),hairMat,0,.095,.052);
  bangsSoft.rotation.x=.28;

  // Female bob hairstyle (王秀英: 饱满齐耳内扣短发)
  const hairBobGroup=new THREE.Group();
  hairBobGroup.visible=false;
  head.add(hairBobGroup);
  for(const dir of [-1,1]){
    const bobSide=addMesh(hairBobGroup,new RoundedBoxGeometry(.052,.165,.145,3,.025),hairMat,dir*.102,-.018,-.012);
    bobSide.rotation.z=dir*.08;
  }
  addMesh(hairBobGroup,new RoundedBoxGeometry(.19,.15,.085,3,.03),hairMat,0,-.022,-.095);
  const bobTop=addMesh(hairBobGroup,new RoundedBoxGeometry(.18,.048,.095,3,.024),hairMat,0,.102,.048);
  bobTop.rotation.x=.24;

  // Reading glasses
  const glasses=new THREE.Group();
  glasses.position.set(0,.006,.112);
  head.add(glasses);
  for(const dir of [-1,1]){
    const rim=addMesh(glasses,new THREE.TorusGeometry(.027,.0034,8,20),metalMat,dir*.038,0,0);
    rim.scale.set(1.12,.88,1);
    const lens=addMesh(glasses,new THREE.CircleGeometry(.025,16),lensMat,dir*.038,0,-.001);
    lens.scale.set(1.12,.88,1);
    addMesh(glasses,new THREE.BoxGeometry(.004,.004,.115),metalMat,dir*.068,.004,-.056);
  }
  addMesh(glasses,new THREE.BoxGeometry(.022,.004,.004),metalMat,0,.003,0);

  // Arms
  function buildArm(side){
    const shoulder=new THREE.Group();
    shoulder.position.set(side*.205,.405,0);
    spine.add(shoulder);
    addMesh(shoulder,new THREE.SphereGeometry(.058,14,12),cardiganMat,0,0,0);
    addMesh(shoulder,new THREE.CylinderGeometry(.047,.041,.24,14),cardiganMat,0,-.12,0);

    const elbow=new THREE.Group();
    elbow.position.set(0,-.24,0);
    shoulder.add(elbow);
    addMesh(elbow,new THREE.SphereGeometry(.041,12,10),cardiganMat,0,0,0);
    addMesh(elbow,new THREE.CylinderGeometry(.040,.032,.22,14),cardiganMat,0,-.11,0);
    addMesh(elbow,new THREE.CylinderGeometry(.035,.034,.032,12),cuffMat,0,-.215,0);

    const hand=new THREE.Group();
    hand.position.set(0,-.245,0);
    elbow.add(hand);
    addMesh(hand,new RoundedBoxGeometry(.046,.072,.058,2,.018),skinMat,0,-.028,.006);
    addMesh(hand,new RoundedBoxGeometry(.022,.036,.022,2,.008),skinMat,-side*.025,-.018,.028);

    return {shoulder,elbow,hand};
  }

  const leftArm=buildArm(-1);
  const rightArm=buildArm(1);

  // Wooden walking cane
  const cane=new THREE.Group();
  cane.position.set(-.012,-.035,.025);
  leftArm.hand.add(cane);
  const crook=addMesh(cane,new THREE.TorusGeometry(.044,.012,8,16,Math.PI),caneWoodMat,0,.01,-.044);
  crook.rotation.y=Math.PI/2;
  addMesh(cane,new THREE.CylinderGeometry(.012,.010,.76,12),caneWoodMat,0,-.38,0);
  addMesh(cane,new THREE.CylinderGeometry(.014,.014,.022,12),metalMat,0,-.04,0);
  addMesh(cane,new THREE.CylinderGeometry(.013,.017,.036,12),rubberMat,0,-.77,0);

  // Drinking mug
  const handCup=new THREE.Group();
  handCup.position.set(0,-.042,.055);
  handCup.rotation.x=Math.PI/2;
  rightArm.hand.add(handCup);
  const mugMat=new THREE.MeshStandardMaterial({color:'#5d8f86',roughness:.35});
  addMesh(handCup,new THREE.CylinderGeometry(.044,.037,.088,16),mugMat,0,0,0);
  addMesh(handCup,new THREE.CylinderGeometry(.038,.038,.008,14),new THREE.MeshStandardMaterial({color:'#d8ebf0',roughness:.2}),0,.038,0);
  addMesh(handCup,new THREE.TorusGeometry(.024,.006,8,14),mugMat,.044,0,0);
  handCup.visible=false;

  // Legs
  function buildLeg(side){
    const hip=new THREE.Group();
    hip.position.set(side*.092,-.04,0);
    sleepRoll.add(hip);
    addMesh(hip,new THREE.SphereGeometry(.065,14,10),pantsMat,0,0,0);
    addMesh(hip,new THREE.CylinderGeometry(.066,.054,.38,14),pantsMat,0,-.19,0);

    const knee=new THREE.Group();
    knee.position.set(0,-.38,0);
    hip.add(knee);
    addMesh(knee,new THREE.SphereGeometry(.052,12,10),pantsMat,0,0,0);
    addMesh(knee,new THREE.CylinderGeometry(.052,.042,.36,14),pantsMat,0,-.18,0);
    addMesh(knee,new THREE.CylinderGeometry(.036,.033,.055,12),sockMat,0,-.375,0);

    const foot=new THREE.Group();
    foot.position.set(0,-.405,.032);
    knee.add(foot);
    addMesh(foot,new RoundedBoxGeometry(.092,.048,.195,3,.02),slipperMat,0,.012,0);
    addMesh(foot,new RoundedBoxGeometry(.096,.016,.202,2,.006),soleMat,0,-.012,0);

    return {hip,knee,foot};
  }

  const leftLeg=buildLeg(-1);
  const rightLeg=buildLeg(1);

  const shadowDisc=new THREE.Mesh(
    new THREE.CircleGeometry(.28,24),
    new THREE.MeshBasicMaterial({color:'#1c1915',transparent:true,opacity:.22,depthWrite:false}),
  );
  shadowDisc.rotation.x=-Math.PI/2;
  shadowDisc.position.y=.006;
  root.add(shadowDisc);

  const targetPos=new THREE.Vector3();
  let gait=0;
  let renderedRun=null;
  let showCane=true;
  let currentAppearance=APPEARANCES.E001;
  let currentProfileKey='';

  function applyAppearance(profile){
    const key=`${profile?.id||''}:${profile?.gender||''}:${profile?.age||''}`;
    if(key===currentProfileKey)return;
    currentProfileKey=key;
    const spec=resolveAppearance(profile);
    currentAppearance=spec;
    root.scale.setScalar(spec.scale);
    skinMat.color.set(spec.skin);
    faceMat.map=spec.female?femaleFaceTex:maleFaceTex;
    faceMat.needsUpdate=true;
    cardiganMat.color.set(spec.cardigan);
    cuffMat.color.set(spec.cuff);
    shirtMat.color.set(spec.shirt);
    pantsMat.color.set(spec.pants);
    slipperMat.color.set(spec.slipper);
    hairMat.color.set(spec.hair);
    caneWoodMat.color.set(spec.cane);
    glasses.visible=spec.glasses;
    hairMaleGroup.visible=spec.hairStyle==='short_male';
    hairBunGroup.visible=spec.hairStyle==='bun_female';
    hairBobGroup.visible=spec.hairStyle==='bob_female';
  }

  function setCaneVisible(visible){
    showCane=visible;
  }

  function lerpAngle(current,target,alpha){
    const delta=target-current;
    return current+Math.atan2(Math.sin(delta),Math.cos(delta))*alpha;
  }

  function update(world,objects,isApartment,dt,realSec=0){
    const a=world.actor;
    const newRun=renderedRun!==world.run_id;
    renderedRun=world.run_id;
    const ease=newRun?1:1-Math.exp(-dt*12);
    const sleepClock=(world.started&&!world.paused)?world.time:(realSec+7.2);
    const t=world.started?world.time:realSec;
    const breath=Math.sin(sleepClock*1.65)*.018;

    const moving=['walking','returning'].includes(a.state);
    if(moving&&!world.paused){
      gait+=dt*5.8*Math.min(world.speed||1,2.2);
    }

    targetPos.set(a.x,0,a.z);
    let rootYaw=root.rotation.y;
    let bodyY=.84;
    let bodyPitch=0;
    let bodyRoll=0;
    let rollAngle=0;
    let spinePitch=currentAppearance.stoop+breath*.5;
    let spineYaw=0;
    let headPitch=-.04;
    let headYaw=0;

    let lHipX=0, rHipX=0, lKneeX=0, rKneeX=0;
    let lShoulderX=0, rShoulderX=0, lShoulderZ=.06, rShoulderZ=-.06;
    let lElbowX=-.18, rElbowX=-.16;
    let caneOn=showCane;
    let cupOn=false;
    let shadowOpacity=.22;

    const inBedBlend=a.state==='lying'?0:a.state==='rising'?a.progress:a.state==='lyingDown'?1-a.progress:1;

    if(inBedBlend<1){
      const bed=isApartment
        ?objects.bed
        :{x:-1.3,z:-.5,width:1.2,depth:2.1,height:.53,access:{x:-.35,z:.15}};
      const bedTop=(bed.height??.5)+.09;
      const lieZ=bed.z+.06;
      const edgeX=bed.x+(bed.width||1.4)*.5-.16;
      const edgeZ=THREE.MathUtils.lerp(bed.z+.22,bed.access.z,.5);

      const sitUp=smoothstep(0,.44,inBedBlend);
      const standUp=smoothstep(.44,1,inBedBlend);

      if(inBedBlend<=.001){
        // Lifelike nighttime sleep with smooth periodic turning onto left/right side
        const turn=sleepTurnProfile(sleepClock);
        const turnMag=Math.abs(turn)/.74;
        const turnDir=Math.sign(turn);
        rollAngle=turn;

        targetPos.set(bed.x+turn*.10,0,lieZ);
        rootYaw=0;
        bodyY=bedTop+turnMag*.032;
        bodyPitch=-Math.PI/2;
        spinePitch=breath*.5+turnMag*.06;
        // Natural head tilt & gentle sleep glance following turn
        headYaw=turn*.28+.06*Math.sin(sleepClock*.4);
        headPitch=.08-turnMag*.04;

        // Knees flex comfortably when rolling onto side (fetal-relaxed side-lying posture)
        const upperBend=turnMag*.48;
        const lowerBend=turnMag*.26;
        lHipX=-.06-(turnDir>0?upperBend:lowerBend);
        rHipX=-.04-(turnDir<0?upperBend:lowerBend);
        lKneeX=.10+(turnDir>0?turnMag*.68:turnMag*.38);
        rKneeX=.08+(turnDir<0?turnMag*.68:turnMag*.38);

        // Upper arm reaches gently across torso/pillow when side-lying
        lShoulderX=.06-(turnDir>0?turnMag*.52:turnMag*.18);
        rShoulderX=.06-(turnDir<0?turnMag*.52:turnMag*.18);
        lShoulderZ=.14-(turnDir>0?turnMag*.24:0);
        rShoulderZ=-.14+(turnDir<0?turnMag*.24:0);
        lElbowX=-.22-(turnDir>0?turnMag*.68:turnMag*.18);
        rElbowX=-.26-(turnDir<0?turnMag*.68:turnMag*.18);

        caneOn=false;
        shadowOpacity=0;
      }else{
        const x1=THREE.MathUtils.lerp(bed.x,edgeX,sitUp);
        const z1=THREE.MathUtils.lerp(lieZ,edgeZ,sitUp);
        targetPos.set(
          THREE.MathUtils.lerp(x1,bed.access.x,standUp),
          0,
          THREE.MathUtils.lerp(z1,bed.access.z,standUp),
        );
        rootYaw=THREE.MathUtils.lerp(0,Math.PI/2,sitUp);
        bodyPitch=THREE.MathUtils.lerp(-Math.PI/2,0,sitUp);
        const seatedY=(bed.height??.5)+.06;
        bodyY=THREE.MathUtils.lerp(
          THREE.MathUtils.lerp(bedTop,seatedY,sitUp),
          .84,
          standUp,
        );
        const bendFactor=sitUp*(1-standUp);
        lHipX=-1.38*bendFactor;
        rHipX=-1.38*bendFactor;
        lKneeX=1.34*bendFactor;
        rKneeX=1.34*bendFactor;
        spinePitch=currentAppearance.stoop+.34*Math.sin(standUp*Math.PI);
        lShoulderX=-.25*bendFactor;
        rShoulderX=.3*bendFactor;
        lElbowX=-.45*bendFactor-.15;
        rElbowX=-.35*bendFactor-.15;
        caneOn=showCane&&standUp>.72;
        shadowOpacity=.22*standUp;
      }
    }else if(moving){
      const goal=world.targets?.[0];
      if(goal)rootYaw=Math.atan2(goal.x-a.x,goal.z-a.z);
      const stride=Math.sin(gait);
      const liftL=Math.max(0,Math.cos(gait));
      const liftR=Math.max(0,-Math.cos(gait));
      lHipX=-stride*.36;
      rHipX=stride*.36;
      lKneeX=liftL*.48+.06;
      rKneeX=liftR*.48+.06;
      bodyY=.835+Math.abs(Math.cos(gait))*.018;
      bodyRoll=stride*.032;
      spinePitch=currentAppearance.stoop+.04;
      spineYaw=-stride*.05;
      rShoulderX=-stride*.26;
      rElbowX=-.24-Math.max(0,stride)*.14;
      if(showCane){
        lShoulderX=-.14+stride*.18;
        lElbowX=-.26-Math.max(0,-stride)*.1;
      }else{
        lShoulderX=stride*.26;
        lElbowX=-.24-Math.max(0,-stride)*.14;
      }
    }else if(a.state==='seated'){
      if(isApartment&&objects.chair){
        targetPos.set(objects.chair.x,0,objects.chair.z+.16);
        rootYaw=0;
      }else{
        rootYaw=Math.PI;
      }
      bodyY=.485;
      spinePitch=-.06+breath*.4;
      headPitch=.04;
      headYaw=Math.sin(t*.55)*.14;
      lHipX=-1.46;
      rHipX=-1.46;
      lKneeX=1.42;
      rKneeX=1.42;
      lShoulderX=-.34;
      rShoulderX=-.34;
      lElbowX=-.86;
      rElbowX=-.86;
      lShoulderZ=.14;
      rShoulderZ=-.14;
      caneOn=false;
      shadowOpacity=.12;
    }else if(a.state==='using_bathroom'&&objects.toilet){
      targetPos.set(objects.toilet.x-.16,0,objects.toilet.z);
      rootYaw=-Math.PI/2;
      bodyY=.475;
      spinePitch=.09+breath*.4;
      headPitch=.08;
      lHipX=-1.44;
      rHipX=-1.44;
      lKneeX=1.38;
      rKneeX=1.38;
      lShoulderX=-.45;
      lShoulderZ=.28;
      lElbowX=-.65;
      rShoulderX=-.32;
      rElbowX=-.82;
      caneOn=false;
      shadowOpacity=.12;
    }else if(a.state==='drinking'&&objects.water){
      rootYaw=Math.atan2(objects.water.x-a.x,objects.water.z-a.z);
      const sip=.5+.5*Math.sin(t*2.1);
      spinePitch=.07;
      headPitch=-.08*sip;
      rShoulderX=-.72-.22*sip;
      rShoulderZ=-.12;
      rElbowX=-1.32-.22*sip;
      lShoulderX=-.14;
      lElbowX=-.26;
      cupOn=true;
    }else if(a.state==='looking'){
      if(isApartment&&objects.door){
        rootYaw=Math.atan2(objects.door.x-a.x,objects.door.z-a.z);
      }else{
        rootYaw=Math.PI/2;
      }
      spinePitch=.14;
      headYaw=Math.sin(t*1.25)*.38;
      headPitch=-.04;
      rShoulderX=-.22;
      rElbowX=-.55;
      lShoulderX=-.16;
      lElbowX=-.28;
    }else{
      headYaw=Math.sin(t*.7)*.14;
      lShoulderX=showCane?-.15:0;
      lElbowX=showCane?-.28:-.18;
    }

    root.position.lerp(targetPos,ease);
    root.rotation.y=lerpAngle(root.rotation.y,rootYaw,ease);

    body.position.y=THREE.MathUtils.lerp(body.position.y,bodyY,ease);
    body.rotation.x=THREE.MathUtils.lerp(body.rotation.x,bodyPitch,ease);
    body.rotation.z=THREE.MathUtils.lerp(body.rotation.z,bodyRoll,ease);
    sleepRoll.rotation.y=THREE.MathUtils.lerp(sleepRoll.rotation.y,rollAngle,ease);

    spine.rotation.x=THREE.MathUtils.lerp(spine.rotation.x,spinePitch,ease);
    spine.rotation.y=THREE.MathUtils.lerp(spine.rotation.y,spineYaw,ease);
    spine.scale.z=1+breath*.6;

    head.rotation.x=THREE.MathUtils.lerp(head.rotation.x,headPitch,ease);
    head.rotation.y=THREE.MathUtils.lerp(head.rotation.y,headYaw,ease);

    leftLeg.hip.rotation.x=THREE.MathUtils.lerp(leftLeg.hip.rotation.x,lHipX,ease);
    rightLeg.hip.rotation.x=THREE.MathUtils.lerp(rightLeg.hip.rotation.x,rHipX,ease);
    leftLeg.knee.rotation.x=THREE.MathUtils.lerp(leftLeg.knee.rotation.x,lKneeX,ease);
    rightLeg.knee.rotation.x=THREE.MathUtils.lerp(rightLeg.knee.rotation.x,rKneeX,ease);

    leftArm.shoulder.rotation.x=THREE.MathUtils.lerp(leftArm.shoulder.rotation.x,lShoulderX,ease);
    rightArm.shoulder.rotation.x=THREE.MathUtils.lerp(rightArm.shoulder.rotation.x,rShoulderX,ease);
    leftArm.shoulder.rotation.z=THREE.MathUtils.lerp(leftArm.shoulder.rotation.z,lShoulderZ,ease);
    rightArm.shoulder.rotation.z=THREE.MathUtils.lerp(rightArm.shoulder.rotation.z,rShoulderZ,ease);
    leftArm.elbow.rotation.x=THREE.MathUtils.lerp(leftArm.elbow.rotation.x,lElbowX,ease);
    rightArm.elbow.rotation.x=THREE.MathUtils.lerp(rightArm.elbow.rotation.x,rElbowX,ease);

    cane.visible=caneOn;
    if(caneOn){
      cane.rotation.x=-(spine.rotation.x+leftArm.shoulder.rotation.x+leftArm.elbow.rotation.x)*.82;
    }
    handCup.visible=cupOn;
    shadowDisc.material.opacity=THREE.MathUtils.lerp(shadowDisc.material.opacity,shadowOpacity,ease);
  }

  return {
    group:root,
    update,
    applyAppearance,
    setCaneVisible,
    isLying:state=>state==='lying',
  };
}
