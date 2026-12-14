import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { Html } from '@react-three/drei'
import {
  BoxGeometry,
  Color,
  CylinderGeometry,
  DoubleSide,
  IcosahedronGeometry,
  MeshStandardMaterial,
  Object3D,
  Shape,
  Vector2,
  type BufferGeometry,
  type EulerOrder,
  type InstancedMesh,
  type Material,
} from 'three'
import { MAP_THEME } from '../lib/mapTheme'
import { reportMapError } from '../lib/navigation'
import { useSimulation } from '../store'

// Map prosedural: dunia dibangun dari denah AI yang sudah divalidasi backend (backend/app/world.py).
// Bentuknya sengaja sederhana (low-poly dari bentuk dasar Three.js), tanpa file .glb. Letak benda dan
// rintangannya berasal dari JSON yang sama dengan navigasi, jadi agen tidak menembus benda yang terlihat.

type Point = [number, number]

interface Prop {
  kind: 'palm' | 'tree' | 'house' | 'building' | 'factory' | 'stall' | 'bale' | 'lamp'
  x: number
  z: number
  r?: number
  h?: number
  w?: number
  d?: number
  rot?: number
  color?: string
  roof?: string
}

type Area =
  | { kind: string; shape: 'circle'; x: number; z: number; r: number }
  | { kind: string; shape: 'rect'; x: number; z: number; w: number; d: number; rot: number }
  | { kind: string; shape: 'poly'; pts: Point[] }
  | { kind: string; shape: 'segment'; a: Point; b: Point; width: number }

interface World {
  name: string
  ground: 'grass' | 'dirt' | 'sand' | 'paved'
  walk: { halfWidth: number; halfDepth: number }
  zones: Record<string, { center: Point; radius: number; label: string; kind: string }>
  areas: Area[]
  props: Prop[]
}

const GROUND_COLOR = { grass: '#7fae5a', dirt: '#a8865c', sand: '#d9c48f', paved: '#b9b4a8' }
const AREA_COLOR: Record<string, string> = {
  plantation: '#8f9c52',
  field: '#c9b26a',
  clearing: '#93bd6c',
  plaza: '#cfc6b4',
  path: '#c4a77d',
  water: '#4f9fd8',
}
// Urutan tumpuk bidang datar (di atas tanah) supaya tidak berkedip (z-fighting).
const AREA_Y: Record<string, number> = { plantation: 0.01, field: 0.012, clearing: 0.014, path: 0.018, plaza: 0.022, water: 0.03 }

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

interface InstanceItem {
  position: [number, number, number]
  rotation?: [number, number, number]
  /** Urutan rotasi; daun sawit memakai 'YXZ' (miring dulu, lalu diputar ke arahnya). */
  order?: EulerOrder
  scale?: [number, number, number]
  color?: string
}

