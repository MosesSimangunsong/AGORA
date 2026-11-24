import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'

// Daftar map dan orang. Tambah entri di sini saat ada map/orang baru di folder assets/.
const MAPS = [{ id: 'desa-abad-pertengahan', label: 'Desa abad pertengahan' }]
const PEOPLE = [
  { id: 'person1', name: 'Budi', start: [-1.2, 0.5] },
  { id: 'person2', name: 'Sari', start: [1.2, -0.5] },
]
const ASSETS = '../../assets'

const statusEl = document.getElementById('status')
const infoEl = document.getElementById('info')
const setStatus = (text, error = false) => {
  statusEl.textContent = text
  statusEl.className = error ? 'error' : ''
  statusEl.style.display = text ? 'grid' : 'none'
}

if (location.protocol === 'file:') {
  setStatus('Buka lewat Live Server (klik kanan index.html > Open with Live Server). file:// tidak bisa memuat modul dan model 3D.', true)
  throw new Error('file:// tidak didukung')
}

// ---------------------------------------------------------------- scene
const renderer = new THREE.WebGLRenderer({ antialias: true })
renderer.setPixelRatio(Math.min(devicePixelRatio, 2))
renderer.setSize(innerWidth, innerHeight)
renderer.shadowMap.enabled = true
renderer.toneMapping = THREE.ACESFilmicToneMapping
document.getElementById('app').appendChild(renderer.domElement)

const scene = new THREE.Scene()
scene.background = new THREE.Color(0xcfe3f2)
const camera = new THREE.PerspectiveCamera(45, innerWidth / innerHeight, 0.5, 600)
const HOME = new THREE.Vector3(60, 52, 60)
camera.position.copy(HOME)
const controls = new OrbitControls(camera, renderer.domElement)
controls.maxPolarAngle = Math.PI / 2.1
controls.minDistance = 4
controls.maxDistance = 140
controls.target.set(0, 0, 0)

scene.add(new THREE.HemisphereLight(0xdfeeff, 0x5a6b3a, 1.1))
const sun = new THREE.DirectionalLight(0xfff1dc, 2.4)
sun.position.set(40, 70, 30)
sun.castShadow = true
sun.shadow.mapSize.set(2048, 2048)
Object.assign(sun.shadow.camera, { left: -65, right: 65, top: 65, bottom: -65, near: 1, far: 220 })
sun.shadow.bias = -0.0004
scene.add(sun)

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight
  camera.updateProjectionMatrix()
  renderer.setSize(innerWidth, innerHeight)
})
document.getElementById('reset').onclick = () => {
  camera.position.copy(HOME)
  controls.target.set(0, 0, 0)
}
document.getElementById('shadows').onchange = (e) => {
  sun.castShadow = e.target.checked
}

// ---------------------------------------------------------------- muat aset
const loader = new GLTFLoader()
const loadGlb = (url) => loader.loadAsync(url)

let mapRoot = null
let mapMeta = null
const people = []

function disposeMap() {
  if (mapRoot) scene.remove(mapRoot)
  mapRoot = null
}

async function loadMap(id) {
  setStatus('Memuat map…')
  disposeMap()
  const base = `${ASSETS}/map/${id}`
  const [gltf, meta] = await Promise.all([loadGlb(`${base}/map.glb`), fetch(`${base}/map.json`).then((r) => r.json())])
  gltf.scene.traverse((o) => {
    if (o.isMesh) { o.castShadow = true; o.receiveShadow = true }
  })
  mapRoot = gltf.scene
  mapMeta = meta
  scene.add(mapRoot)
  setStatus('')
}

async function loadPerson(p) {
  const gltf = await loadGlb(`${ASSETS}/person/${p.id}/person.glb`)
  const root = new THREE.Group()
  gltf.scene.traverse((o) => {
    if (o.isMesh) { o.castShadow = true; o.receiveShadow = false }
  })
  root.add(gltf.scene)
  root.position.set(p.start[0], groundY(p.start[0], p.start[1]), p.start[1])
  scene.add(root)
  return { ...p, root, goal: null, wait: Math.random() * 2, speed: 1.1 + Math.random() * 0.4 }
}

