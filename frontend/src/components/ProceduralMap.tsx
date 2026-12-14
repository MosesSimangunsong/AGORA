import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Html } from '@react-three/drei'
import { useFrame } from '@react-three/fiber'
import {
  BoxGeometry,
  CanvasTexture,
  Color,
  ConeGeometry,
  CylinderGeometry,
  DodecahedronGeometry,
  DoubleSide,
  IcosahedronGeometry,
  MeshStandardMaterial,
  Object3D,
  PlaneGeometry,
  RepeatWrapping,
  SRGBColorSpace,
  Shape,
  SphereGeometry,
  Vector2,
  type EulerOrder,
  type InstancedMesh,
  type BufferGeometry,
  type Material,
} from 'three'
import { MAP_THEME } from '../lib/mapTheme'
import { reportMapError } from '../lib/navigation'
import { useSimulation } from '../store'
import { FURNITURE_KINDS, Furniture, Landmark, RoomWalls, type Palette, type Prop } from './ProceduralParts'

// Map prosedural: dunia dibangun dari denah AI yang sudah divalidasi backend (backend/app/world.py).
// Semua bentuk berasal dari geometri dasar Three.js dan tekstur kanvas, tanpa file .glb. Letak benda dan
// rintangannya berasal dari JSON yang sama dengan navigasi, jadi agen tidak menembus benda yang terlihat.

type Point = [number, number]

interface Decor {
  kind: 'tuft' | 'flower' | 'rock' | 'bush'
  x: number
  z: number
  s: number
  color?: string
}

type Area =
  | { kind: string; shape: 'circle'; x: number; z: number; r: number }
  | { kind: string; shape: 'rect'; x: number; z: number; w: number; d: number; rot: number; cols?: number }
  | { kind: string; shape: 'poly'; pts: Point[] }
  | { kind: string; shape: 'segment'; a: Point; b: Point; width: number }

interface World {
  name: string
  environment?: 'outdoor' | 'indoor'
  ground: string
  landmark?: string
  palette?: Palette
  wall_items?: string[]
  walls?: string
  walk: { halfWidth: number; halfDepth: number }
  zones: Record<string, { center: Point; radius: number; label: string; kind: string }>
  areas: Area[]
  props: Prop[]
  decor?: Decor[]
}

const GROUND_COLOR: Record<string, string> = {
  grass: '#7fae5a',
  dirt: '#a8865c',
  sand: '#d9c48f',
  paved: '#c4c0b6',
  // Lantai ruangan.
  tile: '#dcd8d0',
  wood: '#b48a5e',
  carpet: '#7d8899',
  concrete: '#aaa9a3',
}
const groundColor = (world: World) => world.palette?.ground ?? GROUND_COLOR[world.ground] ?? GROUND_COLOR.grass
const AREA_COLOR: Record<string, string> = {
  plantation: '#8f9c52',
  field: '#c9b26a',
  clearing: '#93bd6c',
  plaza: '#d3cab8',
  path: '#c9ad84',
  pathEdge: '#9c8160',
  parking: '#5f6368',
  water: '#3f8fd0',
  shore: '#d6c08a',
}
// Urutan tumpuk bidang datar (di atas tanah) supaya tidak berkedip (z-fighting).
const AREA_Y: Record<string, number> = {
  plantation: 0.01,
  field: 0.012,
  clearing: 0.014,
  pathEdge: 0.016,
  path: 0.018,
  parking: 0.02,
  plaza: 0.022,
  shore: 0.026,
  water: 0.03,
  walkway: 0.018,
  rug: 0.022,
}
const ISLAND_DEPTH = 3
const BEVEL = 0.35

function useWorld(): World | null {
  const [world, setWorld] = useState<World | null>(null)
  useEffect(() => {
    let active = true
    fetch(MAP_THEME.json)
      .then((res) => (res.ok ? (res.json() as Promise<World>) : res.json().then((b) => Promise.reject(new Error(b?.detail ?? res.status)))))
      .then((data) => active && setWorld(data))
      .catch((err: Error) => reportMapError(`Map prosedural gagal dimuat: ${err.message}`))
    return () => {
      active = false
    }
  }, [])
  return world
}

/** Pseudo-acak deterministik per benda (dari posisinya), supaya bentuk tidak berubah tiap render. */
function jitter(x: number, z: number, salt: number): number {
  const s = Math.sin(x * 12.9898 + z * 78.233 + salt * 37.719) * 43758.5453
  return s - Math.floor(s)
}

function seededRandom(text: string): () => number {
  let seed = 2166136261
  for (const ch of text) seed = Math.imul(seed ^ ch.charCodeAt(0), 16777619)
  return () => {
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

// ---------- Instancing: benda yang jumlahnya ratusan digambar dalam satu draw call ----------

interface InstanceItem {
  position: [number, number, number]
  rotation?: [number, number, number]
  /** Urutan rotasi; daun sawit memakai 'YXZ' (miring dulu, lalu diputar ke arahnya). */
  order?: EulerOrder
  scale?: [number, number, number]
  color?: string
}

function Instanced({ items, geometry, material, shadow = true }: { items: InstanceItem[]; geometry: BufferGeometry; material: Material; shadow?: boolean }) {
  const ref = useRef<InstancedMesh>(null)
  useLayoutEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    const dummy = new Object3D()
    const color = new Color()
    items.forEach((item, i) => {
      dummy.position.set(...item.position)
      const [rx, ry, rz] = item.rotation ?? [0, 0, 0]
      dummy.rotation.set(rx, ry, rz, item.order ?? 'XYZ')
      dummy.scale.set(...(item.scale ?? [1, 1, 1]))
      dummy.updateMatrix()
      mesh.setMatrixAt(i, dummy.matrix)
      if (item.color) mesh.setColorAt(i, color.set(item.color))
    })
    mesh.instanceMatrix.needsUpdate = true
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
    mesh.computeBoundingSphere()
  }, [items])
  if (items.length === 0) return null
  return <instancedMesh ref={ref} args={[geometry, material, items.length]} castShadow={shadow} receiveShadow />
}