/** Satu InstancedMesh dari daftar transformasi; dipakai untuk benda yang jumlahnya ratusan (sawit, pohon). */
function Instanced({ items, geometry, material, shadow = true }: {
  items: InstanceItem[]
  geometry: BufferGeometry
  material: Material
  shadow?: boolean
}) {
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

/** Pseudo-acak deterministik per benda (dari posisinya), supaya bentuk tidak berubah tiap render. */
function jitter(x: number, z: number, salt: number): number {
  const s = Math.sin(x * 12.9898 + z * 78.233 + salt * 37.719) * 43758.5453
  return s - Math.floor(s)
}

function Palms({ palms }: { palms: Prop[] }) {
  const { trunks, leaves } = useMemo(() => {
    const trunks: InstanceItem[] = []
    const leaves: InstanceItem[] = []
    for (const p of palms) {
      const h = p.h ?? 6
      trunks.push({ position: [p.x, h / 2, p.z], scale: [1, h, 1] })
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
  const geo = useMemo(
    () => ({
      trunk: new CylinderGeometry(0.16, 0.24, 1, 7),
      leaf: new BoxGeometry(0.55, 0.05, 2.6),
    }),
    [],
  )
  const mat = useMemo(() => ({ trunk: new MeshStandardMaterial({ color: '#7a5a3c', roughness: 0.95 }), leaf: new MeshStandardMaterial({ color: '#ffffff', roughness: 0.8, side: DoubleSide }) }), [])
  return (
    <>
      <Instanced items={trunks} geometry={geo.trunk} material={mat.trunk} />
      <Instanced items={leaves} geometry={geo.leaf} material={mat.leaf} />
    </>
  )
}

function Trees({ trees }: { trees: Prop[] }) {
  const { trunks, crowns } = useMemo(() => {
    const trunks: InstanceItem[] = []
    const crowns: InstanceItem[] = []
    for (const t of trees) {
      const r = t.r ?? 1
      const h = 1.4 + r
      trunks.push({ position: [t.x, h / 2, t.z], scale: [r, h, r] })
      const size = 1.4 * r + 0.4
      crowns.push({
        position: [t.x, h + size * 0.55, t.z],
        rotation: [0, jitter(t.x, t.z, 1) * Math.PI, 0],
        scale: [size, size * (0.9 + jitter(t.x, t.z, 2) * 0.3), size],
        color: ['#4c8a3f', '#5b9a45', '#3f7a38'][Math.floor(jitter(t.x, t.z, 3) * 3)],
      })
    }
    return { trunks, crowns }
  }, [trees])
  const geo = useMemo(() => ({ trunk: new CylinderGeometry(0.14, 0.2, 1, 6), crown: new IcosahedronGeometry(1, 0) }), [])
  const mat = useMemo(() => ({ trunk: new MeshStandardMaterial({ color: '#6d4c35' }), crown: new MeshStandardMaterial({ color: '#ffffff', flatShading: true }) }), [])
  return (
    <>
      <Instanced items={trunks} geometry={geo.trunk} material={mat.trunk} />
      <Instanced items={crowns} geometry={geo.crown} material={mat.crown} />
    </>
  )
}

function Building({ p }: { p: Prop }) {
  const w = p.w ?? 4
  const d = p.d ?? 4
  const h = p.h ?? 3
  const house = p.kind === 'house'
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[w, h, d]} />
        <meshStandardMaterial color={p.color ?? '#eee'} />
      </mesh>
      {house ? (
        // Atap pelana: prisma segitiga dari silinder 3 sisi yang dibaringkan.
        <mesh position={[0, h + 0.9, 0]} rotation={[0, 0, Math.PI / 2]} scale={[1, 1, 1]} castShadow>
          <cylinderGeometry args={[1.45, 1.45, w + 0.5, 3, 1]} />
          <meshStandardMaterial color={p.roof ?? '#a0522d'} flatShading />
        </mesh>
      ) : (
        <mesh position={[0, h + 0.15, 0]} castShadow>
          <boxGeometry args={[w + 0.4, 0.3, d + 0.4]} />
          <meshStandardMaterial color={p.roof ?? '#666'} />
        </mesh>
      )}
      {/* Pintu dan jendela di sisi depan (+z lokal), menghadap zona. */}
      <mesh position={[0, 1, d / 2 + 0.01]}>
        <planeGeometry args={[house ? 1 : 2.2, 2]} />
        <meshStandardMaterial color="#5d4037" />
      </mesh>
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * w * 0.3, house ? 1.7 : h * 0.6, d / 2 + 0.01]}>
          <planeGeometry args={[house ? 0.8 : 1.6, house ? 0.7 : 1]} />
          <meshStandardMaterial color="#9fd3f0" emissive="#284b63" emissiveIntensity={0.2} />
        </mesh>
      ))}
      {p.kind === 'factory' && (
        <mesh position={[w * 0.32, h + 2.5, -d * 0.2]} castShadow>
          <cylinderGeometry args={[0.6, 0.8, 5, 10]} />
          <meshStandardMaterial color="#8d6e63" />
        </mesh>
      )}
    </group>
  )
}

function Stall({ p }: { p: Prop }) {
  const w = p.w ?? 2.4
  const d = p.d ?? 1.8
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      {[-1, 1].flatMap((sx) => [-1, 1].map((sz) => (
        <mesh key={`${sx}${sz}`} position={[(sx * w) / 2.2, 1.1, (sz * d) / 2.2]} castShadow>
          <cylinderGeometry args={[0.05, 0.05, 2.2, 5]} />
          <meshStandardMaterial color="#6d4c41" />
        </mesh>
      )))}
      <mesh position={[0, 2.25, 0]} rotation={[-0.12, 0, 0]} castShadow>
        <boxGeometry args={[w + 0.3, 0.1, d + 0.4]} />
        <meshStandardMaterial color={p.color ?? '#d84315'} />
      </mesh>
      <mesh position={[0, 0.8, d * 0.25]} castShadow receiveShadow>
        <boxGeometry args={[w * 0.9, 0.15, d * 0.4]} />
        <meshStandardMaterial color="#a1887f" />
      </mesh>
    </group>
  )
}

