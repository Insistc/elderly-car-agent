import * as THREE from 'three';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';

const P={
  wall:'#efe8db',
  wallInner:'#f5efe4',
  wallCap:'#d8cebe',
  baseboard:'#d5c7b4',
  plinth:'#322e2a',
  oak:'#b68a5c',
  oakLight:'#cba477',
  walnut:'#765338',
  cream:'#eae2d4',
  fabric:'#dfd4c4',
  fabricDark:'#c7b8a3',
  linen:'#f6f0e4',
  duvet:'#6e8ba0',
  duvetFold:'#9db3c2',
  porcelain:'#f4f5f0',
  chrome:'#c2c9cc',
  metalDark:'#454a4f',
  glass:'#a8c7d4',
  nightGlass:'#1a2a42',
  green:'#5e7850',
  greenDark:'#435a39',
  terracotta:'#ba7458',
  safetyYellow:'#e3b23c',
  sosRed:'#d9483b',
  deviceWhite:'#f2f4f6',
  ledGreen:'#34d399',
  ledCyan:'#38bdf8',
  ledAmber:'#f59e0b',
  ledRed:'#ef4444',
};

function canvasTexture(paint,w=512,h=w){
  const canvas=document.createElement('canvas');
  canvas.width=w;
  canvas.height=h;
  paint(canvas.getContext('2d'),w,h);
  const texture=new THREE.CanvasTexture(canvas);
  texture.colorSpace=THREE.SRGBColorSpace;
  texture.anisotropy=4;
  return texture;
}

function woodFloorTexture(){
  let seed=209;
  const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296);
  return canvasTexture((ctx,n)=>{
    const rows=32;
    const rowH=n/rows;
    ctx.fillStyle='#a8845c';
    ctx.fillRect(0,0,n,n);
    for(let r=0;r<rows;r++){
      const z=r*rowH;
      let x=-rand()*130;
      while(x<n){
        const len=90+rand()*140;
        const delta=Math.floor((rand()-.5)*22);
        ctx.fillStyle=`rgb(${216+delta},${183+delta},${145+delta})`;
        ctx.fillRect(x+.8,z+.8,len-1.6,rowH-1.6);
        for(let g=0;g<10;g++){
          const gy=z+2+rand()*(rowH-4);
          ctx.strokeStyle=g%2?'rgba(95,58,28,0.08)':'rgba(255,240,212,0.11)';
          ctx.lineWidth=1;
          ctx.beginPath();
          ctx.moveTo(x+2,gy);
          ctx.bezierCurveTo(x+len*.3,gy-1.2,x+len*.68,gy+1.2,x+len-2,gy);
          ctx.stroke();
        }
        x+=len;
      }
    }
  },1024);
}

function tileFloorTexture(width,depth,rgb=[132,148,152],grout='#9ba5a6',tileSize=.3){
  const cols=Math.max(1,Math.round(width/tileSize));
  const rows=Math.max(1,Math.round(depth/tileSize));
  return canvasTexture((ctx,n)=>{
    ctx.fillStyle=grout;
    ctx.fillRect(0,0,n,n);
    const tw=n/cols, th=n/rows;
    for(let x=0;x<cols;x++){
      for(let y=0;y<rows;y++){
        const d=((x*19+y*31)%13)-6;
        ctx.fillStyle=`rgb(${rgb[0]+d},${rgb[1]+d},${rgb[2]+d})`;
        ctx.fillRect(x*tw+1.5,y*th+1.5,tw-3,th-3);
        // Subtle matte micro-speckle
        ctx.fillStyle='rgba(255,255,255,0.05)';
        ctx.fillRect(x*tw+4,y*th+4,tw-8,3);
      }
    }
  },512);
}

function rugTexture(base='#d9cfc0',stripe='#c7bba8'){
  return canvasTexture((ctx,n)=>{
    ctx.fillStyle=base;
    ctx.fillRect(0,0,n,n);
    for(let y=0;y<n;y+=4){
      ctx.fillStyle=y%8===0?'rgba(110,95,78,0.07)':'rgba(255,255,255,0.05)';
      ctx.fillRect(0,y,n,2);
    }
    ctx.strokeStyle=stripe;
    ctx.lineWidth=14;
    ctx.strokeRect(22,22,n-44,n-44);
    ctx.lineWidth=4;
    ctx.strokeRect(42,42,n-84,n-84);
  },512);
}

function artTexture(){
  return canvasTexture((ctx,w,h)=>{
    ctx.fillStyle='#f4eee3';
    ctx.fillRect(0,0,w,h);
    // Warm minimalist mountain & botanical circles
    ctx.fillStyle='#d5a47d';
    ctx.beginPath();
    ctx.arc(w*.68,h*.32,w*.14,0,Math.PI*2);
    ctx.fill();
    ctx.fillStyle='#789282';
    ctx.beginPath();
    ctx.moveTo(0,h);
    ctx.quadraticCurveTo(w*.32,h*.42,w*.68,h*.78);
    ctx.lineTo(w,h*.56);
    ctx.lineTo(w,h);
    ctx.closePath();
    ctx.fill();
    ctx.fillStyle='#4f6a5f';
    ctx.beginPath();
    ctx.moveTo(0,h);
    ctx.quadraticCurveTo(w*.45,h*.62,w,h*.82);
    ctx.lineTo(w,h);
    ctx.closePath();
    ctx.fill();
  },256,192);
}

function badgeSprite(label,{bg='rgba(20,28,38,0.84)',fg='#f5f8fa',border='rgba(255,255,255,0.28)',scale=1.28}={}){
  const canvas=document.createElement('canvas');
  canvas.width=420;
  canvas.height=116;
  const ctx=canvas.getContext('2d');
  ctx.fillStyle=bg;
  ctx.beginPath();
  ctx.roundRect(8,10,404,96,26);
  ctx.fill();
  ctx.strokeStyle=border;
  ctx.lineWidth=4;
  ctx.stroke();
  ctx.font='700 52px "Microsoft YaHei","Noto Sans CJK SC",sans-serif';
  ctx.fillStyle=fg;
  ctx.textAlign='center';
  ctx.textBaseline='middle';
  ctx.fillText(label,210,60);
  const tex=new THREE.CanvasTexture(canvas);
  tex.colorSpace=THREE.SRGBColorSpace;
  const sprite=new THREE.Sprite(new THREE.SpriteMaterial({map:tex,transparent:true,depthWrite:false,depthTest:false}));
  sprite.renderOrder=10;
  const width=Math.max(.88,label.length*.24+.38)*scale;
  sprite.scale.set(width,width*.276,1);
  return sprite;
}

function factory(scene){
  const cache=new Map();
  function mat(colorOrMat,opts={}){
    if(typeof colorOrMat!=='string')return colorOrMat;
    const key=`${colorOrMat}:${opts.r??.82}:${opts.m??0}`;
    if(!cache.has(key)){
      cache.set(key,new THREE.MeshStandardMaterial({
        color:colorOrMat,
        roughness:opts.r??.82,
        metalness:opts.m??0,
      }));
    }
    return cache.get(key);
  }
  function add(geo,color,x,y,z,parent=scene,opts={}){
    const m=new THREE.Mesh(geo,mat(color,opts));
    m.position.set(x,y,z);
    m.castShadow=opts.cast??true;
    m.receiveShadow=opts.receive??true;
    parent.add(m);
    return m;
  }
  return {
    mat,
    add,
    box:(w,h,d,c,x,y,z,p,o)=>add(new THREE.BoxGeometry(w,h,d),c,x,y,z,p,o),
    soft:(w,h,d,c,x,y,z,r=.03,p,o)=>add(new RoundedBoxGeometry(w,h,d,3,r),c,x,y,z,p,o),
    cyl:(rt,rb,h,c,x,y,z,p,o)=>add(new THREE.CylinderGeometry(rt,rb,h,20),c,x,y,z,p,o),
    group:(x=0,y=0,z=0,ry=0,p=scene)=>{
      const g=new THREE.Group();
      g.position.set(x,y,z);
      g.rotation.y=ry;
      p.add(g);
      return g;
    },
  };
}

