import { Suspense, useEffect, useRef, useState } from 'react'
import { useFrame } from '@react-three/fiber'
import { Html } from '@react-three/drei'
import type { Group } from 'three'
import { useSimulation, type Interaction } from '../store'
import type { Persona as PersonaType, Stance } from '../types'
import { crowd, type AnimName, type AnimState } from '../lib/crowd'
import { dialogueDuration } from '../lib/director'
import { useNav } from '../lib/navigation'
import { CharacterModel } from './CharacterModel'
import { characterUrl, characterUrlFor, unitFor, useModelAvailable } from './models'

const stanceColor: Record<Stance, string> = {
  setuju: '#2e9e5b',
  menolak: '#d64545',
  netral: '#8a8f98',
}

const stanceIcon: Record<Stance, string> = { setuju: '+', netral: '=', menolak: '-' }

// Parameter gerak. Satuan dunia = meter (karakter setinggi 1,8).
const ACCEL = 1.4 // m/s^2 saat mulai berjalan
const DECEL = 2.2 // m/s^2 saat berhenti
const TURN_RATE = 3.6 // rad/s, laju putar badan maksimum
const PERSONAL_SPACE = 0.9 // jarak minimal antar orang saat berpapasan
const APPROACH_TIMEOUT = 40 // detik; jika lawan bicara tak kunjung tiba, percakapan tetap dimulai
const MEET_RANGE = 2.2 // jarak antar dua orang yang dianggap sudah bertemu
const THINK_SECONDS = 2.6

type Point = [number, number]

interface Brain {
  placed: boolean
  yaw: number
  speed: number
  home: Point // titik asal di zona agen; jalan santai tetap di sekitarnya
  path: Point[]
  idleFor: number
  interactionId: number
  phase: 'none' | 'approach' | 'engaged'
  phaseStart: number
  thinkUntil: number
  thinkRequested: boolean
  pace: number // variasi kecepatan pribadi (0,9 sampai 1,1)
}

const wrapAngle = (a: number) => Math.atan2(Math.sin(a), Math.cos(a))

// Cadangan jika file model belum ada: kapsul sederhana.
function FallbackBody({ color }: { color: string }) {
  return (
    <mesh position={[0, 0.9, 0]} castShadow>
      <capsuleGeometry args={[0.35, 1, 8, 16]} />
      <meshStandardMaterial color={color} />
    </mesh>
  )
}