// Geometri dan material dipakai bersama oleh semua instans dan semua benda sejenis.
const GEO = {
  box: new BoxGeometry(1, 1, 1),
  plane: new PlaneGeometry(1, 1),
  palmTrunk: new CylinderGeometry(0.16, 0.24, 1, 7),
  palmLeaf: new BoxGeometry(0.55, 0.05, 2.6),
  trunk: new CylinderGeometry(0.14, 0.2, 1, 6),
  crown: new IcosahedronGeometry(1, 0),
  pine: new ConeGeometry(1, 1, 7),
  blade: new ConeGeometry(0.07, 1, 3),
  bloom: new SphereGeometry(1, 6, 5),
  rock: new DodecahedronGeometry(1, 0),
  wheel: new CylinderGeometry(0.34, 0.34, 0.25, 10),
}
const white = (extra: ConstructorParameters<typeof MeshStandardMaterial>[0] = {}) => new MeshStandardMaterial({ color: '#ffffff', ...extra })
const MAT = {
  bark: new MeshStandardMaterial({ color: '#6d4c35', roughness: 0.95 }),
  palmBark: new MeshStandardMaterial({ color: '#7a5a3c', roughness: 0.95 }),
  leaf: white({ roughness: 0.8, side: DoubleSide }),
  foliage: white({ flatShading: true, roughness: 0.9 }),
  tinted: white({ roughness: 0.85 }),
  rock: new MeshStandardMaterial({ color: '#8d8a84', flatShading: true, roughness: 1 }),
  windowGlass: new MeshStandardMaterial({ color: '#a9d4ee', emissive: '#2b4e66', emissiveIntensity: 0.25, roughness: 0.2, metalness: 0.3 }),
  frame: new MeshStandardMaterial({ color: '#eceff1', roughness: 0.6 }),
  tire: new MeshStandardMaterial({ color: '#212121', roughness: 0.9 }),
  carGlass: new MeshStandardMaterial({ color: '#37474f', roughness: 0.15, metalness: 0.4 }),
  wood: new MeshStandardMaterial({ color: '#8d6e63', roughness: 0.9 }),
  metal: new MeshStandardMaterial({ color: '#455a64', roughness: 0.5, metalness: 0.5 }),
}

// ---------- Pulau dan tanah ----------

function roundedRect(w: number, d: number, r: number): Shape {
  const s = new Shape()
  const x = -w / 2
  const y = -d / 2
  s.moveTo(x + r, y)
  s.lineTo(x + w - r, y)
  s.quadraticCurveTo(x + w, y, x + w, y + r)
  s.lineTo(x + w, y + d - r)
  s.quadraticCurveTo(x + w, y + d, x + w - r, y + d)
  s.lineTo(x + r, y + d)
  s.quadraticCurveTo(x, y + d, x, y + d - r)
  s.lineTo(x, y + r)
  s.quadraticCurveTo(x, y, x + r, y)
  return s
}

/** Tekstur tanah: warna dasar dengan bercak terang-gelap dan bintik halus, supaya tidak tampak satu warna rata. */
function groundTexture(world: World, w: number, d: number): CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = 1024
  canvas.height = Math.round((1024 * d) / w)
  const ctx = canvas.getContext('2d')!
  const base = new Color(groundColor(world))
  const rand = seededRandom(world.name)
  ctx.fillStyle = `#${base.getHexString()}`
  ctx.fillRect(0, 0, canvas.width, canvas.height)
  const tone = (light: number) => `#${base.clone().offsetHSL((rand() - 0.5) * 0.03, (rand() - 0.5) * 0.08, light).getHexString()}`
  for (let i = 0; i < 700; i++) {
    const x = rand() * canvas.width
    const y = rand() * canvas.height
    const r = 10 + rand() * 60
    const g = ctx.createRadialGradient(x, y, 0, x, y, r)
    g.addColorStop(0, tone((rand() - 0.5) * 0.12))
    g.addColorStop(1, 'rgba(0,0,0,0)')
    ctx.globalAlpha = ['paved', 'tile', 'wood', 'concrete'].includes(world.ground) ? 0.12 : 0.35
    ctx.fillStyle = g
    ctx.fillRect(x - r, y - r, 2 * r, 2 * r)
  }
  const pxPerMeter = canvas.width / w
  const seam = `#${base.clone().offsetHSL(0, 0, -0.12).getHexString()}`
  if (world.ground === 'paved' || world.ground === 'tile') {
    // Ubin (2 m di luar, 1 m di dalam ruangan): garis nat tipis yang sedikit lebih gelap.
    const size = (world.ground === 'tile' ? 1 : 2) * pxPerMeter
    ctx.globalAlpha = 0.45
    ctx.fillStyle = seam
    for (let x = 0; x < canvas.width; x += size) ctx.fillRect(x, 0, 1.2, canvas.height)
    for (let y = 0; y < canvas.height; y += size) ctx.fillRect(0, y, canvas.width, 1.2)
  } else if (world.ground === 'wood') {
    // Papan kayu 0,5 m memanjang timur-barat dengan sambungan berselang.
    const plank = 0.5 * pxPerMeter
    for (let y = 0, row = 0; y < canvas.height; y += plank, row++) {
      ctx.globalAlpha = 0.35
      ctx.fillStyle = tone((rand() - 0.5) * 0.08)
      ctx.fillRect(0, y, canvas.width, plank)
      ctx.globalAlpha = 0.6
      ctx.fillStyle = seam
      ctx.fillRect(0, y, canvas.width, 1)
      for (let x = (row % 2) * 2 * pxPerMeter; x < canvas.width; x += 4 * pxPerMeter) ctx.fillRect(x, y, 1, plank)
    }
  }
  ctx.globalAlpha = 0.5
  for (let i = 0; i < 9000; i++) {
    ctx.fillStyle = tone((rand() - 0.5) * 0.2)
    ctx.fillRect(rand() * canvas.width, rand() * canvas.height, 1 + rand() * 2, 1 + rand() * 2)
  }
  const texture = new CanvasTexture(canvas)
  texture.colorSpace = SRGBColorSpace
  // UV tutup ExtrudeGeometry = koordinat bentuk; peta [-w/2, w/2] ke [0, 1].
  texture.repeat.set(1 / w, 1 / d)
  texture.offset.set(0.5, 0.5)
  texture.anisotropy = 4
  return texture
}