function addPlant(m,x,y,z,size=1,parent){
  const g=m.group(x,y,z,0,parent);
  m.cyl(.11*size,.08*size,.18*size,'#c8baa6',0,.09*size,0,g);
  m.cyl(.095*size,.095*size,.02*size,'#564638',0,.175*size,0,g);
  for(let i=0;i<7;i++){
    const ang=i*Math.PI*.58;
    const rad=(.05+(i%3)*.045)*size;
    const leaf=m.add(new THREE.SphereGeometry(.095*size,10,8),i%2?P.green:P.greenDark,
      Math.sin(ang)*rad,(.24+(i%3)*.06)*size,Math.cos(ang)*rad,g);
    leaf.scale.set(.52,1.18,.26);
    leaf.rotation.set(.48,ang,.42);
  }
  return g;
}

function addGrabBar(m,x1,y1,z1,x2,y2,z2,color=P.chrome,radius=.018,parent){
  const a=new THREE.Vector3(x1,y1,z1), b=new THREE.Vector3(x2,y2,z2);
  const dist=a.distanceTo(b);
  const mid=a.clone().add(b).multiplyScalar(.5);
  const bar=m.add(new THREE.CylinderGeometry(radius,radius,dist,12),color,mid.x,mid.y,mid.z,parent,{r:.35,m:.65});
  bar.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),b.clone().sub(a).normalize());
  for(const pt of [a,b]){
    m.add(new THREE.SphereGeometry(radius*1.15,10,8),color,pt.x,pt.y,pt.z,parent,{r:.35,m:.65});
  }
  return bar;
}

function buildWallsAndOpenings(m,scene,layout){
  const cutawayGroups={north:m.group(),west:m.group(),south:m.group(),east:m.group()};
  const wallT=.14;

  function wallHeightFor(wall){
    const [x1,z1]=wall.from, [x2,z2]=wall.to;
    const isHoriz=Math.abs(z1-z2)<.02;
    const isVert=Math.abs(x1-x2)<.02;
    if(wall.kind==='exterior'){
      if(isHoriz&&z1<-3.5)return {h:2.35,side:'north'};
      if(isVert&&x1<-4.7)return {h:2.35,side:'west'};
      if(isHoriz&&z1>3.5)return {h:.42,side:'south'};
      if(isVert&&x1>4.7)return {h:z2<=1.95?1.48:1.12,side:'east'};
    }
    // Interior partitions: tall in back, neatly stepped in front for unobstructed 45° cutaway
    if(isVert&&Math.abs(x1-(-1.4))<.05&&z2<0)return {h:1.82,side:null};
    if(isVert&&Math.abs(x1-.8)<.05)return {h:1.82,side:null};
    return {h:1.16,side:null};
  }

  for(const wall of layout.walls){
    const [x1,z1]=wall.from, [x2,z2]=wall.to;
    const len=Math.hypot(x2-x1,z2-z1)+wallT*.72;
    const angle=-Math.atan2(z2-z1,x2-x1);
    const {h,side}=wallHeightFor(wall);
    const cx=(x1+x2)/2, cz=(z1+z2)/2;

    if(side==='north'||side==='west'){
      // Split into lower cutaway plinth (always visible) + upper wall (can fade/cut on rear orbit)
      const lowerH=.45;
      const lower=m.box(len,lowerH,wallT,P.wall,cx,lowerH/2,cz,scene,{r:.88});
      lower.rotation.y=angle;
      const upperH=h-lowerH;
      const upper=m.box(len,upperH,wallT,P.wall,cx,lowerH+upperH/2,cz,cutawayGroups[side],{r:.88});
      upper.rotation.y=angle;
      const cap=m.box(len+.01,.028,wallT+.016,P.wallCap,cx,h+.01,cz,cutawayGroups[side],{r:.75});
      cap.rotation.y=angle;
    }else{
      const mesh=m.box(len,h,wallT,wall.kind==='exterior'?P.wall:P.wallInner,cx,h/2,cz,scene,{r:.88});
      mesh.rotation.y=angle;
      const cap=m.box(len+.01,.026,wallT+.015,P.wallCap,cx,h+.01,cz,scene,{r:.72});
      cap.rotation.y=angle;
    }
    // Subtle warm oak baseboard strip
    const base=m.box(len-.02,.08,wallT+.014,P.baseboard,cx,.04,cz,scene,{r:.8});
    base.rotation.y=angle;
  }

  // Windows on north & west tall walls (recessed night glass + mullions + curtains)
  const nightGlassMat=new THREE.MeshStandardMaterial({
    color:P.nightGlass,emissive:'#162844',emissiveIntensity:.55,roughness:.18,metalness:.3,
  });
  for(const win of layout.windows||[]){
    if(win.wall==='north'||win.wall==='west'){
      const parent=cutawayGroups[win.wall];
      const h=win.head-win.sill;
      const cy=(win.head+win.sill)/2;
      const isNorth=win.wall==='north';
      const g=m.group(win.x,cy,win.z+(isNorth?.04:0),isNorth?0:Math.PI/2,parent);
      if(!isNorth)g.position.x+=.04;
      // Frame & glass
      m.box(win.width+.08,h+.08,.09,'#72685d',0,0,0,g);
      m.box(win.width-.04,h-.04,.10,nightGlassMat,0,0,.008,g,{cast:false});
      // Center mullion
      m.box(.035,h,.11,'#62594f',0,0,.012,g);
      // Sill
      m.soft(win.width+.14,.04,.16,P.wallCap,0,-h/2-.02,.05,0.01,g);
      // Curtains for bedroom & kitchen
      if(win.room==='bedroom'){
        m.cyl(.014,.014,win.width+.56,'#6a5f53',0,h/2+.10,.11,g).rotation.z=Math.PI/2;
        for(const dir of [-1,1]){
          for(let p=0;p<3;p++){
            const px=dir*(win.width/2+.06+p*.058);
            m.soft(.062,h+.24,.065,p%2?'#e7dfd0':'#d9cebd',px,-.02,.11+(p%2)*.015,.02,g);
          }
        }
      }
    }else if(win.wall==='south'){
      // Low cutaway glass sill indicator along south living balcony
      m.box(win.width,.06,.16,'#8c9aa0',win.x,.44,win.z,scene,{r:.4,m:.3});
    }
  }

  // Doors (wooden jambs, barrier-free flush threshold, open leaves & smart entrance door)
  for(const [id,door] of Object.entries(layout.doors)){
    const isZ=door.axis==='z';
    const g=m.group(door.x,0,door.z,isZ?Math.PI/2:0,scene);
    const frameH=id==='front_door'?1.18:1.16;
    for(const dir of [-1,1]){
      m.box(.055,frameH,.165,P.walnut,dir*(door.width/2-.015),frameH/2,0,g);
    }
    // Barrier-free flat wooden threshold strip
    m.box(door.width-.04,.012,.16,'#a9845e',0,.006,0,g);

    if(id==='front_door'){
      // Closed solid walnut anti-theft entrance door with smart lock
      const leafW=door.width-.08;
      m.soft(leafW,1.14,.065,P.walnut,0,.58,0,.015,g);
      m.soft(leafW-.16,.86,.016,'#876042',0,.58,-.036,.01,g);
      // Smart lock body & lever handle (inside face is -X in world -> -Z in local rotated group)
      m.soft(.075,.24,.032,'#2c3138',-.30,.92,-.048,.01,g,{r:.3,m:.7});
      m.soft(.11,.024,.032,P.chrome,-.24,.90,-.068,.008,g,{r:.25,m:.85});
    }else if(id==='kitchen'){
      // Partially slid glass-frame kitchen door
      const glassMat=new THREE.MeshStandardMaterial({color:'#c9dde2',transparent:true,opacity:.28,roughness:.18,depthWrite:false});
      m.box(door.width*.65,1.10,.035,P.metalDark,door.width*.45,.56,-.06,g,{r:.4,m:.5});
      m.box(door.width*.56,.96,.015,glassMat,door.width*.45,.56,-.06,g,{cast:false});
    }else{
      // Slightly open wooden interior door leaf swinging inward (keeps corridor 100% clear)
      const leafW=door.width-.08;
      const hinge=m.group(-door.width/2+.04,0,0,id==='bedroom'?1.22:1.25,g);
      m.soft(leafW,1.12,.042,P.oak,leafW/2,.56,0,.01,hinge);
      m.soft(.08,.02,.04,P.chrome,leafW-.11,.82,0,.006,hinge,{r:.3,m:.7});
    }
  }

  return cutawayGroups;
}

