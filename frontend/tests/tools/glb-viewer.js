// Viewer uji aset GLB dengan Three.js dan loader yang sama seperti aplikasi (GLTFLoader + meshopt, seperti
// useGLTF drei). Dipakai tests/e2e/prop-*.spec.ts; hasil dibaca lewat window.__viewer.
//   light=app    : cahaya dunia AGORA (lib/lighting.json: hemisphere + matahari, ACES) + environment langit
//                  yang sama dengan aplikasi (lib/skyEnvironment.ts)
//   light=studio : RoomEnvironment (pantulan lingkungan), untuk membandingkan tampilan logam
//   env=off      : mode app tanpa environment (kondisi sebelum Lighting.tsx memakai environment)
//   ref=URL      : model pembanding skala (mis. /models/person1.glb) di samping kiri aset
import {
  ACESFilmicToneMapping, Box3, Color, DirectionalLight, HemisphereLight, Mesh, MeshStandardMaterial,
  PCFSoftShadowMap, PerspectiveCamera, PlaneGeometry, PMREMGenerator, Scene, SRGBColorSpace, Vector3,
  WebGLRenderer,
} from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js'
import lighting from '../../src/lib/lighting.json'
import { createSkyEnvironment, ENV_GAIN, HEMI_WITH_ENV } from '../../src/lib/skyEnvironment.ts'

const q = new URLSearchParams(location.search)
const src = q.get('src')
const mode = q.get('light') ?? 'app'
const view = q.get('view') ?? 'three_quarter'
const ref = q.get('ref')
const env = q.get('env') !== 'off'
const state = (window.__viewer = { ready: false, error: null, stats: null })

const BG = new Color('#2a2e35')
const renderer = new WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
renderer.setPixelRatio(1)
renderer.setSize(innerWidth, innerHeight)
renderer.outputColorSpace = SRGBColorSpace
renderer.toneMapping = ACESFilmicToneMapping
renderer.shadowMap.enabled = true
renderer.shadowMap.type = PCFSoftShadowMap
document.body.appendChild(renderer.domElement)

const scene = new Scene()
scene.background = BG
const lin = (c) => new Color().setRGB(c[0], c[1], c[2])
if (mode === 'studio') {
  scene.environment = new PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture
  const key = new DirectionalLight('#ffffff', 1.5)
  key.position.set(1.5, 3, 2)
  key.castShadow = true
  scene.add(key)
} else {
  // Angka sama dengan components/Lighting.tsx (SKY_GAIN 3.2, SUN_GAIN 0.95).
  const hemi = lighting.skyFill.strength * 3.2 * (env ? HEMI_WITH_ENV : 1)
  scene.add(new HemisphereLight(lin(lighting.skyFill.color), lin(lighting.bounce.color), hemi))
  const sun = new DirectionalLight(lin(lighting.sun.color), lighting.sun.strength * 0.95)
  sun.position.set(...lighting.sun.direction).multiplyScalar(5)
  sun.castShadow = true
  scene.add(sun)
  if (env) {
    scene.environment = createSkyEnvironment(renderer).texture
    scene.environmentIntensity = ENV_GAIN
  }
}
for (const l of scene.children) {
  if (l.isDirectionalLight) {
    l.shadow.mapSize.set(2048, 2048)
    Object.assign(l.shadow.camera, { left: -1.5, right: 1.5, top: 1.5, bottom: -1.5, near: 0.1, far: 20 })
    l.shadow.bias = -0.0002
  }
}
const ground = new Mesh(new PlaneGeometry(6, 6), new MeshStandardMaterial({ color: '#8f8a82', roughness: 0.9 }))
ground.rotation.x = -Math.PI / 2
ground.receiveShadow = true
scene.add(ground)

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder)
const load = (url) => new Promise((res, rej) => loader.load(url, res, undefined, rej))