/** Tekstur sisi pulau: lapisan tanah berwarna berbeda, rumput tipis di bibir atas. */
function sideTexture(world: World): CanvasTexture {
  const canvas = document.createElement('canvas')
  canvas.width = 8
  canvas.height = 128
  const ctx = canvas.getContext('2d')!
  const layers: [number, string][] = [
    [0.1, groundColor(world)],
    [0.22, '#8a5a3b'],
    [0.5, '#7a4e33'],
    [0.75, '#6b452e'],
    [1, '#5a3a28'],
  ]
  let from = 0
  for (const [to, color] of layers) {
    ctx.fillStyle = color
    ctx.fillRect(0, from * 128, 8, (to - from) * 128 + 1)
    from = to
  }
  const texture = new CanvasTexture(canvas)
  texture.colorSpace = SRGBColorSpace
  texture.wrapS = RepeatWrapping
  // v dinding = z ekstrusi; [-BEVEL, depth+BEVEL] dipetakan ke [0, 1] (baris atas kanvas = bibir pulau).
  const span = ISLAND_DEPTH + 2 * BEVEL
  texture.repeat.set(0.1, 1 / span)
  texture.offset.set(0, BEVEL / span)
  return texture
}

function Island({ world, corner }: { world: World; corner: number }) {
  const w = world.walk.halfWidth * 2 + 6
  const d = world.walk.halfDepth * 2 + 6
  const { shape, top, side } = useMemo(
    () => ({ shape: roundedRect(w, d, corner), top: groundTexture(world, w, d), side: sideTexture(world) }),
    [world, w, d, corner],
  )
  useEffect(
    () => () => {
      top.dispose()
      side.dispose()
    },
    [top, side],
  )
  return (
    <mesh position={[0, -(ISLAND_DEPTH + BEVEL), 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <extrudeGeometry args={[shape, { depth: ISLAND_DEPTH, bevelEnabled: true, bevelThickness: BEVEL, bevelSize: 0.5, bevelSegments: 3, curveSegments: 10 }]} />
      <meshStandardMaterial attach="material-0" map={top} roughness={1} />
      <meshStandardMaterial attach="material-1" map={side} roughness={1} />
    </mesh>
  )
}

// ---------- Tanaman dan hiasan ----------

function Palms({ palms }: { palms: Prop[] }) {
  const { trunks, leaves } = useMemo(() => {
    const trunks: InstanceItem[] = []
    const leaves: InstanceItem[] = []
    for (const p of palms) {
      const h = p.h ?? 6
      trunks.push({ position: [p.x, h / 2, p.z], scale: [1, h, 1], rotation: [(jitter(p.x, p.z, 7) - 0.5) * 0.12, 0, (jitter(p.x, p.z, 8) - 0.5) * 0.12] })
      const count = 8
      for (let i = 0; i < count; i++) {
        const yaw = (i / count) * Math.PI * 2 + jitter(p.x, p.z, i) * 0.4
        // Daun memanjang ke luar dari puncak batang lalu melengkung ke bawah.
        const len = 2.6
        const droop = 0.35 + jitter(p.x, p.z, i + 9) * 0.25
        const cx = p.x + Math.sin(yaw) * (len / 2) * Math.cos(droop)
        const cz = p.z + Math.cos(yaw) * (len / 2) * Math.cos(droop)
        const cy = h - Math.sin(droop) * (len / 2)
        leaves.push({ position: [cx, cy, cz], rotation: [droop, yaw, 0], order: 'YXZ', color: i % 2 ? '#3f7d32' : '#4f9139' })
      }
    }
    return { trunks, leaves }
  }, [palms])
  return (
    <>
      <Instanced items={trunks} geometry={GEO.palmTrunk} material={MAT.palmBark} />
      <Instanced items={leaves} geometry={GEO.palmLeaf} material={MAT.leaf} />
    </>
  )
}

/** Pohon rindang (mahkota bersegi) dan sebagian cemara (kerucut bertingkat), dipilih dari posisi pohon. */
function Trees({ trees }: { trees: Prop[] }) {
  const { trunks, crowns, pines } = useMemo(() => {
    const trunks: InstanceItem[] = []
    const crowns: InstanceItem[] = []
    const pines: InstanceItem[] = []
    for (const t of trees) {
      const r = t.r ?? 1
      const pine = jitter(t.x, t.z, 5) < 0.3
      const h = pine ? 0.9 + r * 0.5 : 1.4 + r
      trunks.push({ position: [t.x, h / 2, t.z], scale: [r, h, r] })
      if (pine) {
        const green = ['#2f6b3a', '#356f3c', '#2b5e34'][Math.floor(jitter(t.x, t.z, 6) * 3)]
        for (let tier = 0; tier < 3; tier++) {
          const size = (1.5 - tier * 0.35) * r
          pines.push({ position: [t.x, h + 0.8 + tier * 1.05 * r, t.z], scale: [size, 1.9 * r, size], rotation: [0, tier, 0], color: green })
        }
        continue
      }
      const size = 1.4 * r + 0.4
      const color = ['#4c8a3f', '#5b9a45', '#3f7a38', '#6aa24a'][Math.floor(jitter(t.x, t.z, 3) * 4)]
      crowns.push({
        position: [t.x, h + size * 0.55, t.z],
        rotation: [0, jitter(t.x, t.z, 1) * Math.PI, 0],
        scale: [size, size * (0.9 + jitter(t.x, t.z, 2) * 0.3), size],
        color,
      })
      // Gumpalan kedua yang lebih kecil supaya mahkota tidak berbentuk satu bola.
      const a = jitter(t.x, t.z, 4) * Math.PI * 2
      crowns.push({ position: [t.x + Math.cos(a) * size * 0.5, h + size * 0.35, t.z + Math.sin(a) * size * 0.5], scale: [size * 0.6, size * 0.55, size * 0.6], color })
    }
    return { trunks, crowns, pines }
  }, [trees])
  return (
    <>
      <Instanced items={trunks} geometry={GEO.trunk} material={MAT.bark} />
      <Instanced items={crowns} geometry={GEO.crown} material={MAT.foliage} />
      <Instanced items={pines} geometry={GEO.pine} material={MAT.foliage} />
    </>
  )
}

function DecorLayer({ decor }: { decor: Decor[] }) {
  const sets = useMemo(() => {
    const blades: InstanceItem[] = []
    const blooms: InstanceItem[] = []
    const rocks: InstanceItem[] = []
    const bushes: InstanceItem[] = []
    for (const d of decor) {
      const j = (salt: number) => jitter(d.x, d.z, salt)
      if (d.kind === 'tuft') {
        for (let i = 0; i < 4; i++) {
          const a = (i / 4) * Math.PI * 2 + j(i)
          blades.push({
            position: [d.x + Math.cos(a) * 0.08, d.s / 2, d.z + Math.sin(a) * 0.08],
            rotation: [Math.cos(a) * 0.35, 0, -Math.sin(a) * 0.35],
            scale: [1, d.s * (0.8 + j(i + 4) * 0.5), 1],
            color: j(i + 8) < 0.5 ? '#5e9a3f' : '#6fae48',
          })
        }
      } else if (d.kind === 'flower') {
        for (let i = 0; i < 3; i++) {
          const a = (i / 3) * Math.PI * 2 + j(i)
          const bx = d.x + Math.cos(a) * d.s * 0.8
          const bz = d.z + Math.sin(a) * d.s * 0.8
          blades.push({ position: [bx, 0.12, bz], scale: [0.6, 0.25, 0.6], color: '#4f8d3a' })
          blooms.push({ position: [bx, 0.26, bz], scale: [0.09, 0.07, 0.09], color: d.color ?? '#ffd54f' })
        }
      } else if (d.kind === 'rock') {
        rocks.push({ position: [d.x, d.s * 0.3, d.z], rotation: [j(1) * 3, j(2) * 3, j(3) * 3], scale: [d.s, d.s * 0.65, d.s * (0.8 + j(4) * 0.4)] })
      } else {
        const color = j(1) < 0.5 ? '#4a8a3c' : '#3e7d36'
        bushes.push({ position: [d.x, d.s * 0.55, d.z], rotation: [0, j(2) * 3, 0], scale: [d.s, d.s * 0.8, d.s], color })
        bushes.push({ position: [d.x + d.s * 0.6, d.s * 0.4, d.z + d.s * 0.2], scale: [d.s * 0.65, d.s * 0.55, d.s * 0.65], color })
      }
    }
    return { blades, blooms, rocks, bushes }
  }, [decor])
  return (
    <>
      <Instanced items={sets.blades} geometry={GEO.blade} material={MAT.tinted} shadow={false} />
      <Instanced items={sets.blooms} geometry={GEO.bloom} material={MAT.tinted} shadow={false} />
      <Instanced items={sets.rocks} geometry={GEO.rock} material={MAT.rock} />
      <Instanced items={sets.bushes} geometry={GEO.crown} material={MAT.foliage} />
    </>
  )
}

// ---------- Bangunan ----------

/** Grid jendela di keempat sisi kotak w x d setinggi h (koordinat lokal bangunan), sisi depan +z diberi pintu. */
function windowGrid(w: number, d: number, h: number, floorHeight: number, size: [number, number], skipDoor: number): InstanceItem[] {
  const items: InstanceItem[] = []
  const floors = Math.max(1, Math.floor((h - 0.6) / floorHeight))
  const sides: { len: number; at: (u: number, y: number) => [number, number, number]; ry: number; front?: boolean }[] = [
    { len: w, at: (u, y) => [u, y, d / 2 + 0.02], ry: 0, front: true },
    { len: w, at: (u, y) => [-u, y, -d / 2 - 0.02], ry: Math.PI },
    { len: d, at: (u, y) => [w / 2 + 0.02, y, -u], ry: Math.PI / 2 },
    { len: d, at: (u, y) => [-w / 2 - 0.02, y, u], ry: -Math.PI / 2 },
  ]
  for (const side of sides) {
    const cols = Math.max(1, Math.floor(side.len / (size[0] * 2)))
    for (let f = 0; f < floors; f++) {
      const y = floorHeight * (f + 0.55)
      for (let c = 0; c < cols; c++) {
        const u = (c - (cols - 1) / 2) * (side.len / cols)
        if (side.front && f === 0 && Math.abs(u) < skipDoor) continue
        items.push({ position: side.at(u, y), rotation: [0, side.ry, 0], scale: [size[0], size[1], 1] })
      }
    }
  }
  return items
}

function House({ p }: { p: Prop }) {
  const w = p.w ?? 4.4
  const d = p.d ?? 4
  const h = p.h ?? 3.2
  const windows = useMemo(() => windowGrid(w, d, h, 3, [0.8, 0.75], 1.2), [w, d, h])
  // Prisma segitiga: silinder 3 sisi dengan satu sudut menghadap +x lokal, lalu diputar sehingga sudut itu di atas.
  const rise = d * 0.24
  const span = (d / 2 + 0.35) / 0.866
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[w, h, d]} />
        <meshStandardMaterial color={p.color ?? '#eee'} />
      </mesh>
      {/* Pondasi dan atap pelana (silinder 3 sisi yang dibaringkan). */}
      <mesh position={[0, 0.15, 0]}>
        <boxGeometry args={[w + 0.2, 0.3, d + 0.2]} />
        <meshStandardMaterial color="#9e9e9e" />
      </mesh>
      <mesh position={[0, h + rise * 0.5, 0]} rotation={[0, 0, Math.PI / 2]} scale={[rise, 1, span]} castShadow>
        <cylinderGeometry args={[1, 1, w + 0.6, 3, 1, false, Math.PI / 2]} />
        <meshStandardMaterial color={p.roof ?? '#a0522d'} flatShading />
      </mesh>
      <mesh position={[w * 0.28, h + d * 0.35, -d * 0.15]} castShadow>
        <boxGeometry args={[0.45, 1.2, 0.45]} />
        <meshStandardMaterial color="#8d6e63" />
      </mesh>
      {/* Pintu dengan teras kecil di sisi depan (+z lokal), menghadap zona. */}
      <mesh position={[0, 1, d / 2 + 0.02]}>
        <planeGeometry args={[0.95, 2]} />
        <meshStandardMaterial color="#5d4037" />
      </mesh>
      <mesh position={[0, 0.1, d / 2 + 0.6]} receiveShadow>
        <boxGeometry args={[1.8, 0.2, 1.1]} />
        <meshStandardMaterial color="#a1887f" />
      </mesh>
      <mesh position={[0, 2.35, d / 2 + 0.5]} rotation={[0.25, 0, 0]} castShadow>
        <boxGeometry args={[2, 0.08, 1.1]} />
        <meshStandardMaterial color={p.roof ?? '#a0522d'} />
      </mesh>
      <Instanced items={windows} geometry={GEO.plane} material={MAT.windowGlass} shadow={false} />
    </group>
  )
}

