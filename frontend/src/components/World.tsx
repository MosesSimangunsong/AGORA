import { useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import type { Mesh } from 'three'
import { useSimulation } from '../store'
import { useMapError, useNav } from '../lib/navigation'
import { MAP_THEME } from '../lib/mapTheme'
import { SPEEDS, advanceSimClock } from '../lib/simClock'
import { Persona } from './Persona'
import { MapModel } from './MapModel'
import { Lighting } from './Lighting'
import { CameraRig } from './CameraRig'
import { SavePlaceButton } from './SavePlaceButton'
import { ProfilePanel } from './ProfilePanel'

// Hanya mode dev: membuka kamera dan kontrol ke window.__agora supaya tes bisa memperbesar ke satu karakter.
function DevCameraHook() {
  const camera = useThree((s) => s.camera)
  const controls = useThree((s) => s.controls)
  const scene = useThree((s) => s.scene)
  useEffect(() => {
    if (import.meta.env.DEV && window.__agora) window.__agora.three = { camera, controls, scene }
  }, [camera, controls, scene])
  return null
}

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

// Memajukan jam simulasi sekali per frame, sebelum Persona dan CharacterModel membacanya.
function SimClockTicker() {
  useFrame((_, delta) => advanceSimClock(delta), -100)
  return null
}

function SpeedControl() {
  const speed = useSimulation((s) => s.speed)
  const setSpeed = useSimulation((s) => s.setSpeed)
  return (
    <div className="speed" role="group" aria-label="Kecepatan simulasi">
      <span>Kecepatan</span>
      {SPEEDS.map((value) => (
        <button key={value} type="button" aria-pressed={speed === value} className={speed === value ? 'on' : ''} onClick={() => setSpeed(value)}>
          {value}x
        </button>
      ))}
    </div>
  )
}

function Hud() {
  const { scenario, round, maxRounds, status, error, stances, seed, announcement, llm, issues, setting, placeName } = useSimulation()
  const counts = useMemo(() => {
    const c = { setuju: 0, netral: 0, menolak: 0 }
    for (const s of Object.values(stances)) c[s]++
    return c
  }, [stances])
  const total = Object.keys(stances).length
  const mapError = useMapError()

  return (
    <div className="hud">
      <div className="scenario">{scenario}</div>
      {setting && (
        <div className="note">
          Tempat: {placeName ?? MAP_THEME.label} ({MAP_THEME.procedural ? 'map dibangun dari denah' : 'map bawaan'})
        </div>
      )}
      {setting && <SavePlaceButton />}
      <div>{round > 0 ? `Ronde ${round} dari ${maxRounds}` : status}</div>
      {round > 0 && status && <div className="note">{status}</div>}
      {llm === 'mock' && <div className="error">Mode tiruan: keputusan agen bukan dari AI sungguhan</div>}
      {issues > 0 && <div className="error">{issues} keputusan AI gagal atau ditolak</div>}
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
      <SpeedControl />
      {announcement && <div className="announcement">{announcement.text}</div>}
      <div className="note">Simulasi sintetis{seed !== null ? ` · seed ${seed}` : ''}</div>
      {error && <div className="error">{error}</div>}
      {mapError && (
        <div className="error" role="alert">
          {mapError}
        </div>
      )}
    </div>
  )
}

export function World() {
  const { phase, personas } = useSimulation()

  return (
    <div className="world">
      <Canvas shadows camera={{ position: [60, 52, 60], fov: 45, far: 600 }} onPointerMissed={() => useSimulation.getState().select(null)}>
        <SimClockTicker />
        <Lighting />
        <MapModel />
        <AnnouncementZone />
        {personas.map((p) => (
          <Persona key={p.id} persona={p} />
        ))}
        {/* US-07: kamera god mode ala strategi: geser bebas ke seluruh map, dibatasi agar tidak keluar map atau ke bawah tanah */}
        {import.meta.env.DEV && <DevCameraHook />}
        <CameraRig />
      </Canvas>
      {phase === 'world' && <Hud />}
      {phase === 'world' && <ProfilePanel />}
    </div>
  )
}