function buildBedroom(m,scene,layout){
  const {bed}=layout.objects;
  const {x,z,width,depth}=bed;
  const rear=z-depth/2;

  // Woven warm rug under & beside bed
  const rugMat=new THREE.MeshStandardMaterial({map:rugTexture('#dfd4c4','#c9baa4'),roughness:.95});
  m.box(width+1.1,.014,depth+.55,rugMat,x+.38,.008,z+.12,scene,{cast:false});

  // Bed frame + upholstered headboard
  m.soft(width+.12,.26,depth+.10,P.oak,x,.17,z,.03);
  m.soft(width+.16,.96,.10,P.oak,x,.48,rear-.03,.035);
  m.soft(width+.02,.62,.07,'#d8cec0',x,.64,rear+.03,.04); // Padded headboard cushion
  // Mattress
  m.soft(width,.20,depth-.04,P.linen,x,.39,z,.045);
  // Quilted duvet & turned-down top fold
  m.soft(width+.04,.07,depth*.62,P.duvet,x,.515,z+depth*.18,.04);
  m.soft(width+.04,.05,.16,P.duvetFold,x,.53,z-depth*.12,.025);
  // Knit throw blanket at bed foot
  m.soft(width+.06,.045,.34,P.terracotta,x,.545,z+depth*.38,.02);
  // Two plush pillows
  for(const dx of [-.34,.34]){
    m.soft(.56,.13,.36,'#faf6ee',x+dx,.545,rear+.28,.055);
  }

  // Bedside assist grab rail (on +X side of bed)
  const railX=x+width/2+.04;
  addGrabBar(m,railX,.32,z-.35,railX,.74,z-.35,P.metalDark,.015,scene);
  addGrabBar(m,railX,.32,z+.18,railX,.74,z+.18,P.metalDark,.015,scene);
  addGrabBar(m,railX,.74,z-.35,railX,.74,z+.18,P.oak,.02,scene);

  // Parked bedside slippers (hidden when elder gets out of bed)
  const slippers=m.group(x+width/2+.26,0,z+.48,Math.PI/2,scene);
  for(const dx of [-.08,.08]){
    m.soft(.09,.042,.20,'#7d5d47',dx,.025,0,.02,slippers);
    m.soft(.094,.014,.205,'#3b3530',dx,.008,0,.005,slippers);
  }

  // Nightstand
  const lamp=layout.lights.bedroom;
  const nsX=lamp.x+.04, nsZ=lamp.z+.12;
  m.soft(.52,.52,.44,P.oak,nsX,.26,nsZ,.025);
  for(const dy of [.16,.36]){
    m.box(.44,.16,.02,P.oakLight,nsX,dy,nsZ+.22);
    m.soft(.10,.018,.025,P.walnut,nsX,dy+.02,nsZ+.24,.006);
  }
  // Small bedside alarm clock & pill box
  m.soft(.09,.065,.04,'#394048',nsX-.14,.555,nsZ+.06,.01);
  m.soft(.09,.028,.06,'#e8f0ec',nsX+.12,.535,nsZ+.09,.008);

  // Built-in wardrobe along bedroom south partition (cutaway height 1.12m)
  const wardX=-3.68, wardZ=.36;
  m.soft(1.85,1.12,.54,P.cream,wardX,.56,wardZ,.02);
  for(let i=0;i<3;i++){
    const dx=wardX-.60+i*.60;
    m.box(.57,1.02,.02,'#f2ece1',dx,.56,wardZ-.275);
    m.box(.02,.32,.025,P.walnut,dx+.21,.64,wardZ-.29);
  }
  addPlant(m,wardX+.68,1.12,wardZ,.72,scene);

  // Framed botanical art on north wall above bed (attached to north cutaway)
  const artMat=new THREE.MeshStandardMaterial({map:artTexture(),roughness:.7});
  const artGroup=m.group(x,1.52,-3.51,0,scene);
  m.box(.96,.70,.035,P.walnut,0,0,0,artGroup);
  m.box(.88,.62,.04,artMat,0,0,.005,artGroup);

  return {slippers,artGroup};
}

function buildBathroom(m,scene,layout){
  const [left,back,right,front]=layout.rooms.bathroom.bounds;
  const {toilet}=layout.objects;

  // Walk-in barrier-free shower (west-north corner)
  const sw=.95, sd=1.22, sx=left+.10+sw/2, sz=back+.10+sd/2;
  m.soft(sw,.025,sd,'#78898d',sx,.015,sz,.01);
  // Slatted anti-slip teak mat
  for(let i=0;i<6;i++){
    m.box(sw-.22,.015,.07,P.oak,sx,.034,sz-.25+i*.10);
  }
  // Tempered glass shower partition
  const glassMat=new THREE.MeshStandardMaterial({
    color:'#c2dce2',transparent:true,opacity:.24,roughness:.18,depthWrite:false,side:THREE.DoubleSide,
  });
  m.box(.018,1.68,sd,glassMat,sx+sw/2,.86,sz,scene,{cast:false});
  m.box(.028,1.70,.028,P.metalDark,sx+sw/2,.87,sz+sd/2,scene,{r:.4,m:.6});
  m.box(.028,.028,sd,P.metalDark,sx+sw/2,1.72,sz,scene,{r:.4,m:.6});
  // Chrome shower riser & rain head
  m.cyl(.014,.014,1.55,P.chrome,left+.14,.92,back+.55,scene,{r:.25,m:.85});
  m.box(.24,.02,.02,P.chrome,left+.24,1.68,back+.55,scene,{r:.25,m:.85});
  m.cyl(.11,.11,.025,P.chrome,left+.36,1.66,back+.55,scene,{r:.25,m:.85});
  // Fold-down elderly shower seat + horizontal grab bar
  m.soft(.34,.045,.42,'#f0ece4',left+.24,.45,sz+.18,.02);
  addGrabBar(m,left+.13,.78,back+.28,left+.13,.78,back+.98,P.chrome,.016,scene);

  // Floating vanity & backlit mirror on north wall
  const vx=.34, vz=back+.32;
  m.soft(.78,.56,.46,P.oak,vx,.48,vz,.025);
  m.soft(.82,.06,.49,P.porcelain,vx,.79,vz,.02);
  m.soft(.48,.025,.30,'#dbe3e4',vx,.825,vz+.02,.04);
  m.cyl(.016,.016,.15,P.chrome,vx,.89,vz-.14,scene,{r:.25,m:.85});
  m.soft(.03,.025,.12,P.chrome,vx,.96,vz-.09,.01,scene,{r:.25,m:.85});
  // Mirror frame (emissive halo controlled by bathroom light)
  const mirrorMat=new THREE.MeshStandardMaterial({color:'#c9d9e0',roughness:.12,metalness:.75});
  const mirrorBackMat=new THREE.MeshStandardMaterial({color:'#fff3d6',emissive:'#ffcf86',emissiveIntensity:.05,roughness:.5});
  const mirrorGroup=m.group(vx,1.42,back+.10,0,scene);
  m.soft(.68,.78,.025,mirrorBackMat,0,0,0,.04,mirrorGroup,{cast:false});
  m.soft(.62,.72,.03,mirrorMat,0,0,.015,.03,mirrorGroup);

  // Age-friendly toilet facing west (-X)
  const tg=m.group(toilet.x,0,toilet.z,-Math.PI/2,scene);
  m.soft(.42,.44,.22,P.porcelain,0,.52,-.24,.04,tg); // Cistern
  m.cyl(.026,.026,.015,P.chrome,0,.75,-.24,tg,{r:.25,m:.85}); // Flush button
  m.soft(.36,.34,.48,P.porcelain,0,.19,.05,.08,tg); // Bowl base
  m.soft(.40,.06,.50,P.porcelain,0,.39,.05,.04,tg); // Seat rim
  m.soft(.30,.02,.36,'#cad4d6',0,.42,.08,.03,tg); // Inner bowl

  // Dual elderly safety grab bars beside toilet (yellow accent for high visual contrast!)
  addGrabBar(m,right-.12,.72,toilet.z+.36,right-.64,.72,toilet.z+.36,P.safetyYellow,.018,scene);
  addGrabBar(m,right-.12,.72,toilet.z-.36,right-.64,.72,toilet.z-.36,P.safetyYellow,.018,scene);
  addGrabBar(m,right-.12,.72,toilet.z+.36,right-.12,1.12,toilet.z+.36,P.chrome,.016,scene);

  return {mirrorGroup,mirrorBackMat};
}

