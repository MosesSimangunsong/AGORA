import { useMemo, useRef } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import { OrbitControls, Sky } from '@react-three/drei'
import type { Mesh } from 'three'
import { useSimulation } from '../store'
import { useNav } from '../lib/navigation'
import { Persona } from './Persona'
import { MapModel } from './MapModel'

// Sorotan zona saat ada pengumuman (event ANNOUNCEMENT dari engine).
function AnnouncementZone() {
  const announcement = useSimulation((s) => s.announcement)
  const nav = useNav()
  const ring = useRef<Mesh>(null)
  useFrame((state) => {
    if (ring.current) ring.current.scale.setScalar(1 + 0.06 * Math.sin(state.clock.elapsedTime * 4))
  })
  const zone = announcement?.zone ? nav?.zones[announcement.zone] : undefined
  if (!zone) return null
  return (
    <group position={[zone.center[0], 0.15, zone.center[1]]}>
      <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[zone.radius - 0.35, zone.radius, 48]} />
        <meshBasicMaterial color="#ffd24a" transparent opacity={0.95} depthWrite={false} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]}>
        <circleGeometry args={[zone.radius, 48]} />
        <meshBasicMaterial color="#ffd24a" transparent opacity={0.18} depthWrite={false} />
      </mesh>
    </group>
  )
}

const DISTRIBUTION = [
  { key: 'setuju', label: 'Setuju', color: '#2e9e5b' },
  { key: 'netral', label: 'Netral', color: '#8a8f98' },
  { key: 'menolak', label: 'Menolak', color: '#d64545' },
] as const

function Hud() {
  const { scenario, round, maxRounds, status, error, stances, seed, announcement } = useSimulation()
  const counts = useMemo(() => {
    const c = { setuju: 0, netral: 0, menolak: 0 }
    for (const s of Object.values(stances)) c[s]++
    return c
  }, [stances])
  const total = Object.keys(stances).length

  return (
    <div className="hud">
      <div className="scenario">{scenario}</div>
      <div>{round > 0 ? `Ronde ${round} dari ${maxRounds}` : status}</div>
      {total > 0 && (
        <>
          <div className="dist-bar" role="img" aria-label={DISTRIBUTION.map((d) => `${d.label} ${counts[d.key]}`).join(', ')}>
            {DISTRIBUTION.map((d) => (
              <span key={d.key} style={{ width: `${(counts[d.key] / total) * 100}%`, background: d.color }} />
            ))}
          </div>
          <ul className="dist-legend">
            {DISTRIBUTION.map((d) => (
              <li key={d.key}>
                <i style={{ background: d.color }} />
                {d.label} {counts[d.key]}
              </li>
            ))}
          </ul>
        </>
      )}
      {announcement && <div className="announcement">{announcement.text}</div>}
      <div className="note">Simulasi sintetis{seed !== null ? ` · seed ${seed}` : ''}</div>
      {error && <div className="error">{error}</div>}
    </div>
  )
}

export function World() {
  const { phase, personas } = useSimulation()

  return (
    <div className="world">
      <Canvas shadows camera={{ position: [60, 52, 60], fov: 45, far: 600 }}>
        <Sky sunPosition={[40, 60, 30]} />
        <ambientLight intensity={0.7} />
        {/* Map berukuran sekitar 100 x 90, jadi kotak bayangan matahari dilebarkan menutupi seluruh pulau */}
        <directionalLight
          position={[40, 70, 30]}
          intensity={1.8}
          castShadow
          shadow-mapSize={[2048, 2048]}
          shadow-camera-left={-65}
          shadow-camera-right={65}
          shadow-camera-top={65}
          shadow-camera-bottom={-65}
          shadow-camera-near={1}
          shadow-camera-far={220}
          shadow-bias={-0.0004}
        />
        <MapModel />
        <AnnouncementZone />
        {personas.map((p) => (
          <Persona key={p.id} persona={p} />
        ))}
        {/* US-07: kamera god mode, dibatasi agar tidak masuk ke bawah tanah */}
        <OrbitControls maxPolarAngle={Math.PI / 2.2} minDistance={5} maxDistance={130} />
      </Canvas>
      {phase === 'world' && <Hud />}
    </div>
  )
}
