import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer } from 'three/addons/renderers/CSS2DRenderer.js';
import { createMap, MAP_LABELS } from './world/createMap.js';
import { AgentRegistry } from './agents/AgentRegistry.js';
import { AmbientWander } from './agents/AmbientWander.js';
import { Director } from './director/Director.js';
import { DEMO_PERSONAS } from './data/personas.js';
import { MAP_IDS, STANCE, WALK, toCssColor } from './vocab.js';
import { clamp } from './utils/random.js';

const container = document.getElementById('app');
const VIEW_SIZE = 30;

function showNoWebGl() {
  document.getElementById('no-webgl').hidden = false;
}

function buildLegend() {
  const legend = document.getElementById('legend');
  for (const stance of Object.values(STANCE)) {
    const item = document.createElement('li');
    const icon = document.createElement('span');
    icon.className = 'stance-icon';
    icon.textContent = stance.icon;
    icon.style.background = toCssColor(stance.color);
    item.append(icon, document.createTextNode(stance.label));
    legend.append(item);
  }
}

function start() {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true });
  } catch (error) {
    console.error(error);
    showNoWebGl();
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  container.append(renderer.domElement);

  const labelRenderer = new CSS2DRenderer();
  labelRenderer.domElement.className = 'label-layer';
  container.append(labelRenderer.domElement);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xcfe8f3);
  scene.fog = new THREE.Fog(0xcfe8f3, 90, 170);

  // Kamera isometrik ortografis sesuai 07-3D-VISUALIZATION.md.
  const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 400);
  camera.position.set(40, 36, 40);
  camera.lookAt(0, 0, 0);

  scene.add(new THREE.HemisphereLight(0xffffff, 0x6b8f5a, 0.9));
  const sun = new THREE.DirectionalLight(0xfff4e0, 1.6);
  sun.position.set(25, 40, 15);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.camera.left = -35;
  sun.shadow.camera.right = 35;
  sun.shadow.camera.top = 35;
  sun.shadow.camera.bottom = -35;
  sun.shadow.camera.near = 1;
  sun.shadow.camera.far = 120;
  sun.shadow.bias = -0.0005;
  scene.add(sun);

  // Template map dipilih lewat ?map=<id> atau dropdown di HUD (ID di vocab.js MAP_IDS).
  const requested = new URLSearchParams(location.search).get('map');
  let currentMapId = MAP_IDS.includes(requested) ? requested : 'generic';
  let map = createMap(currentMapId);
  scene.add(map.group);

  const registry = new AgentRegistry(scene, map);
  registry.cast(DEMO_PERSONAS);

  const ambient = new AmbientWander(map);
  for (const character of registry.list) ambient.attach(character);

  const director = new Director({ registry, map });

  // Ganti map tanpa mengubah agent: semua map memakai 5 zona dan batas lapangan yang sama.
  function switchMap(mapId) {
    if (mapId === currentMapId) return;
    scene.remove(map.group);
    map.dispose();
    currentMapId = mapId;
    map = createMap(mapId);
    scene.add(map.group);
    registry.map = map;
    ambient.map = map;
    director.map = map;
    window.agora.map = map;
  }

  const mapSelect = document.getElementById('map-select');
  for (const id of MAP_IDS) {
    const option = document.createElement('option');
    option.value = id;
    option.textContent = MAP_LABELS[id];
    mapSelect.append(option);
  }
  mapSelect.value = currentMapId;
  mapSelect.addEventListener('change', () => {
    switchMap(mapSelect.value);
    try {
      const url = new URL(location.href);
      url.searchParams.set('map', mapSelect.value);
      history.replaceState(null, '', url);
    } catch {
      // Abaikan: mengganti URL hanya kenyamanan.
    }
  });

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.screenSpacePanning = false;
  controls.minZoom = 0.6;
  controls.maxZoom = 3.5;
  controls.minPolarAngle = 0.35;
  controls.maxPolarAngle = 1.2;
  controls.target.set(0, 0, 0);
  controls.update();
  controls.saveState();

  // Batasi geser kamera agar tetap di area peta.
  controls.addEventListener('change', () => {
    const target = controls.target;
    const dx = clamp(target.x, -WALK.halfWidth, WALK.halfWidth) - target.x;
    const dz = clamp(target.z, -WALK.halfDepth, WALK.halfDepth) - target.z;
    if (dx !== 0 || dz !== 0) {
      target.x += dx;
      target.z += dz;
      camera.position.x += dx;
      camera.position.z += dz;
    }
  });

  document.getElementById('reset-view').addEventListener('click', () => controls.reset());

  function resize() {
    const width = container.clientWidth;
    const height = container.clientHeight;
    const aspect = width / height;
    // Di layar sempit (ponsel), perkecil skala agar lapangan tetap muat.
    const size = aspect < 1 ? (VIEW_SIZE * 0.75) / aspect : VIEW_SIZE;
    camera.left = (-size * aspect) / 2;
    camera.right = (size * aspect) / 2;
    camera.top = size / 2;
    camera.bottom = -size / 2;
    camera.updateProjectionMatrix();
    renderer.setSize(width, height);
    labelRenderer.setSize(width, height);
  }
  window.addEventListener('resize', resize);
  resize();

  const clock = new THREE.Clock();
  renderer.setAnimationLoop(() => {
    // Batasi dt supaya karakter tidak "melompat" setelah tab tidak aktif.
    const dt = Math.min(clock.getDelta(), 0.05);
    ambient.update(dt, registry.list);
    registry.update(dt);
    map.update(dt);
    controls.update();
    renderer.render(scene, camera);
    labelRenderer.render(scene, camera);
  });

  // Akses dari console browser untuk mencoba sutradara (lihat README.md).
  window.agora = { director, registry, map, ambient, switchMap };
}

buildLegend();
start();