function buildKitchen(m,scene,layout){
  const [left,back,right]=layout.rooms.kitchen.bounds;
  const {water}=layout.objects;
  const runLen=2.92;
  const cx=left+.14+runLen/2, cz=back+.36;

  // Base cabinets + quartz countertop
  m.soft(runLen,.80,.58,P.cream,cx,.40,cz,.02);
  for(let i=0;i<5;i++){
    const dx=left+.14+runLen*(i+.5)/5;
    m.box(runLen/5-.02,.68,.02,'#f2ebe0',dx,.41,cz+.295);
    m.soft(.12,.018,.024,P.walnut,dx,.68,cz+.315,.006);
  }
  m.soft(runLen+.04,.055,.63,'#e8e2d7',cx,.83,cz,.015);

  // Sink & gooseneck faucet
  const sinkX=left+.72;
  m.soft(.62,.02,.42,P.chrome,sinkX,.862,cz,.02,scene,{r:.3,m:.7});
  m.soft(.48,.022,.32,'#6e7878',sinkX,.87,cz,.02);
  m.cyl(.018,.018,.24,P.chrome,sinkX,.98,cz-.17,scene,{r:.25,m:.85});
  m.soft(.032,.03,.13,P.chrome,sinkX,1.10,cz-.11,.012,scene,{r:.25,m:.85});

  // Safe induction cooktop (flame-free)
  const stoveX=left+2.52;
  m.soft(.64,.016,.46,'#25292e',stoveX,.866,cz,.012,scene,{r:.2,m:.2});
  for(const dx of [-.15,.15]){
    const ring=m.add(new THREE.RingGeometry(.075,.095,24),new THREE.MeshBasicMaterial({color:'#6e7a85',side:THREE.DoubleSide}),
      stoveX+dx,.877,cz,scene,{cast:false});
    ring.rotation.x=-Math.PI/2;
  }
  // Saucepan on induction burner
  m.cyl(.10,.095,.09,'#545c64',stoveX+.15,.92,cz,scene,{r:.35,m:.6});
  m.soft(.15,.018,.022,'#2c3035',stoveX+.28,.95,cz,.008);

  // Hydration station: smart warm-water dispenser + mug
  const dispX=water.x-.28, dispZ=water.z;
  m.soft(.22,.34,.24,'#e8eceb',dispX,1.03,dispZ,.025);
  m.soft(.18,.12,.06,'#3a4249',dispX,1.11,dispZ+.10,.01);
  m.add(new THREE.SphereGeometry(.014,10,8),new THREE.MeshStandardMaterial({
    color:'#67e8f9',emissive:'#38bdf8',emissiveIntensity:.85,
  }),dispX+.05,1.13,dispZ+.135,scene,{cast:false});
  // Coaster tray + removable ceramic mug
  m.soft(.24,.014,.18,P.oak,water.x,.865,water.z,.01);
  const cupGroup=m.group(water.x,.87,water.z,0,scene);
  const mugMat=new THREE.MeshStandardMaterial({color:'#5d8f86',roughness:.35});
  m.cyl(.05,.042,.10,mugMat,0,.05,0,cupGroup);
  m.cyl(.043,.043,.01,'#cfe6ec',0,.095,0,cupGroup);
  m.add(new THREE.TorusGeometry(.026,.007,8,14),mugMat,.052,.05,0,cupGroup);

  // Upper wall cabinets + range hood + under-cabinet LED strip (attached to north cutaway)
  const upperGroup=m.group(0,0,0,0,scene);
  m.soft(1.25,.58,.34,P.cream,left+1.75,1.84,back+.24,.02,upperGroup);
  m.soft(.72,.38,.42,'#495057',stoveX,1.74,back+.28,.02,upperGroup,{r:.4,m:.5});
  m.box(.26,.46,.22,'#495057',stoveX,2.10,back+.22,upperGroup,{r:.4,m:.5});
  const stripMat=new THREE.MeshStandardMaterial({color:'#fff3d6',emissive:'#ffca7a',emissiveIntensity:.04,roughness:.5});
  m.box(2.1,.02,.04,stripMat,left+1.82,1.53,back+.36,upperGroup,{cast:false});

  // Double-door refrigerator in NE corner
  const fx=right-.44, fz=back+.42;
  m.soft(.68,1.76,.66,'#b8c0c4',fx,.88,fz,.035,scene,{r:.38,m:.45});
  m.soft(.65,1.02,.04,'#c5ccd0',fx,1.22,fz+.33,.02,scene,{r:.35,m:.45});
  m.soft(.65,.64,.04,'#c5ccd0',fx,.36,fz+.33,.02,scene,{r:.35,m:.45});
  m.soft(.022,.32,.03,'#6b747a',fx-.24,1.06,fz+.365,.008);
  m.soft(.022,.24,.03,'#6b747a',fx-.24,.46,fz+.365,.008);

  // Slim pantry sideboard on east wall (well clear of water_access)
  m.soft(.36,.82,.98,P.oak,right-.26,.41,-1.72,.02);
  m.soft(.26,.22,.38,'#dce0e0',right-.26,.93,-1.84,.02); // Microwave
  m.box(.02,.15,.22,'#2d333a',right-.395,.93,-1.86);
  addPlant(m,right-.26,.82,-1.36,.68,scene);

  return {cupGroup,upperGroup,stripMat};
}