function SmallProps({ props }: { props: Prop[] }) {
  return (
    <>
      {props.map((p, i) =>
        p.kind === 'bale' ? (
          <mesh key={i} position={[p.x, 0.5, p.z]} rotation={[0, jitter(p.x, p.z, 4) * Math.PI, Math.PI / 2]} castShadow receiveShadow>
            <cylinderGeometry args={[0.5, 0.5, 1.1, 12]} />
            <meshStandardMaterial color="#d9b65b" />
          </mesh>
        ) : (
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
        ),
      )}
    </>
  )
}

function AreaMesh({ area }: { area: Area }) {
  const y = AREA_Y[area.kind] ?? 0.01
  const color = AREA_COLOR[area.kind] ?? '#999'
  const material = (
    <meshStandardMaterial
      color={color}
      roughness={area.kind === 'water' ? 0.25 : 1}
      metalness={area.kind === 'water' ? 0.1 : 0}
      transparent={area.kind === 'water'}
      opacity={area.kind === 'water' ? 0.9 : 1}
      polygonOffset
      polygonOffsetFactor={-1}
    />
  )
  if (area.shape === 'circle') {
    return (
      <mesh position={[area.x, y, area.z]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <circleGeometry args={[area.r, 40]} />
        {material}
      </mesh>
    )
  }
  if (area.shape === 'rect') {
    return (
      <mesh position={[area.x, y, area.z]} rotation={[-Math.PI / 2, 0, area.rot]} receiveShadow>
        <planeGeometry args={[area.w, area.d]} />
        {material}
      </mesh>
    )
  }
  if (area.shape === 'segment') {
    const [ax, az] = area.a
    const [bx, bz] = area.b
    const len = Math.hypot(bx - ax, bz - az)
    return (
      <mesh position={[(ax + bx) / 2, y, (az + bz) / 2]} rotation={[-Math.PI / 2, 0, -Math.atan2(bz - az, bx - ax)]} receiveShadow>
        <planeGeometry args={[len, area.width]} />
        {material}
      </mesh>
    )
  }
  return <PolyArea pts={area.pts} y={y}>{material}</PolyArea>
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

/** Dunia dari denah AI: pulau, bidang tanah, dan benda; rintangan navigasinya dimuat terpisah oleh lib/navigation. */
export function ProceduralMap() {
  const world = useWorld()
  const groups = useMemo(() => {
    const by = (kinds: Prop['kind'][]) => (world?.props ?? []).filter((p) => kinds.includes(p.kind))
    return { palms: by(['palm']), trees: by(['tree']), buildings: by(['house', 'building', 'factory']), stalls: by(['stall']), small: by(['bale', 'lamp']) }
  }, [world])
  if (!world) return null
  const w = world.walk.halfWidth * 2 + 6
  const d = world.walk.halfDepth * 2 + 6
  return (
    <group>
      {/* Pulau: tanah berlapis dengan sisi tanah liat, mengikuti gaya map desa. */}
      {/* Puncak balok sedikit di bawah permukaan tanah supaya keduanya tidak berkedip (z-fighting). */}
      <mesh position={[0, -1.56, 0]} receiveShadow>
        <boxGeometry args={[w, 3, d]} />
        <meshStandardMaterial color="#8a5a3b" />
      </mesh>
      <mesh position={[0, 0, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[w, d]} />
        <meshStandardMaterial color={GROUND_COLOR[world.ground] ?? GROUND_COLOR.grass} roughness={1} />
      </mesh>
      {world.areas.map((area, i) => (
        <AreaMesh key={i} area={area} />
      ))}
      <Palms palms={groups.palms} />
      <Trees trees={groups.trees} />
      {groups.buildings.map((p, i) => (
        <Building key={i} p={p} />
      ))}
      {groups.stalls.map((p, i) => (
        <Stall key={i} p={p} />
      ))}
      <SmallProps props={groups.small} />
      <ZoneSigns world={world} />
    </group>
  )
}
