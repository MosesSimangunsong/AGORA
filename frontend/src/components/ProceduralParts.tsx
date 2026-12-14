import { useMemo, useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { Color, type Mesh, type MeshStandardMaterial } from 'three'

// Bagian map prosedural yang bukan alam: landmark di pusat zona tengah, dinding ruangan, dan perabot
// ruangan dalam. Semua dari geometri dasar; ukuran dan letak sama dengan rintangan di backend/app/world.py.

export interface Prop {
  kind: string
  type?: string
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

export interface Palette {
  ground?: string
  wall?: string
  accent?: string
}

const WOOD = '#8d6e63'
const DARK_WOOD = '#5d4037'
const STONE = '#bdb6a8'
const METAL = '#455a64'
const WOOD_LIGHT = '#c8a679'
const SOFT = '#f1e7d6' // bantal sofa
// Lampu pohon natal: [sudut, tinggi, jarak dari batang, warna].
const XMAS_LIGHTS: [number, number, number, string][] = Array.from({ length: 18 }, (_, i) => {
  const y = 0.45 + (i % 6) * 0.3
  return [i * 2.4, y, Math.max(0.12, 0.62 - (y - 0.45) * 0.33), ['#ff1744', '#00e676', '#2979ff', '#ffea00'][i % 4]]
})

function Box({ size, position, color, rotation, emissive, cast = true }: {
  size: [number, number, number]
  position: [number, number, number]
  color: string
  rotation?: [number, number, number]
  emissive?: string
  cast?: boolean
}) {
  return (
    <mesh position={position} rotation={rotation} castShadow={cast} receiveShadow>
      <boxGeometry args={size} />
      <meshStandardMaterial color={color} emissive={emissive ?? '#000000'} emissiveIntensity={emissive ? 0.6 : 0} />
    </mesh>
  )
}

function Cyl({ args, position, color, rotation, flat }: {
  args: [number, number, number, number?]
  position: [number, number, number]
  color: string
  rotation?: [number, number, number]
  flat?: boolean
}) {
  return (
    <mesh position={position} rotation={rotation} castShadow receiveShadow>
      <cylinderGeometry args={[args[0], args[1], args[2], args[3] ?? 12]} />
      <meshStandardMaterial color={color} flatShading={flat} />
    </mesh>
  )
}

// ---------- Landmark ----------

function Fountain() {
  const water = useRef<MeshStandardMaterial>(null)
  const spout = useRef<Mesh>(null)
  useFrame(({ clock }) => {
    const t = clock.elapsedTime
    if (water.current) water.current.emissiveIntensity = 0.25 + Math.sin(t * 2) * 0.1
    if (spout.current) spout.current.scale.y = 1 + Math.sin(t * 6) * 0.08
  })
  return (
    <>
      <Cyl args={[1.9, 2.0, 0.55, 24]} position={[0, 0.27, 0]} color={STONE} />
      <mesh position={[0, 0.5, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[1.7, 24]} />
        <meshStandardMaterial ref={water} color="#4fa3e0" emissive="#9fdcff" transparent opacity={0.9} />
      </mesh>
      <Cyl args={[0.25, 0.35, 1.5]} position={[0, 1.2, 0]} color={STONE} />
      <Cyl args={[0.8, 0.4, 0.25, 16]} position={[0, 1.95, 0]} color={STONE} />
      <mesh ref={spout} position={[0, 2.5, 0]}>
        <coneGeometry args={[0.35, 1, 10, 1, true]} />
        <meshStandardMaterial color="#cdefff" transparent opacity={0.55} emissive="#cdefff" emissiveIntensity={0.4} />
      </mesh>
    </>
  )
}

function LandmarkBody({ type, accent }: { type: string; accent: string }) {
  switch (type) {
    case 'monument':
      return (
        <>
          <Box size={[2.4, 0.4, 2.4]} position={[0, 0.2, 0]} color={STONE} />
          <Box size={[1.7, 0.4, 1.7]} position={[0, 0.6, 0]} color={STONE} />
          <Cyl args={[0.25, 0.6, 6.5, 4]} position={[0, 4.05, 0]} rotation={[0, Math.PI / 4, 0]} color="#eeeae0" flat />
          <mesh position={[0, 7.6, 0]} castShadow>
            <octahedronGeometry args={[0.45]} />
            <meshStandardMaterial color="#f4c542" metalness={0.7} roughness={0.25} emissive="#7a5a00" emissiveIntensity={0.3} />
          </mesh>
        </>
      )
    case 'statue':
      return (
        <>
          <Box size={[1.6, 1.6, 1.6]} position={[0, 0.8, 0]} color={STONE} />
          <Cyl args={[0.32, 0.4, 1.5, 10]} position={[0, 2.35, 0]} color="#8c6a3f" />
          <mesh position={[0, 3.35, 0]} castShadow>
            <sphereGeometry args={[0.28, 12, 10]} />
            <meshStandardMaterial color="#8c6a3f" metalness={0.5} roughness={0.4} />
          </mesh>
          <Cyl args={[0.09, 0.09, 1.1, 6]} position={[0.42, 3.15, 0]} rotation={[0, 0, -0.5]} color="#8c6a3f" />
        </>
      )
    case 'fountain':
      return <Fountain />
    case 'flagpole':
      return (
        <>
          <Cyl args={[0.8, 0.9, 0.35, 16]} position={[0, 0.17, 0]} color={STONE} />
          <Cyl args={[0.05, 0.07, 8, 8]} position={[0, 4.2, 0]} color="#eceff1" />
          <Box size={[1.6, 0.5, 0.03]} position={[0.82, 7.65, 0]} color="#d32f2f" />
          <Box size={[1.6, 0.5, 0.03]} position={[0.82, 7.15, 0]} color="#fafafa" />
        </>
      )
    case 'banyan':
      return (
        <>
          <Cyl args={[0.7, 1.0, 3.6, 9]} position={[0, 1.8, 0]} color="#5b4331" flat />
          {[
            [0, 5.2, 0, 3.4],
            [2.2, 4.6, 0.8, 2.4],
            [-2.1, 4.7, -0.6, 2.5],
            [0.4, 4.5, 2.3, 2.3],
            [-0.6, 4.6, -2.2, 2.3],
          ].map(([x, y, z, r], i) => (
            <mesh key={i} position={[x, y, z]} castShadow>
              <icosahedronGeometry args={[r, 1]} />
              <meshStandardMaterial color={i % 2 ? '#2f6b34' : '#3a7a3c'} flatShading />
            </mesh>
          ))}
          {/* Akar gantung khas beringin. */}
          {Array.from({ length: 10 }, (_, i) => {
            const a = (i / 10) * Math.PI * 2
            return <Cyl key={i} args={[0.04, 0.04, 3.2, 4]} position={[Math.cos(a) * 2.4, 2.2, Math.sin(a) * 2.4]} color="#6d5847" />
          })}
        </>
      )
    case 'gazebo':
      return (
        <>
          <Cyl args={[2.1, 2.2, 0.35, 8]} position={[0, 0.17, 0]} color={STONE} flat />
          {Array.from({ length: 6 }, (_, i) => {
            const a = (i / 6) * Math.PI * 2
            return <Cyl key={i} args={[0.12, 0.12, 2.6, 8]} position={[Math.cos(a) * 1.75, 1.6, Math.sin(a) * 1.75]} color={DARK_WOOD} />
          })}
          <mesh position={[0, 3.55, 0]} castShadow>
            <coneGeometry args={[2.8, 1.8, 8]} />
            <meshStandardMaterial color="#7b3f2a" flatShading />
          </mesh>
          <mesh position={[0, 4.7, 0]} castShadow>
            <coneGeometry args={[0.9, 1, 8]} />
            <meshStandardMaterial color="#7b3f2a" flatShading />
          </mesh>
        </>
      )
    case 'clocktower':
      return (
        <>
          <Box size={[2.4, 0.5, 2.4]} position={[0, 0.25, 0]} color={STONE} />
          <Box size={[1.9, 8, 1.9]} position={[0, 4.5, 0]} color="#e8dcc4" />
          {[0, Math.PI / 2, Math.PI, -Math.PI / 2].map((a) => (
            <group key={a} rotation={[0, a, 0]}>
              <mesh position={[0, 7.4, 0.97]}>
                <circleGeometry args={[0.65, 24]} />
                <meshStandardMaterial color="#fffdf5" emissive="#fff3c4" emissiveIntensity={0.3} />
              </mesh>
              <Box size={[0.06, 0.5, 0.02]} position={[0, 7.6, 0.99]} color="#222" cast={false} />
              <Box size={[0.4, 0.06, 0.02]} position={[0.17, 7.4, 0.99]} color="#222" cast={false} />
            </group>
          ))}
          <mesh position={[0, 9.4, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
            <coneGeometry args={[1.6, 1.8, 4]} />
            <meshStandardMaterial color="#8d3b2c" flatShading />
          </mesh>
        </>
      )
    case 'stage':
      return (
        <>
          <Box size={[4.2, 0.8, 3]} position={[0, 0.4, 0]} color={DARK_WOOD} />
          <Box size={[4.2, 3, 0.15]} position={[0, 2.3, -1.45]} color={accent} />
          <Box size={[0.6, 1.1, 0.6]} position={[-1.8, 1.35, -0.9]} color="#212121" />
          <Box size={[0.6, 1.1, 0.6]} position={[1.8, 1.35, -0.9]} color="#212121" />
          <Cyl args={[0.02, 0.02, 1.4, 6]} position={[0, 1.5, 0.6]} color={METAL} />
        </>
      )
    case 'gate':
      return (
        <>
          {[-2.2, 2.2].map((x) => (
            <group key={x} position={[x, 0, 0]}>
              <Box size={[1, 4.6, 1]} position={[0, 2.3, 0]} color="#a45a3c" />
              <Box size={[1.3, 0.3, 1.3]} position={[0, 0.15, 0]} color={STONE} />
              <Box size={[1.2, 0.3, 1.2]} position={[0, 4.75, 0]} color={STONE} />
            </group>
          ))}
          <Box size={[5.6, 0.6, 1.1]} position={[0, 5.2, 0]} color="#a45a3c" />
          <mesh position={[0, 6.1, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
            <coneGeometry args={[1.4, 1.4, 4]} />
            <meshStandardMaterial color="#6d3b28" flatShading />
          </mesh>
        </>
      )
    case 'podium':
      return (
        <>
          <Cyl args={[1.3, 1.4, 0.25, 20]} position={[0, 0.12, 0]} color={accent} />
          <Cyl args={[0.32, 0.45, 1.1, 4]} position={[0, 0.8, 0]} rotation={[0, Math.PI / 4, 0]} color={DARK_WOOD} flat />
          <Box size={[0.75, 0.06, 0.55]} position={[0, 1.38, 0.02]} rotation={[-0.3, 0, 0]} color={WOOD} />
          <Cyl args={[0.015, 0.015, 0.45, 6]} position={[0, 1.6, 0.15]} rotation={[0.4, 0, 0]} color="#222" />
        </>
      )
    case 'bar':
      // Meja bar pulau kafe (backend BAR_SIZE 5,2 x 3,0): badan kayu gelap dengan lampu kaki, kasir dan etalase kue
      // di sisi depan, mesin kopi di belakang, dan lampu gantung rotan di atasnya.
      return (
        <>
          <Box size={[5.2, 1.0, 3.0]} position={[0, 0.55, 0]} color="#2b2420" />
          <Box size={[5.0, 0.06, 2.8]} position={[0, 0.06, 0]} color="#ffc94d" emissive="#ffb300" cast={false} />
          <Box size={[5.4, 0.08, 3.2]} position={[0, 1.09, 0]} color="#3b302a" />
          <Box size={[3.6, 0.1, 1.6]} position={[0, 0.98, 0]} color="#1c1714" cast={false} />
          <Box size={[1.5, 0.55, 0.7]} position={[-1.6, 1.4, 1.05]} color="#d9e8ee" emissive="#fff3d6" />
          {[-2.05, -1.75, -1.45, -1.15].map((x, i) => (
            <Box key={i} size={[0.2, 0.12, 0.2]} position={[x, 1.25, 1.05]} color={i % 2 ? '#c98b4a' : '#f3d9a4'} cast={false} />
          ))}
          <Box size={[0.5, 0.35, 0.4]} position={[0.2, 1.3, 1.1]} color="#222" />
          <Box size={[0.45, 0.04, 0.3]} position={[0.2, 1.52, 1.0]} rotation={[-0.5, 0, 0]} color="#4fc3f7" emissive="#29b6f6" cast={false} />
          <Box size={[1.1, 0.6, 0.55]} position={[1.4, 1.43, -0.9]} color="#c0c4c8" />
          <Box size={[0.9, 0.1, 0.4]} position={[1.4, 1.2, -0.6]} color="#2a2a2a" cast={false} />
          <Cyl args={[0.18, 0.15, 0.5, 10]} position={[-0.6, 1.38, -1.0]} color="#7b5a3c" />
          <Cyl args={[0.22, 0.18, 0.45, 12]} position={[0.9, 1.36, 0.9]} color={accent} />
          {[-1.6, 0, 1.6].map((x) => (
            <group key={x} position={[x, 0, 0]}>
              <Cyl args={[0.01, 0.01, 1.4, 4]} position={[0, 3.6, 0]} color="#333" />
              <Cyl args={[0.32, 0.22, 0.5, 10]} position={[0, 2.7, 0]} color="#d9a25b" />
              <mesh position={[0, 2.45, 0]}>
                <sphereGeometry args={[0.12, 10, 8]} />
                <meshStandardMaterial color="#fff2c4" emissive="#ffcf70" emissiveIntensity={1.2} />
              </mesh>
            </group>
          ))}
        </>
      )
    default:
      return null
  }
}

export function Landmark({ p, palette }: { p: Prop; palette: Palette }) {
  return (
    <group position={[p.x, 0, p.z]}>
      <LandmarkBody type={p.type ?? ''} accent={palette.accent ?? '#c62828'} />
    </group>
  )
}

// ---------- Ruangan ----------

// Benda dinding dari foto (backend WALL_ITEMS): lebar di dinding utara dan bentuknya (koordinat lokal, depan = +z).
const WALL_ITEM_WIDTH: Record<string, number> = { whiteboard: 6, bulletin: 3.2, screen: 4.6, clock: 1.2, flag: 1.6, painting: 2.2, logo: 5, ac: 2.2 }

function WallItem({ item, accent }: { item: string; accent: string }) {
  switch (item) {
    case 'whiteboard':
      return (
        <>
          <Box size={[6, 2.3, 0.08]} position={[0, 2.3, 0]} color="#cfd8dc" cast={false} />
          <Box size={[5.7, 2.0, 0.04]} position={[0, 2.3, 0.05]} color="#fbfbfb" cast={false} />
          <Box size={[5.4, 0.1, 0.25]} position={[0, 1.15, 0.12]} color="#90a4ae" cast={false} />
          {[[-1.6, 2.7, 1.8], [-1.2, 2.3, 1.2], [1.2, 2.6, 1.6]].map(([x, y, len], i) => (
            <Box key={i} size={[len, 0.06, 0.01]} position={[x, y, 0.08]} color={i === 2 ? '#d32f2f' : '#1565c0'} cast={false} />
          ))}
        </>
      )
    case 'bulletin':
      return (
        <>
          <Box size={[3.2, 2, 0.08]} position={[0, 2.4, 0]} color="#8d6e63" cast={false} />
          <Box size={[3, 1.8, 0.04]} position={[0, 2.4, 0.05]} color="#d7a86e" cast={false} />
          {[[-1, 2.8, '#fff59d'], [-0.2, 2.6, '#f8bbd0'], [0.8, 2.85, '#ffffff'], [-0.7, 2.0, '#b3e5fc'], [0.6, 2.05, '#fff59d']].map(([x, y, c], i) => (
            <Box key={i} size={[0.6, 0.55, 0.01]} position={[x as number, y as number, 0.08]} color={c as string} cast={false} />
          ))}
        </>
      )
    case 'screen':
      return (
        <>
          <Box size={[4.6, 2.7, 0.12]} position={[0, 2.6, 0]} color="#1c1c1c" cast={false} />
          <Box size={[4.4, 2.5, 0.02]} position={[0, 2.6, 0.07]} color="#1e3a5f" emissive="#2f6fb5" cast={false} />
        </>
      )
    case 'clock':
      return (
        <group position={[0, 3.6, 0.06]} rotation={[Math.PI / 2, 0, 0]}>
          <Cyl args={[0.5, 0.5, 0.08, 24]} position={[0, 0, 0]} color="#fafafa" />
          <Cyl args={[0.55, 0.55, 0.06, 24]} position={[0, -0.02, 0]} color="#37474f" />
          <Box size={[0.05, 0.02, 0.35]} position={[0, 0.06, -0.15]} color="#111" cast={false} />
          <Box size={[0.25, 0.02, 0.05]} position={[0.11, 0.06, 0]} color="#111" cast={false} />
        </group>
      )
    case 'flag':
      return (
        <>
          <Cyl args={[0.03, 0.03, 1.8, 6]} position={[-0.6, 2.9, 0.25]} rotation={[0, 0, -0.5]} color="#bdbdbd" />
          <Box size={[1.1, 0.35, 0.02]} position={[0.05, 3.55, 0.25]} color="#d32f2f" cast={false} />
          <Box size={[1.1, 0.35, 0.02]} position={[0.05, 3.2, 0.25]} color="#fafafa" cast={false} />
        </>
      )
    case 'painting':
      return (
        <>
          <Box size={[2.2, 1.6, 0.08]} position={[0, 2.6, 0]} color="#5d4037" cast={false} />
          <Box size={[1.9, 1.3, 0.02]} position={[0, 2.6, 0.05]} color="#7fb3d5" cast={false} />
          <Box size={[1.9, 0.5, 0.02]} position={[0, 2.2, 0.06]} color="#6a994e" cast={false} />
        </>
      )
    case 'logo':
      return (
        <>
          <Box size={[5, 1.2, 0.12]} position={[0, 3.6, 0]} color={accent} emissive={accent} cast={false} />
          <Box size={[3.4, 0.18, 0.02]} position={[0.5, 3.75, 0.07]} color="#ffffff" cast={false} />
          <Box size={[2.2, 0.14, 0.02]} position={[-0.1, 3.42, 0.07]} color="#ffffff" cast={false} />
          <Cyl args={[0.38, 0.38, 0.04, 20]} position={[-1.9, 3.6, 0.08]} rotation={[Math.PI / 2, 0, 0]} color="#ffffff" />
        </>
      )
    case 'ac':
      return (
        <>
          <Box size={[2.2, 0.65, 0.35]} position={[0, 3.85, 0.15]} color="#f5f5f5" />
          <Box size={[2.0, 0.06, 0.02]} position={[0, 3.6, 0.33]} color="#9e9e9e" cast={false} />
        </>
      )
    default:
      return null
  }
}

// Benda dinding diperbesar supaya terlihat di dinding ruangan sepanjang ~74 m, lalu diturunkan agar tetap di bawah 4,6 m.
const WALL_ITEM_SCALE = 1.25
const WALL_ITEM_DROP = -0.6

/** Letak benda dinding: berderet di tengah dinding utara dengan jarak 1,5 m; [pusat x, lebar] per benda. */
function wallSlots(items: string[]): [string, number, number][] {
  const widths = items.map((item) => (WALL_ITEM_WIDTH[item] ?? 2) * WALL_ITEM_SCALE)
  const total = widths.reduce((sum, width) => sum + width, 0) + 1.5 * Math.max(0, items.length - 1)
  let x = -total / 2
  return items.map((item, i) => {
    const center = x + widths[i] / 2
    x += widths[i] + 1.5
    return [item, center, widths[i]]
  })
}

/** Dinding ruangan: utara dan barat tinggi berjendela, selatan dan timur rendah supaya kamera bisa melihat ke dalam. */
/** Dinding kaca dari lantai ke langit-langit: kusen tipis, kaca bening, tiang tiap 1,6 m. Panjang di sumbu x lokal. */
function GlassWall({ len, height, frame }: { len: number; height: number; frame: string }) {
  const posts = Math.max(1, Math.round(len / 1.6))
  return (
    <group>
      <Box size={[len, 0.12, 0.25]} position={[0, 0.06, 0]} color={frame} />
      <Box size={[len, 0.15, 0.25]} position={[0, height - 0.075, 0]} color={frame} />
      <mesh position={[0, height / 2, 0]}>
        <boxGeometry args={[len, height - 0.27, 0.04]} />
        <meshStandardMaterial color="#cfe8f2" transparent opacity={0.22} roughness={0.05} metalness={0.1} depthWrite={false} />
      </mesh>
      {Array.from({ length: posts + 1 }, (_, i) => (
        <Box key={i} size={[0.06, height, 0.1]} position={[-len / 2 + (i * len) / posts, height / 2, 0]} color={frame} cast={false} />
      ))}
    </group>
  )
}

export function RoomWalls({ w, d, color, items = [], accent = '#3f5f8f', style = 'solid' }: {
  w: number
  d: number
  color: string
  items?: string[]
  accent?: string
  style?: string
}) {
  const tall = 4.6
  const low = 1.1
  const t = 0.4
  const trim = useMemo(() => `#${new Color(color).offsetHSL(0, 0, -0.18).getHexString()}`, [color])
  const slots = useMemo(() => wallSlots(items), [items])
  const windows = (len: number) => Array.from({ length: Math.floor(len / 6) }, (_, i) => (i - (Math.floor(len / 6) - 1) / 2) * 6)
  if (style === 'glass') {
    // Dinding utara dan barat dari kaca (pemandangan seperti di foto); selatan dan timur tetap rendah.
    return (
      <group>
        <group position={[0, 0, -d / 2]}>
          <GlassWall len={w} height={tall} frame={trim} />
        </group>
        <group position={[-w / 2, 0, 0]} rotation={[0, Math.PI / 2, 0]}>
          <GlassWall len={d} height={tall} frame={trim} />
        </group>
        {slots.map(([item, x]) => (
          <group key={item} position={[x, WALL_ITEM_DROP, -d / 2 + 0.15]} scale={WALL_ITEM_SCALE}>
            <WallItem item={item} accent={accent} />
          </group>
        ))}
        <Box size={[w + t, low, t]} position={[0, low / 2, d / 2]} color={color} />
        <Box size={[t, low, d + t]} position={[w / 2, low / 2, 0]} color={color} />
      </group>
    )
  }
  return (
    <group>
      <Box size={[w + t, tall, t]} position={[0, tall / 2, -d / 2]} color={color} />
      <Box size={[t, tall, d + t]} position={[-w / 2, tall / 2, 0]} color={color} />
      <Box size={[w + t, low, t]} position={[0, low / 2, d / 2]} color={color} />
      <Box size={[t, low, d + t]} position={[w / 2, low / 2, 0]} color={color} />
      {/* Plint dan jendela di sisi dalam dinding tinggi. */}
      <Box size={[w, 0.25, 0.05]} position={[0, 0.12, -d / 2 + t / 2 + 0.03]} color={trim} cast={false} />
      <Box size={[0.05, 0.25, d]} position={[-w / 2 + t / 2 + 0.03, 0.12, 0]} color={trim} cast={false} />
      {/* Jendela dinding utara dilewati di tempat benda dinding dipasang. */}
      {windows(w)
        .filter((x) => slots.every(([, cx, width]) => Math.abs(x - cx) > width / 2 + 1.8 + 0.3))
        .map((x) => (
          <Box key={`n${x}`} size={[3.6, 1.9, 0.05]} position={[x, 2.6, -d / 2 + t / 2 + 0.03]} color="#bfe3f7" emissive="#8cc8ec" cast={false} />
        ))}
      {slots.map(([item, x]) => (
        <group key={item} position={[x, WALL_ITEM_DROP, -d / 2 + t / 2 + 0.05]} scale={WALL_ITEM_SCALE}>
          <WallItem item={item} accent={accent} />
        </group>
      ))}
      {windows(d).map((z) => (
        <Box key={`w${z}`} size={[0.05, 1.9, 3.6]} position={[-w / 2 + t / 2 + 0.03, 2.6, z]} color="#bfe3f7" emissive="#8cc8ec" cast={false} />
      ))}
      {[-1, 1].flatMap((sx) =>
        [-1, 1].map((sz) => <Box key={`${sx}${sz}`} size={[0.7, sz < 0 || sx < 0 ? tall + 0.2 : low + 0.2, 0.7]} position={[(sx * w) / 2, (sz < 0 || sx < 0 ? tall + 0.2 : low + 0.2) / 2, (sz * d) / 2]} color={trim} />),
      )}
    </group>
  )
}

// ---------- Perabot ----------

function Chair({ x, z, color, ry = 0 }: { x: number; z: number; color: string; ry?: number }) {
  return (
    <group position={[x, 0, z]} rotation={[0, ry, 0]}>
      <Box size={[0.55, 0.08, 0.55]} position={[0, 0.46, 0]} color={color} />
      <Box size={[0.55, 0.55, 0.07]} position={[0, 0.76, -0.25]} color={color} />
      <Cyl args={[0.04, 0.04, 0.44, 6]} position={[0, 0.22, 0]} color={METAL} />
    </group>
  )
}

function FurnitureBody({ p, accent }: { p: Prop; accent: string }) {
  const w = p.w ?? 1
  const d = p.d ?? 1
  const h = p.h ?? 1
  const color = p.color ?? accent
  switch (p.kind) {
    case 'desk':
      return (
        <>
          <Box size={[w, 0.06, d * 0.7]} position={[0, 0.75, -d * 0.12]} color="#d7ccc8" />
          <Box size={[0.06, 0.72, d * 0.6]} position={[-w / 2 + 0.1, 0.36, -d * 0.12]} color={METAL} />
          <Box size={[0.06, 0.72, d * 0.6]} position={[w / 2 - 0.1, 0.36, -d * 0.12]} color={METAL} />
          <Box size={[0.8, 0.5, 0.05]} position={[0, 1.1, -d * 0.32]} color="#263238" />
          <Box size={[0.72, 0.42, 0.01]} position={[0, 1.1, -d * 0.29]} color="#90caf9" emissive="#42a5f5" cast={false} />
          <Chair x={0} z={d * 0.38} color={color} ry={Math.PI} />
        </>
      )
    case 'chairs':
      return (
        <>
          {[-0.75, 0, 0.75].map((x) => (
            <Chair key={x} x={x * (w / 2.2)} z={0} color={color} ry={Math.PI} />
          ))}
        </>
      )
    case 'sofa':
      return (
        <>
          <Box size={[w, 0.42, d]} position={[0, 0.25, 0]} color={color} />
          <Box size={[w, 0.6, 0.28]} position={[0, 0.65, -d / 2 + 0.14]} color={color} />
          <Box size={[0.25, 0.55, d]} position={[-w / 2 + 0.12, 0.45, 0]} color={color} />
          <Box size={[0.25, 0.55, d]} position={[w / 2 - 0.12, 0.45, 0]} color={color} />
        </>
      )
    case 'sofa_l': {
      // Sofa sudut: bagian panjang di belakang (sepanjang w), kaki L ke depan di sisi kiri (sedalam d).
      const seat = 1.0
      return (
        <>
          <Box size={[w, 0.42, seat]} position={[0, 0.25, -d / 2 + seat / 2]} color={color} />
          <Box size={[w, 0.6, 0.28]} position={[0, 0.65, -d / 2 + 0.14]} color={color} />
          <Box size={[seat, 0.42, d - seat]} position={[-w / 2 + seat / 2, 0.25, seat / 2]} color={color} />
          <Box size={[0.28, 0.6, d]} position={[-w / 2 + 0.14, 0.65, 0]} color={color} />
          <Box size={[0.25, 0.55, seat]} position={[w / 2 - 0.12, 0.45, -d / 2 + seat / 2]} color={color} />
          {[-0.9, 0.1, 1.0].map((x) => (
            <Box key={x} size={[0.55, 0.4, 0.15]} position={[x * (w / 3.2), 0.68, -d / 2 + 0.35]} rotation={[-0.25, 0, 0]} color={SOFT} cast={false} />
          ))}
        </>
      )
    }
    case 'armchair':
      return (
        <>
          <Box size={[w, 0.42, d]} position={[0, 0.25, 0]} color={color} />
          <Box size={[w, 0.55, 0.25]} position={[0, 0.65, -d / 2 + 0.12]} color={color} />
          <Box size={[0.2, 0.5, d]} position={[-w / 2 + 0.1, 0.45, 0]} color={color} />
          <Box size={[0.2, 0.5, d]} position={[w / 2 - 0.1, 0.45, 0]} color={color} />
        </>
      )
    case 'coffee_table':
      return (
        <>
          <Cyl args={[w / 2, w / 2, 0.08, 28]} position={[0, h, 0]} color="#1f1b19" />
          <Cyl args={[w / 2 - 0.05, w / 2 - 0.12, h - 0.04, 28]} position={[0, (h - 0.04) / 2, 0]} color="#2a2522" />
        </>
      )
    case 'tv':
      return (
        <>
          <Box size={[w, 0.55, d]} position={[0, 0.28, 0]} color={WOOD_LIGHT} />
          <Box size={[w * 0.92, 0.04, d * 0.8]} position={[0, 0.56, 0]} color="#2f2f2f" cast={false} />
          <Box size={[0.3, 0.15, 0.2]} position={[0, 0.65, -0.05]} color="#222" />
          <Box size={[1.4, 0.82, 0.06]} position={[0, 1.15, -0.05]} color="#111" />
          <Box size={[1.32, 0.74, 0.01]} position={[0, 1.15, -0.015]} color="#1d2733" emissive="#263f5a" cast={false} />
        </>
      )
    case 'table':
      return (
        <>
          <Cyl args={[w * 0.32, w * 0.32, 0.06, 20]} position={[0, h, 0]} color={WOOD_LIGHT} />
          <Cyl args={[0.05, 0.08, h, 8]} position={[0, h / 2, 0]} color={METAL} />
          {[0, 1, 2, 3].map((i) => (
            <Chair key={i} x={Math.sin((i * Math.PI) / 2) * 0.62} z={Math.cos((i * Math.PI) / 2) * 0.62} color={color} ry={(i * Math.PI) / 2 + Math.PI} />
          ))}
        </>
      )
    case 'bar_table':
      return (
        <>
          <Box size={[w, 0.06, d * 0.6]} position={[0, h, -d * 0.2]} color={WOOD_LIGHT} />
          <Box size={[w, h - 0.06, 0.1]} position={[0, (h - 0.06) / 2, -d * 0.45]} color={WOOD_LIGHT} />
          {Array.from({ length: Math.max(1, Math.floor(w / 0.9)) }, (_, i) => (
            <group key={i} position={[(i - (Math.max(1, Math.floor(w / 0.9)) - 1) / 2) * 0.9, 0, d * 0.3]}>
              <Cyl args={[0.2, 0.2, 0.06, 12]} position={[0, 0.72, 0]} color="#1c1c1c" />
              <Cyl args={[0.03, 0.12, 0.7, 6]} position={[0, 0.36, 0]} color={METAL} />
            </group>
          ))}
        </>
      )
    case 'bar':
      return <LandmarkBody type="bar" accent={color} />
    case 'plant':
    case 'tall_plant': {
      const tall = p.kind === 'tall_plant'
      return (
        <>
          <Cyl args={[w * 0.32, w * 0.26, 0.5, 10]} position={[0, 0.25, 0]} color="#d9cfc0" />
          <Cyl args={[0.05, 0.06, h * 0.55, 5]} position={[0, 0.5 + h * 0.27, 0]} color="#6d4c41" />
          {(tall ? [0.55, 0.78, 0.95] : [0.75]).map((f, i) => (
            <mesh key={f} position={[((i % 2) - 0.5) * 0.25, h * f, ((i % 3) - 1) * 0.2]} castShadow>
              <icosahedronGeometry args={[w * (tall ? 0.48 : 0.45) * (1 - i * 0.12), 0]} />
              <meshStandardMaterial color={i % 2 ? '#3f7d32' : '#4f9139'} flatShading />
            </mesh>
          ))}
        </>
      )
    }
    case 'xmas_tree':
      return (
        <>
          <Cyl args={[0.1, 0.12, 0.35, 6]} position={[0, 0.17, 0]} color="#5d4037" />
          {[0, 1, 2].map((i) => (
            <mesh key={i} position={[0, 0.7 + i * 0.6, 0]} castShadow>
              <coneGeometry args={[w / 2 - i * 0.17, 1.0, 9]} />
              <meshStandardMaterial color="#1f5f2e" flatShading />
            </mesh>
          ))}
          {XMAS_LIGHTS.map(([a, y, r, c], i) => (
            <mesh key={i} position={[Math.cos(a) * r, y, Math.sin(a) * r]}>
              <sphereGeometry args={[0.06, 6, 5]} />
              <meshStandardMaterial color={c} emissive={c} emissiveIntensity={1.4} />
            </mesh>
          ))}
          <mesh position={[0, h + 0.05, 0]}>
            <octahedronGeometry args={[0.14]} />
            <meshStandardMaterial color="#ffd54f" emissive="#ffb300" emissiveIntensity={1} />
          </mesh>
        </>
      )
    case 'floor_lamp':
      return (
        <>
          <Cyl args={[0.2, 0.22, 0.04, 12]} position={[0, 0.02, 0]} color="#333" />
          <Cyl args={[0.02, 0.02, h - 0.3, 6]} position={[0, (h - 0.3) / 2, 0]} color="#333" />
          <Cyl args={[0.16, 0.24, 0.3, 14]} position={[0, h - 0.15, 0]} color="#f3e6c8" />
        </>
      )
    case 'boxes':
      return (
        <>
          <Box size={[w * 0.6, 0.4, d * 0.7]} position={[-w * 0.15, 0.2, 0]} color="#b8946a" />
          <Box size={[w * 0.45, 0.3, d * 0.55]} position={[w * 0.2, 0.15, 0.05]} color="#c9a57a" />
          <Box size={[w * 0.4, 0.22, d * 0.5]} position={[-w * 0.1, 0.51, 0]} color="#d4b38a" />
        </>
      )
    case 'dispenser':
      return (
        <>
          <Box size={[w, h * 0.75, d]} position={[0, h * 0.375, 0]} color="#eceff1" />
          <Cyl args={[w * 0.32, w * 0.32, h * 0.3, 14]} position={[0, h * 0.9, 0]} color="#81d4fa" />
        </>
      )
    case 'printer':
      return (
        <>
          <Box size={[w, h * 0.8, d]} position={[0, h * 0.4, 0]} color="#cfd8dc" />
          <Box size={[w * 0.9, 0.1, d * 0.8]} position={[0, h * 0.85, -0.02]} color="#90a4ae" />
          <Box size={[0.25, 0.04, 0.12]} position={[w * 0.3, h * 0.82, d / 2 - 0.08]} color="#4fc3f7" emissive="#29b6f6" cast={false} />
        </>
      )
    case 'whiteboard':
      return (
        <>
          <Box size={[w, 1.1, 0.05]} position={[0, 1.3, 0]} color="#fafafa" />
          <Box size={[w + 0.08, 0.06, 0.08]} position={[0, 0.72, 0]} color={METAL} />
          {[-1, 1].map((sx) => (
            <Cyl key={sx} args={[0.025, 0.025, h, 6]} position={[sx * (w / 2), h / 2, 0]} color={METAL} />
          ))}
        </>
      )
    case 'rug':
      return <Box size={[w, 0.02, d]} position={[0, 0.012, 0]} color="#8d8d8d" cast={false} />
    case 'pendant_lamps':
      // Tiga lampu kerucut hitam menggantung dari langit-langit (tidak menghalangi agen).
      return (
        <>
          {[-0.55, 0, 0.55].map((x, i) => (
            <group key={x} position={[x, 0, 0]}>
              <Cyl args={[0.008, 0.008, 1.2 + i * 0.15, 4]} position={[0, 3.9 - (i * 0.15) / 2, 0]} color="#222" />
              <mesh position={[0, 3.25 - i * 0.15, 0]} castShadow>
                <coneGeometry args={[0.24, 0.42, 16, 1, true]} />
                <meshStandardMaterial color="#141414" side={2} />
              </mesh>
              <mesh position={[0, 3.08 - i * 0.15, 0]}>
                <sphereGeometry args={[0.08, 8, 6]} />
                <meshStandardMaterial color="#fff4d6" emissive="#ffd27a" emissiveIntensity={1.3} />
              </mesh>
            </group>
          ))}
        </>
      )
    case 'shelf':
      return (
        <>
          <Box size={[w, h, 0.08]} position={[0, h / 2, -d / 2 + 0.04]} color={WOOD} />
          {[0, 1].map((side) => (
            <Box key={side} size={[0.08, h, d]} position={[(side ? 1 : -1) * (w / 2 - 0.04), h / 2, 0]} color={WOOD} />
          ))}
          {[0.1, 0.65, 1.2, 1.75].map((y, row) => (
            <group key={y}>
              <Box size={[w - 0.1, 0.05, d - 0.05]} position={[0, y, 0]} color={WOOD} cast={false} />
              {/* Deret buku: tiga blok warna per rak. */}
              {[-0.3, 0, 0.3].map((t, i) => (
                <Box key={t} size={[w * 0.28, 0.38, d * 0.6]} position={[t * w, y + 0.22, 0]} color={['#c62828', '#1565c0', '#2e7d32', '#f9a825', '#6a1b9a'][(row + i) % 5]} cast={false} />
              ))}
            </group>
          ))}
        </>
      )
    case 'server':
      return (
        <>
          <Box size={[w, h, d]} position={[0, h / 2, 0]} color="#212121" />
          {[0.4, 0.8, 1.2, 1.6, 2.0].map((y) => (
            <Box key={y} size={[w * 0.7, 0.05, 0.01]} position={[0, y, d / 2 + 0.01]} color="#69f0ae" emissive="#00e676" cast={false} />
          ))}
        </>
      )
    case 'bed':
      return (
        <>
          <Box size={[w, 0.45, d]} position={[0, 0.22, 0]} color="#eceff1" />
          <Box size={[w - 0.1, 0.18, d - 0.1]} position={[0, 0.54, 0]} color="#fafafa" />
          <Box size={[w * 0.7, 0.14, 0.4]} position={[0, 0.7, -d / 2 + 0.3]} color="#ffffff" />
          <Box size={[w - 0.05, 0.08, d * 0.55]} position={[0, 0.66, d * 0.2]} color={color} />
          <Box size={[w, 0.9, 0.08]} position={[0, 0.45, -d / 2]} color={METAL} />
        </>
      )
    case 'meeting_table': {
      const seats = Math.max(2, Math.floor(w / 1.1))
      return (
        <>
          <Box size={[w, 0.08, d]} position={[0, 0.76, 0]} color={DARK_WOOD} />
          {[-1, 1].map((s) => (
            <Box key={s} size={[0.12, 0.72, d * 0.6]} position={[s * (w / 2 - 0.5), 0.36, 0]} color={DARK_WOOD} />
          ))}
          {[-1, 1].flatMap((s) =>
            Array.from({ length: seats }, (_, i) => (
              <Chair key={`${s}${i}`} x={(i - (seats - 1) / 2) * 1.1} z={s * (d / 2 + 0.35)} color={color} ry={s > 0 ? Math.PI : 0} />
            )),
          )}
        </>
      )
    }
    case 'counter':
      return (
        <>
          <Box size={[w, h - 0.06, d]} position={[0, (h - 0.06) / 2, 0]} color={color} />
          <Box size={[w + 0.1, 0.06, d + 0.1]} position={[0, h, 0]} color="#eeeeee" />
          <Box size={[0.5, 0.4, 0.4]} position={[-w * 0.3, h + 0.23, 0]} color="#37474f" />
          <Box size={[0.6, 0.35, 0.4]} position={[w * 0.25, h + 0.2, 0]} color="#b0bec5" />
          {Array.from({ length: Math.floor(w / 1.4) }, (_, i) => (
            <group key={i} position={[(i - (Math.floor(w / 1.4) - 1) / 2) * 1.4, 0, d / 2 + 0.55]}>
              <Cyl args={[0.22, 0.22, 0.08, 12]} position={[0, 0.75, 0]} color={DARK_WOOD} />
              <Cyl args={[0.04, 0.06, 0.72, 6]} position={[0, 0.36, 0]} color={METAL} />
            </group>
          ))}
        </>
      )
    case 'planter': {
      const r = p.r ?? 0.5
      return (
        <>
          <Cyl args={[r * 0.8, r * 0.6, r * 1.1, 10]} position={[0, r * 0.55, 0]} color="#e0d6c8" />
          <mesh position={[0, r * 1.5, 0]} castShadow>
            <icosahedronGeometry args={[r * 0.95, 0]} />
            <meshStandardMaterial color="#4a8a3c" flatShading />
          </mesh>
        </>
      )
    }
    case 'pillar':
      return (
        <>
          <Cyl args={[0.42, 0.42, 4.6, 12]} position={[0, 2.3, 0]} color="#eeebe4" />
          <Box size={[1, 0.3, 1]} position={[0, 0.15, 0]} color="#cfc8bc" />
        </>
      )
    default:
      return null
  }
}

// Termasuk benda denah bebas dari foto (backend ROOM_OBJECTS).
export const FURNITURE_KINDS = new Set([
  'desk', 'chairs', 'sofa', 'shelf', 'server', 'bed', 'meeting_table', 'counter', 'planter', 'pillar',
  'sofa_l', 'armchair', 'coffee_table', 'tv', 'table', 'bar_table', 'bar', 'plant', 'tall_plant', 'xmas_tree',
  'floor_lamp', 'boxes', 'dispenser', 'printer', 'whiteboard', 'rug', 'pendant_lamps',
])

export function Furniture({ p, accent }: { p: Prop; accent: string }) {
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      <FurnitureBody p={p} accent={accent} />
    </group>
  )
}