function Building({ p }: { p: Prop }) {
  const w = p.w ?? 12
  const d = p.d ?? 7
  const h = p.h ?? 6.5
  const factory = p.kind === 'factory'
  const windows = useMemo(() => windowGrid(w, d, h, factory ? h : 3.1, factory ? [1.6, 0.6] : [1.1, 1.2], factory ? 2.4 : 1.8), [w, d, h, factory])
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[w, h, d]} />
        <meshStandardMaterial color={p.color ?? '#eee'} />
      </mesh>
      {/* Atap datar dengan tembok pembatas. */}
      <mesh position={[0, h + 0.2, 0]} castShadow>
        <boxGeometry args={[w + 0.3, 0.4, d + 0.3]} />
        <meshStandardMaterial color={p.roof ?? '#666'} />
      </mesh>
      {factory ? (
        <>
          {[-0.3, 0.05].map((t) => (
            <mesh key={t} position={[w * t, h + 3, -d * 0.2]} castShadow>
              <cylinderGeometry args={[0.55, 0.75, 6, 10]} />
              <meshStandardMaterial color="#8d6e63" />
            </mesh>
          ))}
          <mesh position={[0, 2, d / 2 + 0.03]}>
            <planeGeometry args={[4, 4]} />
            <meshStandardMaterial color="#78909c" />
          </mesh>
          <mesh position={[w * 0.35, h + 0.9, d * 0.15]} castShadow>
            <boxGeometry args={[2, 1.4, 1.6]} />
            <primitive object={MAT.metal} attach="material" />
          </mesh>
        </>
      ) : (
        <>
          {/* Pintu kaca dan kanopi pintu masuk. */}
          <mesh position={[0, 1.25, d / 2 + 0.03]}>
            <planeGeometry args={[2.6, 2.5]} />
            <primitive object={MAT.windowGlass} attach="material" />
          </mesh>
          <mesh position={[0, 2.8, d / 2 + 0.9]} castShadow>
            <boxGeometry args={[3.6, 0.2, 1.8]} />
            <meshStandardMaterial color={p.roof ?? '#666'} />
          </mesh>
          <mesh position={[w / 2 - 0.8, h + 2.2, d / 2 - 0.8]}>
            <cylinderGeometry args={[0.05, 0.05, 4, 6]} />
            <primitive object={MAT.frame} attach="material" />
          </mesh>
          <mesh position={[w / 2 - 0.25, h + 3.8, d / 2 - 0.8]}>
            <boxGeometry args={[1, 0.6, 0.03]} />
            <meshStandardMaterial color="#d32f2f" />
          </mesh>
          <mesh position={[w / 2 - 0.25, h + 3.35, d / 2 - 0.8]}>
            <boxGeometry args={[1, 0.3, 0.03]} />
            <meshStandardMaterial color="#fafafa" />
          </mesh>
        </>
      )}
      <Instanced items={windows} geometry={GEO.plane} material={MAT.windowGlass} shadow={false} />
    </group>
  )
}