function buildLivingAndDining(m,scene,layout){
  const {chair}=layout.objects;
  const sx=chair.x, sz=chair.z;

  // Plush living room rug
  const rugMat=new THREE.MeshStandardMaterial({map:rugTexture('#d8cebe','#bfb09a'),roughness:.95});
  m.box(2.85,.014,2.35,rugMat,sx+.15,.008,sz+.96,scene,{cast:false});

  // Age-friendly high-back 3-seat sofa facing south (+Z)
  const sofa=m.group(sx,0,sz,0,scene);
  // Base & sturdy oak legs
  m.soft(1.96,.20,.82,P.oak,0,.17,0,.04,sofa);
  for(const lx of [-.86,.86]){
    for(const lz of [-.32,.32])m.cyl(.03,.022,.12,P.walnut,lx,.06,lz,sofa);
  }
  // Backrest
  m.soft(1.92,.58,.24,P.fabric,0,.54,-.30,.08,sofa);
  // Three seat cushions
  for(const dx of [-.58,0,.58]){
    m.soft(.56,.16,.62,P.linen,dx,.34,.06,.055,sofa);
  }
  // Supportive armrests with solid oak top grip rails for elders pushing up
  for(const dir of [-1,1]){
    m.soft(.18,.34,.78,P.fabric,dir*.92,.43,.02,.05,sofa);
    m.soft(.19,.042,.74,P.oak,dir*.92,.61,.02,.018,sofa);
  }
  // Lumbar throw pillows
  const p1=m.soft(.36,.32,.14,P.duvet,-.62,.54,-.10,.05,sofa);
  p1.rotation.set(-.22,.18,.12);
  const p2=m.soft(.34,.30,.14,P.terracotta,.58,.53,-.10,.05,sofa);
  p2.rotation.set(-.20,-.24,-.10);

  // Rounded-corner oak coffee table (anti-bump)
  const tx=sx, tz=sz+1.38;
  m.soft(1.18,.06,.64,P.oakLight,tx,.42,tz,.03);
  for(const lx of [-.44,.44]){
    for(const lz of [-.20,.20])m.cyl(.026,.02,.39,P.walnut,tx+lx,.20,tz+lz);
  }
  // Tea tray + books on coffee table
  m.soft(.34,.02,.24,P.walnut,tx-.18,.46,tz,.008);
  m.cyl(.045,.055,.08,'#e8e2d8',tx-.22,.51,tz-.02);
  m.cyl(.025,.02,.045,'#5d8f86',tx-.11,.49,tz+.03);
  m.soft(.24,.025,.18,'#ece5d8',tx+.24,.462,tz+.04,.005);

  // Low media console along south edge (low cutaway height so unobstructed)
  const tvX=sx, tvZ=3.34;
  m.soft(2.0,.42,.38,P.oak,tvX,.21,tvZ,.025);
  m.soft(1.18,.04,.06,'#23282e',tvX-.18,.44,tvZ-.02,.01); // Slim TV base hint
  addPlant(m,-4.42,.01,3.02,1.25,scene);

  // Dining table & 4 chairs (east living area, well south of walkway)
  const dx=.68, dz=2.58;
  m.soft(1.36,.065,.84,P.oakLight,dx,.75,dz,.035);
  for(const lx of [-.54,.54]){
    for(const lz of [-.30,.30])m.cyl(.032,.024,.72,P.walnut,dx+lx,.36,dz+lz);
  }
  m.cyl(.075,.055,.15,'#e6ddd0',dx,.86,dz);
  addPlant(m,dx,.89,dz,.55,scene);

  function diningChair(cx,cz,ry){
    const c=m.group(cx,0,cz,ry,scene);
    m.soft(.42,.06,.42,P.fabric,0,.45,0,.025,c);
    m.soft(.40,.30,.05,P.oak,0,.70,.19,.02,c);
    for(const fx of [-.16,.16]){
      for(const fz of [-.16,.16])m.cyl(.018,.015,.43,P.walnut,fx,.22,fz,c);
      m.cyl(.016,.016,.30,P.walnut,fx,.56,.18,c);
    }
  }
  for(const ox of [-.34,.34]){
    diningChair(dx+ox,dz-.54,Math.PI);
    diningChair(dx+ox,dz+.54,0);
  }
}

function buildEntryAndHall(m,scene,layout){
  const {door}=layout.objects;

  // Corridor continuous age-friendly wooden handrail along north wall segments (z=-0.41)
  for(const [x1,x2] of [[-1.32,-.82],[.22,1.48],[2.52,4.68]]){
    addGrabBar(m,x1,.84,-.40,x2,.84,-.40,P.oak,.022,scene);
    for(const bx of [x1+.10,x2-.10]){
      m.box(.024,.024,.09,P.metalDark,bx,.84,-.45,scene,{r:.4,m:.6});
    }
  }

  // Entryway shoe cabinet along south wall
  m.soft(1.48,.78,.36,P.oak,3.45,.39,3.34,.025);
  for(let i=0;i<3;i++){
    const sx=2.98+i*.47;
    m.box(.44,.68,.02,P.oakLight,sx,.39,3.15);
    m.soft(.09,.018,.02,P.walnut,sx,.64,3.13,.006);
  }
  m.soft(.22,.02,.16,P.porcelain,3.10,.79,3.30,.01); // Key tray
  addPlant(m,4.02,.78,3.30,.72,scene);

  // Age-friendly shoe-changing bench with armrest along entry divider wall
  m.soft(.44,.44,.92,P.oak,2.50,.22,2.42,.025);
  m.soft(.40,.07,.86,P.fabric,2.50,.47,2.42,.03);
  addGrabBar(m,2.34,.48,2.04,2.68,.72,2.04,P.walnut,.018,scene);
  addGrabBar(m,2.34,.48,2.80,2.68,.72,2.80,P.walnut,.018,scene);

  // Anti-slip entrance mat
  m.soft(.56,.014,.84,'#6d6255',door.x-.42,.008,door.z,.01,scene,{cast:false});
}

function buildLights(m,scene,layout,kitchenRefs,bathroomRefs){
  const lights={};

  // 1. Bedroom: bedside table lamp + under-bed warm LED strip
  {
    const {x,z}=layout.lights.bedroom;
    const shadeMat=new THREE.MeshStandardMaterial({color:'#fff5de',emissive:'#ffba5c',emissiveIntensity:.04,roughness:.65});
    const stripMat=new THREE.MeshStandardMaterial({color:'#ffe8b8',emissive:'#ffb347',emissiveIntensity:.02,roughness:.5});
    m.cyl(.07,.09,.035,P.walnut,x,.54,z+.10);
    m.cyl(.02,.024,.18,P.chrome,x,.64,z+.10,scene,{r:.3,m:.7});
    m.cyl(.10,.15,.18,shadeMat,x,.80,z+.10);
    // Under-bed nightlight strip along right side of bed
    const {bed}=layout.objects;
    m.box(.03,.025,bed.depth-.26,stripMat,bed.x+bed.width/2+.05,.04,bed.z,scene,{cast:false});
    const pt=new THREE.PointLight('#ffbf69',0,5.2,1.6);
    pt.position.set(x+.18,1.02,z+.35);
    scene.add(pt);
    const underPt=new THREE.PointLight('#ffb152',0,3.2,1.8);
    underPt.position.set(bed.x+bed.width/2+.22,.22,bed.z+.15);
    scene.add(underPt);
    lights.bedroom={points:[pt,underPt],targets:[3.8,2.0],mats:[shadeMat,stripMat],cur:0};
  }

  // 2. Bathroom: backlit smart mirror halo + ceiling soft warm light
  {
    const {x,z}=layout.lights.bathroom;
    const pt=new THREE.PointLight('#ffe8c4',0,4.6,1.6);
    pt.position.set(x-.2,1.65,z+1.25);
    scene.add(pt);
    lights.bathroom={points:[pt],targets:[4.4],mats:[bathroomRefs.mirrorBackMat],cur:0};
  }

  // 3. Kitchen: under-cabinet LED strip
  {
    const {x,z}=layout.lights.kitchen;
    const pt=new THREE.PointLight('#ffdfad',0,5.2,1.6);
    pt.position.set(x,1.45,z+.85);
    scene.add(pt);
    lights.kitchen={points:[pt],targets:[4.5],mats:[kitchenRefs.stripMat],cur:0};
  }

  // 4. Hall: 4 recessed foot-level sensor nightlights along corridor baseboard
  {
    const footMat=new THREE.MeshStandardMaterial({color:'#fff1cf',emissive:'#ffb84d',emissiveIntensity:.04,roughness:.5});
    const points=[];
    const xs=[-1.05,.48,1.35,3.25];
    for(const fx of xs){
      m.soft(.15,.07,.025,'#4c5258',fx,.21,-.42,.008);
      m.box(.11,.035,.028,footMat,fx,.205,-.415,scene,{cast:false});
      const pt=new THREE.PointLight('#ffb854',0,2.8,1.8);
      pt.position.set(fx,.34,-.10);
      scene.add(pt);
      points.push(pt);
    }
    lights.hall={points,targets:xs.map(()=>2.3),mats:[footMat],cur:0};
  }

  // 5. Living: warm fabric floor lamp beside sofa
  {
    const {x,z}=layout.lights.living;
    const shadeMat=new THREE.MeshStandardMaterial({color:'#fff4dc',emissive:'#ffba5c',emissiveIntensity:.04,roughness:.68});
    m.cyl(.15,.17,.03,P.walnut,x,.015,z);
    m.cyl(.022,.026,1.36,P.walnut,x,.70,z);
    m.cyl(.15,.22,.28,shadeMat,x,1.44,z);
    const pt=new THREE.PointLight('#ffc675',0,6.2,1.5);
    pt.position.set(x+.35,1.48,z+.35);
    scene.add(pt);
    lights.living={points:[pt],targets:[4.8],mats:[shadeMat],cur:0};
  }

  // 6. Entry: cabinet cove strip + entry warm glow
  {
    const {x,z}=layout.lights.entry;
    const stripMat=new THREE.MeshStandardMaterial({color:'#fff3d6',emissive:'#ffc168',emissiveIntensity:.04,roughness:.5});
    m.box(1.36,.024,.03,stripMat,3.45,.80,3.17,scene,{cast:false});
    const pt=new THREE.PointLight('#ffc878',0,4.8,1.6);
    pt.position.set(3.65,1.25,2.35);
    scene.add(pt);
    lights.entry={points:[pt],targets:[4.2],mats:[stripMat],cur:0};
  }

  return lights;
}