// ---------------------------------------------------------------- rintangan dari map.json
const groundY = (x, z) => (Math.hypot(x, z) < 7.6 ? 0.04 : 0.02)

function inPoly(x, z, pts) {
  let inside = false
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, zi] = pts[i]
    const [xj, zj] = pts[j]
    if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi + 1e-12) + xi) inside = !inside
  }
  return inside
}
function blocked(x, z, pad = 0.5) {
  if (!mapMeta) return false
  for (const o of mapMeta.obstacles) {
    if (o.type === 'circle' ? Math.hypot(x - o.x, z - o.z) < o.r + pad : inPoly(x, z, o.pts)) return true
  }
  return false
}
function segmentClear(a, b) {
  const n = Math.ceil(Math.hypot(b.x - a.x, b.z - a.z) / 0.4)
  for (let i = 1; i <= n; i++) {
    if (blocked(a.x + ((b.x - a.x) * i) / n, a.z + ((b.z - a.z) * i) / n)) return false
  }
  return true
}
function pickGoal(from) {
  const w = mapMeta?.walk ?? { halfWidth: 40, halfDepth: 30 }
  for (let i = 0; i < 60; i++) {
    const g = new THREE.Vector3((Math.random() * 2 - 1) * (w.halfWidth - 2), 0, (Math.random() * 2 - 1) * (w.halfDepth - 2))
    // tetap di sekitar desa (radius 30) dan jalur lurusnya bebas rintangan
    if (g.length() < 30 && !blocked(g.x, g.z) && segmentClear(from, g)) return g
  }
  return null
}

// ---------------------------------------------------------------- loop
const clock = new THREE.Clock()
const walkBox = document.getElementById('walk')
function tick() {
  const dt = Math.min(clock.getDelta(), 0.1)
  if (walkBox.checked && mapMeta) {
    for (const p of people) {
      const pos = p.root.position
      if (!p.goal) {
        p.wait -= dt
        if (p.wait <= 0) p.goal = pickGoal(pos)
        if (!p.goal) p.wait = 1
        continue
      }
      const dx = p.goal.x - pos.x
      const dz = p.goal.z - pos.z
      const d = Math.hypot(dx, dz)
      if (d < 0.2) {
        p.goal = null
        p.wait = 1 + Math.random() * 3
        continue
      }
      const step = Math.min(d, p.speed * dt)
      pos.x += (dx / d) * step
      pos.z += (dz / d) * step
      pos.y = groundY(pos.x, pos.z)
      // model menghadap +Z; putar lewat sudut terpendek
      const diff = Math.atan2(dx, dz) - p.root.rotation.y
      p.root.rotation.y += Math.atan2(Math.sin(diff), Math.cos(diff)) * Math.min(1, dt * 8)
    }
  }
  controls.update()
  renderer.render(scene, camera)
  requestAnimationFrame(tick)
}

// ---------------------------------------------------------------- mulai
const select = document.getElementById('map-select')
for (const m of MAPS) select.add(new Option(m.label, m.id))
select.onchange = () => loadMap(select.value).catch(fail)
const fail = (e) => {
  console.error(e)
  setStatus(`Gagal memuat: ${e.message}. Pastikan Live Server dibuka dari folder repo (agora/) dan ada koneksi internet untuk Three.js.`, true)
}

try {
  await loadMap(MAPS[0].id)
  for (const p of PEOPLE) people.push(await loadPerson(p))
  infoEl.textContent = `${people.length} orang · ${MAPS[0].label}`
  window.agora = { scene, camera, controls, people, loadMap }
  tick()
} catch (e) {
  fail(e)
}