/** Menara kaca: badan kaca berwarna dengan garis lantai putih, lobi, dan mesin di atap. */
function Office({ p }: { p: Prop }) {
  const w = p.w ?? 7.5
  const d = p.d ?? 7.5
  const h = p.h ?? 16
  const bands = useMemo(() => {
    const items: InstanceItem[] = []
    for (let y = 3.2; y < h - 0.5; y += 3.2) items.push({ position: [0, y, 0], scale: [w + 0.12, 0.28, d + 0.12] })
    // Rusuk vertikal di sudut.
    for (const sx of [-1, 1]) for (const sz of [-1, 1]) items.push({ position: [(sx * w) / 2, h / 2, (sz * d) / 2], scale: [0.3, h, 0.3] })
    return items
  }, [w, d, h])
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[w, h, d]} />
        <meshStandardMaterial color={p.color ?? '#5d8fb8'} roughness={0.15} metalness={0.55} emissive="#1c3346" emissiveIntensity={0.3} />
      </mesh>
      <Instanced items={bands} geometry={GEO.box} material={MAT.frame} />
      <mesh position={[0, 1.6, d / 2 + 0.9]} castShadow receiveShadow>
        <boxGeometry args={[w * 0.7, 3.2, 1.8]} />
        <meshStandardMaterial color="#cfd8dc" />
      </mesh>
      <mesh position={[0, 1.3, d / 2 + 1.82]}>
        <planeGeometry args={[2.4, 2.4]} />
        <primitive object={MAT.carGlass} attach="material" />
      </mesh>
      <mesh position={[w * 0.15, h + 0.9, -d * 0.1]} castShadow>
        <boxGeometry args={[w * 0.45, 1.8, d * 0.4]} />
        <primitive object={MAT.metal} attach="material" />
      </mesh>
      <mesh position={[-w * 0.25, h + 2.5, d * 0.2]}>
        <cylinderGeometry args={[0.06, 0.06, 5, 6]} />
        <primitive object={MAT.frame} attach="material" />
      </mesh>
    </group>
  )
}