function buildCareDevices(m,scene,layout,cutawayGroups){
  const devices=layout.devices||{};
  const labelGroup=m.group();
  labelGroup.visible=false;

  // 1. Bed Exit Pressure Sensor Pad + glowing LED module + ripple ring
  const bedDev=devices.bed_sensor||{x:-3.4,y:.5,z:-2.3};
  const bedLedMat=new THREE.MeshStandardMaterial({color:P.ledGreen,emissive:P.ledGreen,emissiveIntensity:.9,roughness:.3});
  // Thin pressure-sensing strip across mattress
  const bedStripMat=new THREE.MeshStandardMaterial({
    color:'#38bdf8',emissive:'#38bdf8',emissiveIntensity:.12,transparent:true,opacity:.26,roughness:.5,
  });
  m.box(1.38,.008,.24,bedStripMat,bedDev.x,.556,bedDev.z,scene,{cast:false});
  // Bed frame controller pod with status LED
  m.soft(.08,.04,.12,P.deviceWhite,bedDev.x+.78,.42,bedDev.z,.01);
  m.add(new THREE.SphereGeometry(.018,12,10),bedLedMat,bedDev.x+.82,.43,bedDev.z,scene,{cast:false});
  const bedPulseMat=new THREE.MeshBasicMaterial({color:P.ledAmber,transparent:true,opacity:0,side:THREE.DoubleSide,depthWrite:false});
  const bedPulse=new THREE.Mesh(new THREE.RingGeometry(.22,.29,32),bedPulseMat);
  bedPulse.rotation.x=-Math.PI/2;
  bedPulse.position.set(bedDev.x,.568,bedDev.z);
  scene.add(bedPulse);

  // 2. Millimeter-Wave Radars (bedroom, bathroom, living) with volumetric translucent scan cones
  const radars={};
  for(const key of ['radar_bedroom','radar_bathroom','radar_living']){
    const d=devices[key];
    if(!d)continue;
    const isHigh=d.y>1.5;
    const parent=isHigh?cutawayGroups.north:scene;
    const g=m.group(d.x,d.y,d.z,0,parent);
    m.soft(.16,.11,.06,P.deviceWhite,0,0,0,.02,g);
    const ledMat=new THREE.MeshStandardMaterial({color:P.ledCyan,emissive:P.ledCyan,emissiveIntensity:.4,roughness:.3});
    m.add(new THREE.SphereGeometry(.014,10,8),ledMat,0,-.02,.034,g,{cast:false});
    // Translucent volumetric scan cone
    const coneMat=new THREE.MeshBasicMaterial({
      color:'#38bdf8',transparent:true,opacity:.04,side:THREE.DoubleSide,depthWrite:false,
    });
    const coneH=isHigh?1.75:1.15;
    const coneR=isHigh?.95:.72;
    const cone=new THREE.Mesh(new THREE.ConeGeometry(coneR,coneH,24,1,true),coneMat);
    if(isHigh){
      cone.position.set(key==='radar_bedroom'?-.65:-.25,-coneH*.48,.75);
      cone.rotation.set(-.52,0,key==='radar_bedroom'?-.35:-.15);
    }else{
      cone.position.set(-.35,-.28,.62);
      cone.rotation.set(-.95,0,-.32);
    }
    g.add(cone);
    radars[d.room]={group:g,ledMat,coneMat,cone};
  }

  // 3. Smart Speakers (bedroom nightstand + living room console) with 3D acoustic ripple rings
  const speakers=[];
  for(const key of ['speaker_bedroom','speaker_living']){
    const d=devices[key];
    if(!d)continue;
    const g=m.group(d.x,d.y,d.z,0,scene);
    m.cyl(.065,.072,.14,'#4d5760',0,.07,0,g,{r:.85});
    m.cyl(.066,.066,.016,'#2d343b',0,.145,0,g);
    const ringMat=new THREE.MeshStandardMaterial({color:P.ledCyan,emissive:P.ledCyan,emissiveIntensity:.35,roughness:.3});
    const topRing=m.add(new THREE.TorusGeometry(.048,.007,8,24),ringMat,0,.156,0,g,{cast:false});
    topRing.rotation.x=Math.PI/2;
    // 3 staggered expanding sound wave rings
    const waves=[];
    for(let i=0;i<3;i++){
      const wMat=new THREE.MeshBasicMaterial({color:'#38bdf8',transparent:true,opacity:0,side:THREE.DoubleSide,depthWrite:false});
      const wMesh=new THREE.Mesh(new THREE.RingGeometry(.07,.098,28),wMat);
      wMesh.rotation.x=-Math.PI/2;
      wMesh.position.y=.17;
      g.add(wMesh);
      waves.push({mesh:wMesh,mat:wMat,phase:i/3});
    }
    speakers.push({room:d.room,ringMat,waves});
  }

  // 4. Smart Care Hub / Gateway in Entryway
  const hubDev=devices.care_hub||{x:4.75,y:1.25,z:1.3};
  const hubGroup=m.group(hubDev.x-.08,Math.min(hubDev.y,1.22),hubDev.z,-Math.PI/2,scene);
  m.soft(.24,.17,.03,P.metalDark,0,0,0,.012,hubGroup);
  const hubScreenMat=new THREE.MeshStandardMaterial({color:'#1d4e4a',emissive:'#2dd4bf',emissiveIntensity:.55,roughness:.25});
  m.box(.20,.12,.034,hubScreenMat,0,.005,.006,hubGroup,{cast:false});
  const hubPulseMat=new THREE.MeshBasicMaterial({color:P.ledRed,transparent:true,opacity:0,side:THREE.DoubleSide,depthWrite:false});
  const hubPulse=new THREE.Mesh(new THREE.RingGeometry(.12,.16,24),hubPulseMat);
  hubPulse.position.z=.035;
  hubGroup.add(hubPulse);

  // 5. Entrance Door Magnetic Contact Sensor + Warning Halo
  const doorDev=devices.door_sensor||{x:4.76,y:1.0,z:2.0};
  const doorLedMat=new THREE.MeshStandardMaterial({color:P.ledGreen,emissive:P.ledGreen,emissiveIntensity:.75,roughness:.3});
  m.soft(.045,.11,.05,P.deviceWhite,doorDev.x-.07,doorDev.y,doorDev.z,.01);
  m.add(new THREE.SphereGeometry(.016,10,8),doorLedMat,doorDev.x-.095,doorDev.y+.02,doorDev.z,scene,{cast:false});
  const doorHaloMat=new THREE.MeshBasicMaterial({color:P.ledAmber,transparent:true,opacity:0,side:THREE.DoubleSide,depthWrite:false});
  const doorHalo=new THREE.Mesh(new THREE.RingGeometry(.24,.34,28),doorHaloMat);
  doorHalo.rotation.x=-Math.PI/2;
  doorHalo.position.set(4.36,.024,layout.doors.front_door.z);
  scene.add(doorHalo);

  // 6. SOS Call Button (bedroom) & SOS Pull-Cord (bathroom)
  const sosBath=devices.sos_bathroom||{x:.77,y:.95,z:-1.12};
  m.soft(.03,.09,.08,P.deviceWhite,sosBath.x-.07,sosBath.y,sosBath.z,.01);
  m.cyl(.02,.02,.015,P.sosRed,sosBath.x-.09,sosBath.y,sosBath.z,scene).rotation.z=Math.PI/2;
  m.cyl(.004,.004,.62,P.sosRed,sosBath.x-.08,sosBath.y-.33,sosBath.z,scene);
  m.add(new THREE.ConeGeometry(.026,.045,3),P.sosRed,sosBath.x-.08,sosBath.y-.65,sosBath.z,scene);

  const sosBed=devices.sos_bedroom||{x:-2.6,y:.75,z:-3.56};
  m.soft(.08,.08,.03,P.deviceWhite,sosBed.x,sosBed.y,sosBed.z+.08,.01);
  m.cyl(.022,.022,.016,P.sosRed,sosBed.x,sosBed.y,sosBed.z+.10,scene).rotation.x=Math.PI/2;

  // Optional crisp floating facility callout badges (toggled via UI)
  const callouts=[
    ['离床感应垫',bedDev.x,.92,bedDev.z],
    ['毫米波雷达',devices.radar_bedroom?.x??-1.62,2.48,devices.radar_bedroom?.z??-3.35],
    ['跌倒雷达',devices.radar_bathroom?.x??.6,2.48,devices.radar_bathroom?.z??-3.35],
    ['智能音箱',devices.speaker_bedroom?.x??-2.22,1.02,devices.speaker_bedroom?.z??-3.22],
    ['踢脚夜灯',.95,.46,-.36],
    ['适老扶手',-.32,1.52,-2.28],
    ['紧急拉绳',sosBath.x-.08,.98,sosBath.z+.16],
    ['门磁预警',4.45,1.42,2.10],
    ['看护网关',4.45,1.62,1.30],
  ];
  for(const [text,cx,cy,cz] of callouts){
    const sp=badgeSprite(text,{
      bg:'rgba(14,76,68,0.92)',fg:'#ecfdf7',border:'rgba(111,216,190,0.8)',scale:1.05,
    });
    sp.position.set(cx,cy,cz);
    labelGroup.add(sp);
  }

  return {
    labelGroup,
    bedLedMat,
    bedStripMat,
    bedPulse,
    bedPulseMat,
    radars,
    speakers,
    hubScreenMat,
    hubPulse,
    hubPulseMat,
    doorLedMat,
    doorHalo,
    doorHaloMat,
  };
}

