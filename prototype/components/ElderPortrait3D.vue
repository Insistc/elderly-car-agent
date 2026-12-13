<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { createElderActor } from './elderActor.js';

const props = defineProps({
  elder: { type: Object, required: true },
});

const host = ref(null);
const pose = ref('standing'); // 'standing' | 'walking' | 'seated'
const caneOn = ref(true);
const renderError = ref(false);

let renderer, scene, camera, controls, actor, animId, observer, prevTime = 0, simTime = 0;

function fit() {
  if (!host.value || !renderer || !camera) return;
  const { width, height } = host.value.getBoundingClientRect();
  if (!width || !height) return;
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
  renderer.setSize(width, height);
}

watch(() => props.elder, profile => {
  actor?.applyAppearance(profile);
}, { deep: true });

watch(caneOn, val => {
  actor?.setCaneVisible(val);
});

function tick(now) {
  const dt = Math.min(.05, (now - (prevTime || now)) / 1000);
  prevTime = now;
  simTime += dt;
  controls?.update();

  const fakeWorld = {
    run_id: `portrait-${props.elder?.id || 'E001'}`,
    time: simTime,
    started: true,
    paused: false,
    speed: 1,
    actor: { x: 0, z: 0, state: pose.value, progress: 0 },
    targets: pose.value === 'walking' ? [{ x: 0, z: 2 }] : [],
  };
  const fakeObjects = {
    chair: { x: 0, z: -.16 },
  };
  actor.update(fakeWorld, fakeObjects, true, dt, simTime);
  if (pose.value !== 'seated') {
    actor.group.position.set(0, 0, 0);
  }
  renderer.render(scene, camera);
  animId = requestAnimationFrame(tick);
}

onMounted(() => {
  scene = new THREE.Scene();
  scene.background = new THREE.Color('#eef2f6');

  camera = new THREE.PerspectiveCamera(32, .85, .1, 30);
  camera.position.set(1.15, 1.38, 2.75);

  try {
    renderer = new THREE.WebGLRenderer({ antialias: true });
  } catch {
    renderError.value = true;
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.08;
  host.value.appendChild(renderer.domElement);

  // Soft studio three-point lighting
  const hemi = new THREE.HemisphereLight(0xffffff, 0xcbd5e1, 1.35);
  const key = new THREE.DirectionalLight(0xfff7ed, 1.45);
  key.position.set(2.4, 4.2, 3.2);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -1.5, right: 1.5, top: 2.2, bottom: -.5, near: .5, far: 12 });
  key.shadow.bias = -.0003;
  const rim = new THREE.DirectionalLight(0xdbeafe, .65);
  rim.position.set(-2.5, 2.5, -2.5);
  scene.add(hemi, key, rim);

  // Studio pedestal & subtle ring
  const pedestal = new THREE.Mesh(
    new THREE.CylinderGeometry(.64, .70, .06, 48),
    new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: .6 }),
  );
  pedestal.position.y = -.03;
  pedestal.receiveShadow = true;
  scene.add(pedestal);

  const ring = new THREE.Mesh(
    new THREE.RingGeometry(.62, .655, 48),
    new THREE.MeshBasicMaterial({ color: '#0f766e', transparent: true, opacity: .35, side: THREE.DoubleSide }),
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = .002;
  scene.add(ring);

  // Subtle floor plane
  const floor = new THREE.Mesh(
    new THREE.CircleGeometry(4.5, 48),
    new THREE.MeshStandardMaterial({ color: '#e6ecf2', roughness: .92 }),
  );
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -.06;
  floor.receiveShadow = true;
  scene.add(floor);

  actor = createElderActor(scene);
  actor.applyAppearance(props.elder);
  actor.setCaneVisible(caneOn.value);

  controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(0, .86, 0);
  controls.enableDamping = true;
  controls.dampingFactor = .08;
  controls.enablePan = false;
  controls.autoRotate = true;
  controls.autoRotateSpeed = 1.1;
  controls.minPolarAngle = .4;
  controls.maxPolarAngle = Math.PI * .49;
  controls.minDistance = 1.7;
  controls.maxDistance = 4.2;
  controls.addEventListener('start', () => { controls.autoRotate = false; });
  controls.update();

  fit();
  observer = new ResizeObserver(fit);
  observer.observe(host.value);
  animId = requestAnimationFrame(tick);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(animId);
  observer?.disconnect();
  controls?.dispose();
  const mats = new Set(), geos = new Set(), texs = new Set();
  scene?.traverse(obj => {
    if (obj.geometry) geos.add(obj.geometry);
    for (const m of [obj.material].flat().filter(Boolean)) {
      mats.add(m);
      if (m.map) texs.add(m.map);
    }
  });
  for (const r of [...texs, ...mats, ...geos]) r.dispose();
  renderer?.dispose();
  renderer?.domElement.remove();
});
</script>

<template>
  <div class="portrait-stage">
    <div ref="host" class="portrait-canvas" role="img" :aria-label="`${elder?.name} 三维形象展示`">
      <p v-if="renderError" class="portrait-err">无法加载 3D 形象</p>
      <span class="portrait-hint">拖拽 360° 旋转查看</span>
    </div>
    <div class="portrait-bar">
      <div class="pose-tabs">
        <button type="button" :class="{ active: pose === 'standing' }" @click="pose = 'standing'">站立</button>
        <button type="button" :class="{ active: pose === 'walking' }" @click="pose = 'walking'">行走</button>
        <button type="button" :class="{ active: pose === 'seated' }" @click="pose = 'seated'">坐姿</button>
      </div>
      <label class="cane-toggle"><input v-model="caneOn" type="checkbox"> 手杖</label>
    </div>
  </div>
</template>

<style scoped>
.portrait-stage {
  border: 1px solid #e5e7eb; border-radius: 12px; overflow: hidden; background: #eef2f6;
  display: flex; flex-direction: column;
}
.portrait-canvas {
  position: relative; width: 100%; height: 390px; cursor: grab;
}
.portrait-canvas:active { cursor: grabbing; }
.portrait-err { margin: 0; padding: 24px; color: #64748b; text-align: center; }
.portrait-hint {
  position: absolute; right: 10px; bottom: 10px;
  padding: 2px 8px; border-radius: 6px; font-size: 11px;
  background: rgba(15, 23, 42, .56); color: #f1f5f9; pointer-events: none;
}
.portrait-bar {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 9px 12px; background: #fff; border-top: 1px solid #eff1f4;
}
.pose-tabs { display: inline-flex; background: #f3f4f6; padding: 2px; border-radius: 7px; gap: 2px; }
.pose-tabs button {
  border: 0; background: transparent; padding: 4px 10px; border-radius: 5px;
  font-size: 12px; color: #4b5563; cursor: pointer;
}
.pose-tabs button.active { background: #fff; color: #0f766e; font-weight: 600; box-shadow: 0 1px 2px rgba(15, 23, 42, .08); }
.cane-toggle { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: #4b5563; cursor: pointer; }
.cane-toggle input { accent-color: #0f766e; margin: 0; }
</style>