function Stall({ p }: { p: Prop }) {
  const w = p.w ?? 2.4
  const d = p.d ?? 1.8
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      {[-1, 1].flatMap((sx) =>
        [-1, 1].map((sz) => (
          <mesh key={`${sx}${sz}`} position={[(sx * w) / 2.2, 1.1, (sz * d) / 2.2]} castShadow>
            <cylinderGeometry args={[0.05, 0.05, 2.2, 5]} />
            <primitive object={MAT.wood} attach="material" />
          </mesh>
        )),
      )}
      <mesh position={[0, 2.25, 0]} rotation={[-0.12, 0, 0]} castShadow>
        <boxGeometry args={[w + 0.3, 0.1, d + 0.4]} />
        <meshStandardMaterial color={p.color ?? '#d84315'} />
      </mesh>
      <mesh position={[0, 0.8, d * 0.25]} castShadow receiveShadow>
        <boxGeometry args={[w * 0.9, 0.15, d * 0.4]} />
        <meshStandardMaterial color="#a1887f" />
      </mesh>
      {/* Dagangan di meja. */}
      {[-0.3, 0, 0.3].map((t, i) => (
        <mesh key={t} position={[w * t, 0.98, d * 0.25]}>
          <boxGeometry args={[0.4, 0.22, 0.35]} />
          <meshStandardMaterial color={['#ff8f00', '#7cb342', '#e53935'][i]} />
        </mesh>
      ))}
    </group>
  )
}

function Car({ p }: { p: Prop }) {
  const w = p.w ?? 1.8
  const d = p.d ?? 3.8
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      <mesh position={[0, 0.6, 0]} castShadow>
        <boxGeometry args={[w, 0.65, d]} />
        <meshStandardMaterial color={p.color ?? '#c62828'} roughness={0.35} metalness={0.3} />
      </mesh>
      <mesh position={[0, 1.15, -d * 0.05]} castShadow>
        <boxGeometry args={[w * 0.86, 0.5, d * 0.5]} />
        <primitive object={MAT.carGlass} attach="material" />
      </mesh>
      {[-1, 1].flatMap((sx) =>
        [-1, 1].map((sz) => (
          <mesh key={`${sx}${sz}`} position={[(sx * w) / 2, 0.34, sz * d * 0.32]} rotation={[0, 0, Math.PI / 2]}>
            <primitive object={GEO.wheel} attach="geometry" />
            <primitive object={MAT.tire} attach="material" />
          </mesh>
        )),
      )}
    </group>
  )
}