function buildRoomLabels(scene,layout){
  const positions={
    bedroom:[-3.0,-.2],
    bathroom:[-.3,-2.5],
    kitchen:[2.6,-1.6],
    hall:[.6,.15],
    living:[-1.3,2.55],
    entry:[3.45,1.55],
  };
  const group=new THREE.Group();
  scene.add(group);
  for(const [id,{label}] of Object.entries(layout.rooms)){
    const pt=positions[id];
    if(!pt)continue;
    const sp=badgeSprite(label,{scale:1.05});
    sp.position.set(pt[0],.12,pt[1]);
    group.add(sp);
  }
  const {x,z}=layout.doors.front_door;
  const doorBadge=badgeSprite('入户门',{bg:'rgba(52,42,33,0.88)',fg:'#f8efe2',scale:.95});
  doorBadge.position.set(x+.45,.28,z);
  group.add(doorBadge);
  return group;
}

export function buildApartment(scene,layout){
  const m=factory(scene);
  const [left,back,right,front]=layout.bounds;
  const width=right-left, depth=front-back;
  const cx=(left+right)/2, cz=(back+front)/2;

  // Architectural diorama base slab + subtle floor shadow
  m.soft(width+.36,.24,depth+.36,P.plinth,cx,-.13,cz,.04,scene,{r:.9});
  m.box(width+.24,.04,depth+.24,'#47413b',cx,-.015,cz,scene,{r:.85});

  // Main oak wood floor
  const woodMat=new THREE.MeshStandardMaterial({map:woodFloorTexture(),roughness:.76,metalness:.03});
  const floor=m.add(new THREE.PlaneGeometry(width,depth),woodMat,cx,.002,cz,scene,{cast:false});
  floor.rotation.x=-Math.PI/2;

  // Bathroom anti-slip slate tile floor (polygonOffset prevents any distant Z-fighting)
  const [bx,bz,br,bf]=layout.rooms.bathroom.bounds;
  const bathMat=new THREE.MeshStandardMaterial({
    map:tileFloorTexture(br-bx,bf-bz,[140,158,162],'#a4b0b2',.28),
    roughness:.78,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2,
  });
  const bathTile=m.add(new THREE.PlaneGeometry(br-bx,bf-bz),bathMat,(bx+br)/2,.010,(bz+bf)/2,scene,{cast:false});
  bathTile.rotation.x=-Math.PI/2;

  // Kitchen warm stone tile floor
  const [kx,kz,kr,kf]=layout.rooms.kitchen.bounds;
  const kitMat=new THREE.MeshStandardMaterial({
    map:tileFloorTexture(kr-kx,kf-kz,[216,209,197],'#c2bab0',.40),
    roughness:.8,polygonOffset:true,polygonOffsetFactor:-2,polygonOffsetUnits:-2,
  });
  const kitTile=m.add(new THREE.PlaneGeometry(kr-kx,kf-kz),kitMat,(kx+kr)/2,.010,(kz+kf)/2,scene,{cast:false});
  kitTile.rotation.x=-Math.PI/2;

  // Entry stone landing strip
  const [ex,ez,er,ef]=layout.rooms.entry.bounds;
  const entMat=new THREE.MeshStandardMaterial({
    map:tileFloorTexture(1.15,ef-ez,[178,170,160],'#a69e94',.35),
    roughness:.84,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1,
  });
  const entTile=m.add(new THREE.PlaneGeometry(1.15,ef-ez),entMat,er-.575,.009,(ez+ef)/2,scene,{cast:false});
  entTile.rotation.x=-Math.PI/2;

  const cutawayGroups=buildWallsAndOpenings(m,scene,layout);
  const bedroomRefs=buildBedroom(m,scene,layout);
  const bathroomRefs=buildBathroom(m,scene,layout);
  const kitchenRefs=buildKitchen(m,scene,layout);
  buildLivingAndDining(m,scene,layout);
  buildEntryAndHall(m,scene,layout);

  // Move north-wall mounted items into north cutaway group so rear orbits stay unobstructed
  cutawayGroups.north.add(bedroomRefs.artGroup,bathroomRefs.mirrorGroup,kitchenRefs.upperGroup);

  const lights=buildLights(m,scene,layout,kitchenRefs,bathroomRefs);
  const devices=buildCareDevices(m,scene,layout,cutawayGroups);
  const roomLabels=buildRoomLabels(scene,layout);

  // Smoothly update lights, care sensors, device reactions & dynamic cutaway walls
  function updateEnvironment(world,realSeconds,dt,{voicePulse=0,notifyPulse=0,doorAlert=false,faultRoom=null}={}){
    // 1. Smooth room lighting ramp-up / ramp-down
    const lightEase=1-Math.exp(-dt*7.5);
    for(const [room,rig] of Object.entries(lights)){
      const on=world.lights?.[room]??(room==='bedroom'&&world.light);
      const target=on?1:0;
      rig.cur=THREE.MathUtils.lerp(rig.cur,target,lightEase);
      const isFault=faultRoom===room&&!on;
      const flicker=isFault?(.35+.35*Math.sin(realSeconds*18)):0;
      rig.points.forEach((pt,i)=>{
        pt.intensity=rig.targets[i]*rig.cur;
      });
      for(const mat of rig.mats){
        if(isFault){
          mat.emissive.set('#f59e0b');
          mat.emissiveIntensity=flicker;
        }else{
          mat.emissive.set('#ffbd63');
          mat.emissiveIntensity=.04+rig.cur*1.15;
        }
      }
    }

    // 2. Bedside slippers visibility (visible only while elder is lying in bed)
    bedroomRefs.slippers.visible=world.actor?.state==='lying';

    // 3. Bed pressure sensor feedback
    const outOfBed=world.outSince!=null||(world.actor?.state&&world.actor.state!=='lying');
    const pulse=.5+.5*Math.sin(realSeconds*4.2);
    if(outOfBed){
      devices.bedLedMat.color.set(P.ledAmber);
      devices.bedLedMat.emissive.set(P.ledAmber);
      devices.bedLedMat.emissiveIntensity=.65+pulse*1.1;
      devices.bedStripMat.color.set(P.ledAmber);
      devices.bedStripMat.emissive.set(P.ledAmber);
      devices.bedStripMat.emissiveIntensity=.35+pulse*.55;
      devices.bedStripMat.opacity=.48;
      const ringT=(realSeconds*.85)%1;
      devices.bedPulse.scale.setScalar(1+ringT*2.4);
      devices.bedPulseMat.opacity=(1-ringT)*.62;
    }else{
      devices.bedLedMat.color.set(P.ledGreen);
      devices.bedLedMat.emissive.set(P.ledGreen);
      devices.bedLedMat.emissiveIntensity=.45+.3*Math.sin(realSeconds*1.6);
      devices.bedStripMat.color.set('#38bdf8');
      devices.bedStripMat.emissive.set('#38bdf8');
      devices.bedStripMat.emissiveIntensity=.10;
      devices.bedStripMat.opacity=.22;
      devices.bedPulseMat.opacity=0;
    }

    // 4. Millimeter-wave radars highlight in elder's active room
    const activeRoom=world.current_room;
    for(const [room,radar] of Object.entries(devices.radars)){
      const active=room===activeRoom;
      const targetOp=active?(.11+.05*Math.sin(realSeconds*3.2)):.018;
      radar.coneMat.opacity=THREE.MathUtils.lerp(radar.coneMat.opacity,targetOp,lightEase);
      radar.ledMat.emissiveIntensity=active?(1.0+.6*pulse):.25;
      radar.coneMat.color.set(active&&world.risk>60?P.ledAmber:P.ledCyan);
    }

    // 5. Smart speakers acoustic wave rings during voice reminder
    for(const sp of devices.speakers){
      if(voicePulse>0){
        sp.ringMat.color.set('#38bdf8');
        sp.ringMat.emissive.set('#38bdf8');
        sp.ringMat.emissiveIntensity=1.2+pulse*1.4;
        for(const w of sp.waves){
          const u=(realSeconds*.9+w.phase)%1;
          w.mesh.scale.setScalar(1+u*6.8);
          w.mesh.position.y=.17+u*.52;
          w.mat.opacity=(1-u)*Math.min(1,voicePulse)*.85;
        }
      }else{
        sp.ringMat.emissiveIntensity=.3;
        for(const w of sp.waves)w.mat.opacity=0;
      }
    }

    // 6. Entrance door magnetic sensor & warning halo
    if(doorAlert){
      devices.doorLedMat.color.set(P.ledRed);
      devices.doorLedMat.emissive.set(P.ledRed);
      devices.doorLedMat.emissiveIntensity=.9+pulse*1.4;
      const u=(realSeconds*1.1)%1;
      devices.doorHalo.scale.setScalar(.85+u*1.7);
      devices.doorHaloMat.color.set(P.ledRed);
      devices.doorHaloMat.opacity=(1-u)*.75;
    }else{
      devices.doorLedMat.color.set(P.ledGreen);
      devices.doorLedMat.emissive.set(P.ledGreen);
      devices.doorLedMat.emissiveIntensity=.65;
      devices.doorHaloMat.opacity=0;
    }

    // 7. Care hub risk-colored display & family notification pulse
    const risk=world.risk||0;
    const hubColor=notifyPulse>0?P.ledRed:risk>60?P.ledRed:risk>30?P.ledAmber:'#2dd4bf';
    devices.hubScreenMat.emissive.set(hubColor);
    devices.hubScreenMat.emissiveIntensity=notifyPulse>0?(1.2+pulse*1.2):.55;
    if(notifyPulse>0){
      const u=(realSeconds*1.2)%1;
      devices.hubPulse.scale.setScalar(1+u*3.2);
      devices.hubPulseMat.opacity=(1-u)*Math.min(1,notifyPulse)*.85;
    }else{
      devices.hubPulseMat.opacity=0;
    }
  }

  // Dynamic cutaway: automatically hide tall north/west wall upper portions when orbited behind them
  function updateCutaway(camera){
    const cam=camera.position;
    cutawayGroups.north.visible=cam.z>-2.2;
    cutawayGroups.west.visible=cam.x>-3.4;
  }

  return {
    cup:kitchenRefs.cupGroup,
    lights,
    devices,
    roomLabels,
    updateEnvironment,
    updateCutaway,
    setDeviceLabelsVisible(visible){
      devices.labelGroup.visible=visible;
    },
  };
}