export function Persona({ persona }: { persona: PersonaType }) {
  const line = useSimulation((s) => s.lastLine[persona.id])
  const stance: Stance = useSimulation((s) => s.stances[persona.id]) ?? 'netral'
  const thinkTick = useSimulation((s) => s.thinkTick[persona.id] ?? 0)
  const modelUrl = persona.model ? characterUrl(persona.model) : characterUrlFor(persona.id)
  const hasModel = useModelAvailable(modelUrl)
  const nav = useNav()

  const group = useRef<Group>(null)
  const anim = useRef<AnimState>({ name: 'idle', speed: 0, turning: false })
  const designSpeed = useRef(1.2)
  const brain = useRef<Brain>({
    placed: false,
    yaw: 0,
    speed: 0,
    home: [0, 0],
    path: [],
    idleFor: 0,
    interactionId: 0,
    phase: 'none',
    phaseStart: 0,
    thinkUntil: 0,
    thinkRequested: false,
    pace: 0.9 + 0.2 * unitFor(persona.id, 'laju'),
  })

  // Gelembung tampil selama kalimat diucapkan, lalu hilang.
  const [expiredAt, setExpiredAt] = useState(0) // waktu `at` dari kalimat yang gelembungnya sudah hilang
  useEffect(() => {
    if (!line) return
    const timer = setTimeout(() => setExpiredAt(line.at), (dialogueDuration(line.text) + 1.5) * 1000)
    return () => clearTimeout(timer)
  }, [line])
  const bubbleVisible = !!line && expiredAt !== line.at

  // Event STANCE_CHANGE dari engine untuk agen ini -> berpikir sejenak.
  useEffect(() => {
    if (thinkTick > 0) brain.current.thinkRequested = true
  }, [thinkTick])

  useEffect(() => {
    const id = persona.id
    return () => {
      crowd.delete(id)
    }
  }, [persona.id])

  useFrame((state, delta) => {
    const g = group.current
    if (!g || !nav) return
    const dt = Math.min(delta, 0.1)
    const time = state.clock.elapsedTime
    const b = brain.current
    const store = useSimulation.getState()

    if (!b.placed) {
      const [x, z] = nav.zonePoint(persona.zone)
      b.home = [x, z]
      g.position.set(x, 0, z)
      b.yaw = Math.atan2(-x, -z) + (unitFor(persona.id, 'arah') - 0.5) * 2 // awalnya menghadap ke tengah map
      b.idleFor = 0.3 + unitFor(persona.id, 'mulai') * 2.5
      b.placed = true
    }

    // ---- 1. Perintah interaksi dari sutradara (berasal dari event 'chat' asli)
    let inter: Interaction | undefined = store.interaction[persona.id]
    if (inter && inter.id !== b.interactionId) {
      b.interactionId = inter.id
      b.phaseStart = time
      b.path = []
      if (inter.stand) {
        b.phase = 'approach'
        b.path = nav.findPath(g.position.x, g.position.z, inter.stand[0], inter.stand[1])
      } else {
        b.phase = 'engaged'
        if (inter.role === 'speak' && inter.text) store.showLine(persona.id, inter.text)
      }
    }
    if (!inter && b.phase !== 'none') b.phase = 'none'

    if (inter && b.phase === 'approach' && inter.stand) {
      const left = Math.hypot(inter.stand[0] - g.position.x, inter.stand[1] - g.position.z)
      // Percakapan baru dimulai setelah lawan bicara juga dekat; yang tiba lebih dulu menunggu di tempat.
      const partner = inter.partnerId ? crowd.get(inter.partnerId) : undefined
      const partnerNear = !partner || Math.hypot(partner.x - g.position.x, partner.z - g.position.z) < MEET_RANGE
      if ((left < 0.4 && partnerNear) || time - b.phaseStart > APPROACH_TIMEOUT) {
        b.phase = 'engaged'
        if (inter.role === 'speak' && inter.text) store.showLine(persona.id, inter.text)
        b.phaseStart = time
        b.path = []
      } else if (b.path.length === 0 && left >= 0.4) {
        b.path = nav.findPath(g.position.x, g.position.z, inter.stand[0], inter.stand[1])
        if (b.path.length === 0) {
          b.phase = 'engaged'
          b.phaseStart = time
          if (inter.role === 'speak' && inter.text) store.showLine(persona.id, inter.text)
        }
      }
    }
    if (inter && b.phase === 'engaged' && time - b.phaseStart > inter.duration) {
      store.clearInteraction(persona.id, inter.id)
      b.interactionId = 0
      b.phase = 'none'
      b.idleFor = 1 + unitFor(persona.id, String(inter.id)) * 1.5
      inter = undefined
    }
    const interacting = !!inter && b.phase !== 'none'

    // ---- 2. Jalan santai (dekoratif): tidak pernah memunculkan gelembung atau mengubah sikap
    if (!interacting && b.path.length === 0) {
      b.idleFor -= dt
      if (b.idleFor <= 0) {
        const roll = Math.random()
        let goal: Point
        if (roll < 0.85) goal = nav.randomPointNear(b.home[0], b.home[1], 6) // di sekitar zona asal
        else goal = nav.zonePoint(['center', 'north', 'south', 'east', 'west'][Math.floor(Math.random() * 5)])
        b.path = nav.findPath(g.position.x, g.position.z, goal[0], goal[1])
        b.idleFor = 2 + Math.random() * 5 // jeda setelah tiba di tujuan berikutnya
        if (b.path.length === 0) b.idleFor = 1
      }
    }

    // ---- 3. Arah dan kecepatan menuju titik jalur berikutnya
    let steerYaw: number | null = null
    let wantSpeed = 0
    if (b.path.length > 0) {
      const [wx, wz] = b.path[0]
      const dx = wx - g.position.x
      const dz = wz - g.position.z
      const dist = Math.hypot(dx, dz)
      const isLast = b.path.length === 1
      if (dist < (isLast ? 0.12 : 0.35)) {
        b.path.shift()
      } else {
        steerYaw = Math.atan2(dx, dz)
        let remaining = dist
        for (let i = 1; i < b.path.length; i++) {
          remaining += Math.hypot(b.path[i][0] - b.path[i - 1][0], b.path[i][1] - b.path[i - 1][1])
        }
        const vmax = designSpeed.current * b.pace
        const err = Math.abs(wrapAngle(steerYaw - b.yaw))
        // Badan harus cukup searah dulu; belokan tajam membuat orang melambat lalu berputar.
        const align = err > 1.1 ? 0 : Math.cos(err)
        const brake = Math.max(0.25, Math.sqrt(2 * DECEL * remaining))
        wantSpeed = Math.min(vmax * align, brake)
      }
    }

    // ---- 4. Putar badan: ke arah jalan, atau menghadap lawan bicara saat bercakap
    let faceYaw = steerYaw
    if (faceYaw === null && interacting && inter?.partnerId) {
      const partner = crowd.get(inter.partnerId)
      if (partner) faceYaw = Math.atan2(partner.x - g.position.x, partner.z - g.position.z)
    }
    let turning = false
    if (faceYaw !== null) {
      const err = wrapAngle(faceYaw - b.yaw)
      const maxStep = TURN_RATE * dt
      b.yaw += Math.max(-maxStep, Math.min(maxStep, err * Math.min(1, dt * 7)))
      turning = Math.abs(err) > 0.45 && b.speed < 0.3
    }

    // ---- 5. Kecepatan halus (percepatan dan perlambatan), lalu melangkah searah badan
    const dv = wantSpeed - b.speed
    b.speed += Math.max(-DECEL * dt, Math.min(ACCEL * dt, dv))
    if (b.speed > 0.01) {
      const nx = g.position.x + Math.sin(b.yaw) * b.speed * dt
      const nz = g.position.z + Math.cos(b.yaw) * b.speed * dt
      if (nav.isBlocked(nx, nz)) {
        b.speed = 0
        b.path = [] // tersangkut: cari jalan ulang
      } else {
        g.position.x = nx
        g.position.z = nz
      }
    }

    // ---- 6. Menghindari orang lain agar tidak saling menembus
    let sx = 0
    let sz = 0
    for (const [id, other] of crowd) {
      if (id === persona.id) continue
      const ox = g.position.x - other.x
      const oz = g.position.z - other.z
      const d2 = ox * ox + oz * oz
      if (d2 > 1e-4 && d2 < PERSONAL_SPACE * PERSONAL_SPACE) {
        const d = Math.sqrt(d2)
        const push = ((PERSONAL_SPACE - d) / PERSONAL_SPACE) * 1.2 * dt
        sx += (ox / d) * push
        sz += (oz / d) * push
      }
    }
    if ((sx !== 0 || sz !== 0) && !nav.isBlocked(g.position.x + sx, g.position.z + sz)) {
      g.position.x += sx
      g.position.z += sz
    }
    g.rotation.y = b.yaw

    // ---- 7. Pilih animasi
    if (b.thinkRequested) {
      b.thinkUntil = time + THINK_SECONDS
      b.thinkRequested = false
    }
    const was = anim.current.name
    let name: AnimName
    if (b.speed > (was === 'walk' ? 0.08 : 0.25) || turning) name = 'walk'
    else if (interacting && b.phase === 'engaged' && inter) name = inter.role === 'speak' ? 'talk' : 'listen'
    else if (time < b.thinkUntil) name = 'think'
    else name = 'idle'
    anim.current.name = name
    crowd.set(persona.id, { x: g.position.x, z: g.position.z, yaw: b.yaw, speed: b.speed, anim: name })
    anim.current.speed = b.speed
    anim.current.turning = turning && b.speed < 0.3
  })

  return (
    <group ref={group}>
      {hasModel ? (
        // Suspense sendiri agar pemuatan GLB tidak menangguhkan seluruh scene (dan melepas label Html).
        <Suspense fallback={<FallbackBody color="#c9b79c" />}>
          <CharacterModel agentId={persona.id} url={modelUrl} anim={anim} designSpeed={designSpeed} />
        </Suspense>
      ) : (
        <FallbackBody color={line ? stanceColor[stance] : '#c9b79c'} />
      )}
      {/* Cincin sikap di kaki: terbaca sekilas tanpa mengubah warna baju */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, 0]}>
        <ringGeometry args={[0.5, 0.68, 32]} />
        <meshBasicMaterial color={stanceColor[stance]} transparent opacity={0.9} depthWrite={false} />
      </mesh>
      <Html position={[0, 2.4, 0]} center distanceFactor={12}>
        <div className="persona-label">
          {line && bubbleVisible && <div className="bubble" style={{ borderColor: stanceColor[stance] }}>{line.text}</div>}
          <div className="name">
            <span className="stance-icon" style={{ background: stanceColor[stance] }}>{stanceIcon[stance]}</span>
            {persona.name} · {persona.role}
          </div>
        </div>
      </Html>
    </group>
  )
}