function SmallProps({ props }: { props: Prop[] }) {
  return (
    <>
      {props.map((p, i) => {
        if (p.kind === 'bale') {
          return (
            <mesh key={i} position={[p.x, 0.5, p.z]} rotation={[0, jitter(p.x, p.z, 4) * Math.PI, Math.PI / 2]} castShadow receiveShadow>
              <cylinderGeometry args={[0.5, 0.5, 1.1, 12]} />
              <meshStandardMaterial color="#d9b65b" />
            </mesh>
          )
        }
        if (p.kind === 'bench') {
          return (
            <group key={i} position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
              <mesh position={[0, 0.45, 0.05]} castShadow>
                <boxGeometry args={[1.7, 0.08, 0.45]} />
                <primitive object={MAT.wood} attach="material" />
              </mesh>
              <mesh position={[0, 0.75, -0.18]} rotation={[-0.15, 0, 0]} castShadow>
                <boxGeometry args={[1.7, 0.35, 0.06]} />
                <primitive object={MAT.wood} attach="material" />
              </mesh>
              {[-0.7, 0.7].map((x) => (
                <mesh key={x} position={[x, 0.22, 0]}>
                  <boxGeometry args={[0.08, 0.45, 0.5]} />
                  <primitive object={MAT.metal} attach="material" />
                </mesh>
              ))}
            </group>
          )
        }
        return (
          <group key={i} position={[p.x, 0, p.z]}>
            <mesh position={[0, 1.4, 0]} castShadow>
              <cylinderGeometry args={[0.06, 0.08, 2.8, 6]} />
              <meshStandardMaterial color="#37474f" />
            </mesh>
            <mesh position={[0, 2.9, 0]}>
              <sphereGeometry args={[0.22, 10, 8]} />
              <meshStandardMaterial color="#fff3c4" emissive="#ffd54f" emissiveIntensity={0.8} />
            </mesh>
          </group>
        )
      })}
    </>
  )
}

// ---------- Bidang datar: lapangan, jalan, parkir, air ----------

function flatMaterial(kind: string, color?: string) {
  return <meshStandardMaterial color={color ?? AREA_COLOR[kind] ?? '#999'} roughness={1} polygonOffset polygonOffsetFactor={-1} />
}

function Water({ pts }: { pts: Point[] }) {
  const material = useRef<MeshStandardMaterial>(null)
  // Kilau air berdenyut pelan.
  useFrame(({ clock }) => {
    if (material.current) material.current.emissiveIntensity = 0.18 + Math.sin(clock.elapsedTime * 1.3) * 0.08
  })
  const cx = pts.reduce((s, p) => s + p[0], 0) / pts.length
  const cz = pts.reduce((s, p) => s + p[1], 0) / pts.length
  const shore = pts.map(([x, z]) => [cx + (x - cx) * 1.15, cz + (z - cz) * 1.15] as Point)
  return (
    <>
      <PolyArea pts={shore} y={AREA_Y.shore}>
        {flatMaterial('shore')}
      </PolyArea>
      <PolyArea pts={pts} y={AREA_Y.water}>
        <meshStandardMaterial ref={material} color={AREA_COLOR.water} emissive="#7fd3ff" roughness={0.15} metalness={0.2} transparent opacity={0.92} polygonOffset polygonOffsetFactor={-2} />
      </PolyArea>
    </>
  )
}

function Parking({ area }: { area: Extract<Area, { shape: 'rect' }> }) {
  const cols = area.cols ?? 5
  const lines = useMemo(() => {
    const items: InstanceItem[] = []
    for (const row of [-1, 1]) {
      for (let c = 0; c <= cols; c++) {
        // Grup induk dibaringkan (-90 derajat di sumbu x): y lokal = -z dunia, z lokal = ke atas.
        items.push({ position: [(c - cols / 2) * (area.w / cols), -row * area.d * 0.3, 0.005], scale: [0.1, area.d * 0.38, 1] })
      }
    }
    return items
  }, [area, cols])
  return (
    <group position={[area.x, AREA_Y.parking, area.z]} rotation={[0, area.rot, 0]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[area.w, area.d]} />
        {flatMaterial('parking')}
      </mesh>
      <group rotation={[-Math.PI / 2, 0, 0]}>
        <Instanced items={lines} geometry={GEO.plane} material={MAT.frame} shadow={false} />
      </group>
    </group>
  )
}