export function createRoute(scene){
  const capacity=6000;
  const points=new Float32Array(capacity);
  const geometry=new THREE.BufferGeometry();
  geometry.setAttribute('position',new THREE.BufferAttribute(points,3).setUsage(THREE.DynamicDrawUsage));
  geometry.setDrawRange(0,0);
  const path=new THREE.Mesh(geometry,new THREE.MeshBasicMaterial({
    color:'#2dd4bf',side:THREE.DoubleSide,transparent:true,opacity:.9,depthWrite:false,
  }));
  path.frustumCulled=false;
  scene.add(path);
  const arrival=new THREE.Mesh(new THREE.RingGeometry(.075,.115,24),
    new THREE.MeshBasicMaterial({color:'#2dd4bf',side:THREE.DoubleSide}));
  arrival.rotation.x=-Math.PI/2;
  scene.add(arrival);

  return (actor,targets=[],visible=false,color='#2dd4bf')=>{
    path.visible=arrival.visible=visible&&targets.length>0;
    if(!path.visible)return;
    path.material.color.set(color);
    arrival.material.color.set(color);
    const route=[actor,...targets];
    let offset=0;
    for(let i=1;i<route.length;i++){
      const previous=route[i-1], next=route[i];
      const distance=Math.hypot(next.x-previous.x,next.z-previous.z);
      if(distance<.008)continue;
      const dx=(next.x-previous.x)/distance, dz=(next.z-previous.z)/distance;
      const nx=dz*.026,nz=-dx*.026;
      for(let start=0;start<distance&&offset+18<=capacity;start+=.22){
        const end=Math.min(start+.138,distance);
        const ax=previous.x+dx*start, az=previous.z+dz*start;
        const bx=previous.x+dx*end, bz=previous.z+dz*end;
        const height=.03;
        points.set([ax+nx,height,az+nz,ax-nx,height,az-nz,bx+nx,height,bz+nz,
          ax-nx,height,az-nz,bx-nx,height,bz-nz,bx+nx,height,bz+nz],offset);
        offset+=18;
      }
    }
    geometry.attributes.position.needsUpdate=true;
    geometry.setDrawRange(0,offset/3);
    const end=targets.at(-1);
    arrival.position.set(end.x,.032,end.z);
  };
}
