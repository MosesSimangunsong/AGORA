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

/** Dinding ruangan: utara dan barat tinggi berjendela, selatan dan timur rendah supaya kamera bisa melihat ke dalam. */
export function RoomWalls({ w, d, color }: { w: number; d: number; color: string }) {
  const tall = 4.6
  const low = 1.1
  const t = 0.4
  const trim = useMemo(() => `#${new Color(color).offsetHSL(0, 0, -0.18).getHexString()}`, [color])
  const windows = (len: number) => Array.from({ length: Math.floor(len / 6) }, (_, i) => (i - (Math.floor(len / 6) - 1) / 2) * 6)
  return (
    <group>
      <Box size={[w + t, tall, t]} position={[0, tall / 2, -d / 2]} color={color} />
      <Box size={[t, tall, d + t]} position={[-w / 2, tall / 2, 0]} color={color} />
      <Box size={[w + t, low, t]} position={[0, low / 2, d / 2]} color={color} />
      <Box size={[t, low, d + t]} position={[w / 2, low / 2, 0]} color={color} />
      {/* Plint dan jendela di sisi dalam dinding tinggi. */}
      <Box size={[w, 0.25, 0.05]} position={[0, 0.12, -d / 2 + t / 2 + 0.03]} color={trim} cast={false} />
      <Box size={[0.05, 0.25, d]} position={[-w / 2 + t / 2 + 0.03, 0.12, 0]} color={trim} cast={false} />
      {windows(w).map((x) => (
        <Box key={`n${x}`} size={[3.6, 1.9, 0.05]} position={[x, 2.6, -d / 2 + t / 2 + 0.03]} color="#bfe3f7" emissive="#8cc8ec" cast={false} />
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
          <Box size={[w * 0.4, 0.06, 0.5]} position={[0, 0.42, d / 2 + 0.45]} color={DARK_WOOD} />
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

export const FURNITURE_KINDS = new Set(['desk', 'chairs', 'sofa', 'shelf', 'server', 'bed', 'meeting_table', 'counter', 'planter', 'pillar'])

export function Furniture({ p, accent }: { p: Prop; accent: string }) {
  return (
    <group position={[p.x, 0, p.z]} rotation={[0, p.rot ?? 0, 0]}>
      <FurnitureBody p={p} accent={accent} />
    </group>
  )
}