function AreaMesh({ area, colors }: { area: Area; colors: Record<string, string> }) {
  const y = AREA_Y[area.kind] ?? 0.01
  if (area.shape === 'circle') {
    return (
      <mesh position={[area.x, y, area.z]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <circleGeometry args={[area.r, 48]} />
        {flatMaterial(area.kind, colors[area.kind])}
      </mesh>
    )
  }
  if (area.shape === 'rect') {
    if (area.kind === 'parking') return <Parking area={area} />
    return (
      <mesh position={[area.x, y, area.z]} rotation={[-Math.PI / 2, 0, area.rot]} receiveShadow>
        <planeGeometry args={[area.w, area.d]} />
        {flatMaterial(area.kind)}
      </mesh>
    )
  }
  if (area.shape === 'segment') {
    const [ax, az] = area.a
    const [bx, bz] = area.b
    const len = Math.hypot(bx - ax, bz - az)
    const position: [number, number, number] = [(ax + bx) / 2, 0, (az + bz) / 2]
    const rotation: [number, number, number] = [-Math.PI / 2, 0, -Math.atan2(bz - az, bx - ax)]
    return (
      <group position={position}>
        <mesh position={[0, AREA_Y.pathEdge, 0]} rotation={rotation} receiveShadow>
          <planeGeometry args={[len, area.width + 0.5]} />
          {flatMaterial('pathEdge', colors.pathEdge)}
        </mesh>
        <mesh position={[0, y, 0]} rotation={rotation} receiveShadow>
          <planeGeometry args={[len, area.width]} />
          {flatMaterial(area.kind, colors[area.kind])}
        </mesh>
      </group>
    )
  }
  if (area.kind === 'water') return <Water pts={area.pts} />
  return (
    <PolyArea pts={area.pts} y={y}>
      {flatMaterial(area.kind)}
    </PolyArea>
  )
}

function PolyArea({ pts, y, children }: { pts: Point[]; y: number; children: ReactNode }) {
  // ShapeGeometry digambar di bidang XY lalu dibaringkan; z dibalik supaya cocok dengan koordinat map.
  const shape = useMemo(() => new Shape(pts.map(([x, z]) => new Vector2(x, -z))), [pts])
  return (
    <mesh position={[0, y, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <shapeGeometry args={[shape]} />
      {children}
    </mesh>
  )
}

function ZoneSigns({ world }: { world: World }) {
  // Hanya saat dunia ditonton: label Html berada di atas kanvas, jadi akan menembus layar awal dan laporan.
  const phase = useSimulation((s) => s.phase)
  if (phase !== 'world') return null
  return (
    <>
      {Object.entries(world.zones).map(([id, zone]) => (
        <Html key={id} position={[zone.center[0], 0.2, zone.center[1] - zone.radius - 0.6]} center zIndexRange={[5, 0]}>
          <div className="zone-sign">{zone.label}</div>
        </Html>
      ))}
    </>
  )
}

/** Dunia dari denah AI: pulau, bidang tanah, benda, dan hiasan; rintangan navigasinya dimuat terpisah oleh lib/navigation. */
export function ProceduralMap() {
  const world = useWorld()
  const groups = useMemo(() => {
    const by = (kinds: Prop['kind'][]) => (world?.props ?? []).filter((p) => kinds.includes(p.kind))
    return {
      palms: by(['palm']),
      trees: by(['tree']),
      houses: by(['house']),
      buildings: by(['building', 'factory']),
      offices: by(['office']),
      stalls: by(['stall']),
      cars: by(['car']),
      small: by(['bale', 'lamp', 'bench']),
      landmarks: by(['landmark']),
      furniture: (world?.props ?? []).filter((p) => FURNITURE_KINDS.has(p.kind)),
    }
  }, [world])
  // Warna bidang di dalam ruangan mengikuti palet (dari foto bila ada): karpet zona = aksen, jalur = lantai lebih gelap.
  const colors = useMemo(() => {
    if (!world || world.environment !== 'indoor') return {}
    const floor = new Color(groundColor(world))
    const accent = new Color(world.palette?.accent ?? '#7e6bb5')
    return {
      rug: `#${accent.clone().lerp(floor, 0.45).getHexString()}`,
      walkway: `#${floor.clone().offsetHSL(0, 0, -0.07).getHexString()}`,
      pathEdge: `#${floor.clone().offsetHSL(0, 0, -0.12).getHexString()}`,
    } as Record<string, string>
  }, [world])
  if (!world) return null
  const indoor = world.environment === 'indoor'
  const accent = world.palette?.accent ?? '#5c6bc0'
  return (
    <group>
      <Island world={world} corner={indoor ? 0.6 : 6} />
      {indoor && (
        <RoomWalls
          w={world.walk.halfWidth * 2 + 6}
          d={world.walk.halfDepth * 2 + 6}
          color={world.palette?.wall ?? '#ece6da'}
          items={world.wall_items ?? []}
          accent={accent}
          style={world.walls}
        />
      )}
      {world.areas.map((area, i) => (
        <AreaMesh key={i} area={area} colors={colors} />
      ))}
      {groups.landmarks.map((p, i) => (
        <Landmark key={i} p={p} palette={world.palette ?? {}} />
      ))}
      {groups.furniture.map((p, i) => (
        <Furniture key={i} p={p} accent={accent} />
      ))}
      <Palms palms={groups.palms} />
      <Trees trees={groups.trees} />
      <DecorLayer decor={world.decor ?? []} />
      {groups.houses.map((p, i) => (
        <House key={i} p={p} />
      ))}
      {groups.buildings.map((p, i) => (
        <Building key={i} p={p} />
      ))}
      {groups.offices.map((p, i) => (
        <Office key={i} p={p} />
      ))}
      {groups.stalls.map((p, i) => (
        <Stall key={i} p={p} />
      ))}
      {groups.cars.map((p, i) => (
        <Car key={i} p={p} />
      ))}
      <SmallProps props={groups.small} />
      <ZoneSigns world={world} />
    </group>
  )
}