function collect(root) {
  const mats = new Map()
  let tris = 0
  let meshes = 0
  root.traverse((o) => {
    if (!o.isMesh) return
    meshes++
    o.castShadow = o.receiveShadow = true
    const g = o.geometry
    tris += (g.index ? g.index.count : g.attributes.position.count) / 3
    for (const m of [o.material].flat()) mats.set(m.name, m)
  })
  const slots = ['map', 'normalMap', 'aoMap', 'roughnessMap', 'metalnessMap', 'emissiveMap']
  const materials = [...mats.values()].map((m) => ({
    name: m.name,
    type: m.type,
    transmission: m.transmission ?? 0,
    transparent: m.transparent,
    opacity: m.opacity,
    textures: Object.fromEntries(
      slots.filter((s) => m[s]).map((s) => [s, { w: m[s].image?.width ?? 0, h: m[s].image?.height ?? 0 }]),
    ),
  }))
  const box = new Box3().setFromObject(root)
  const size = box.getSize(new Vector3())
  return { meshes, tris: Math.round(tris), materials, bbox: { min: box.min.toArray(), max: box.max.toArray(), size: size.toArray() } }
}

const VIEWS = {
  front: [0, 0.35, 1],
  three_quarter: [0.75, 0.45, 1],
  back: [-0.7, 0.4, -1],
  side: [1, 0.3, 0],
}

function frame(box) {
  const c = box.getCenter(new Vector3())
  const r = box.getSize(new Vector3()).length() / 2
  const cam = new PerspectiveCamera(35, innerWidth / innerHeight, 0.01, 50)
  const dir = new Vector3(...(VIEWS[view] ?? VIEWS.three_quarter)).normalize()
  const fov = Math.min(cam.fov, (2 * Math.atan(Math.tan((cam.fov * Math.PI) / 360) * cam.aspect) * 180) / Math.PI)
  const dist = (r / Math.sin((fov * Math.PI) / 360)) * 1.05
  cam.position.copy(c).addScaledVector(dir, dist)
  cam.lookAt(c)
  return cam
}

/** Rata-rata luminans (0..1) piksel yang bukan latar: ukuran kasar seberapa gelap aset tampil. */
function luminance() {
  const gl = renderer.getContext()
  const w = gl.drawingBufferWidth
  const h = gl.drawingBufferHeight
  const px = new Uint8Array(w * h * 4)
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px)
  let n = 0
  let sum = 0
  for (let i = 0; i < px.length; i += 16) {
    const r = px[i], g = px[i + 1], b = px[i + 2]
    // abaikan latar #2a2e35 (lantai disembunyikan saat mengukur)
    if (Math.abs(r - 42) + Math.abs(g - 46) + Math.abs(b - 53) < 6) continue
    n++
    sum += (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
  }
  return { coverage: n / (px.length / 16), mean: n ? sum / n : 0 }
}

try {
  const t0 = performance.now()
  const gltf = await load(src)
  const loadMs = performance.now() - t0
  const asset = gltf.scene
  scene.add(asset)
  state.stats = { ...collect(asset), loadMs: Math.round(loadMs) }
  const fit = new Box3().setFromObject(asset)
  if (ref) {
    const person = (await load(ref)).scene
    const pb = new Box3().setFromObject(person)
    person.position.x = fit.min.x - 0.35 - pb.max.x
    scene.add(person)
    person.traverse((o) => o.isMesh && (o.castShadow = true))
    fit.union(new Box3().setFromObject(person))
  }
  const cam = frame(fit)
  // luminans aset diukur tanpa lantai (hanya aset di atas latar polos), lalu lantai ditampilkan lagi
  ground.visible = false
  renderer.render(scene, cam)
  state.stats.lumNoGround = luminance()
  ground.visible = true
  renderer.render(scene, cam)
  // untuk debugging dari tes: window.__viewer.scene / .render()
  Object.assign(state, { scene, render: () => renderer.render(scene, cam) })
  state.ready = true
  // uji manual: seret untuk memutar, scroll untuk zoom (render hanya saat kamera berubah)
  const controls = new OrbitControls(cam, renderer.domElement)
  controls.target.copy(fit.getCenter(new Vector3()))
  controls.update()
  controls.addEventListener('change', () => renderer.render(scene, cam))
} catch (e) {
  state.error = String(e?.stack ?? e)
  console.error(e)
}
