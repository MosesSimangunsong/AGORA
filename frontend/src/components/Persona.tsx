import { Suspense, useEffect, useRef, useState } from 'react'
import { useFrame } from '@react-three/fiber'
import { Html } from '@react-three/drei'
import type { Group } from 'three'
import { useSimulation, type Interaction } from '../store'
import type { Persona as PersonaType, Stance } from '../types'
import { crowd, type AnimName, type AnimState, type DesignSpeeds } from '../lib/crowd'
import { dialogueDuration } from '../lib/director'
import { simClock } from '../lib/simClock'
import { useNav } from '../lib/navigation'
import { pickGoal, releaseGoal, visit } from '../lib/wander'
import { CharacterModel } from './CharacterModel'
import { characterUrl, characterUrlFor, unitFor, useModelAvailable } from './models'

const stanceColor: Record<Stance, string> = {
  setuju: '#2e9e5b',
  menolak: '#d64545',
  netral: '#8a8f98',
}

const stanceIcon: Record<Stance, string> = { setuju: '+', netral: '=', menolak: '-' }

// Parameter gerak. Satuan dunia = meter (karakter setinggi 1,8).
const ACCEL = 1.5 // m/s^2 saat mulai berjalan
const DECEL = 2.0 // m/s^2 saat berhenti
const YAW_ACCEL = 13 // rad/s^2, percepatan putar badan (berputar dimulai dan berhenti lembut)
const TURN_IN_PLACE = 1.35 // rad; selisih arah lebih besar dari ini: berhenti dan berputar dulu
const PERSONAL_SPACE = 0.85 // jarak minimal antar orang saat berpapasan (pegas terakhir)
const AVOID_RADIUS = 2.8 // mulai menghindar orang di depan dalam jarak ini
const APPROACH_TIMEOUT = 40 // detik; jika lawan bicara tak kunjung tiba, percakapan tetap dimulai
const MEET_RANGE = 2.2 // jarak antar dua orang yang dianggap sudah bertemu
const MAX_STEP = 0.05 // detik simulasi terbesar per langkah gerak
const THINK_SECONDS = 2.6
const GAZE_RANGE = 5 // melirik orang lain yang lewat dalam jarak ini
const LABEL_NEAR = 26 // nama tampil penuh bila kamera lebih dekat dari ini
const LABEL_FAR = 48 // nama hilang sepenuhnya bila kamera lebih jauh dari ini

type Point = [number, number]

interface Brain {
  placed: boolean
  yaw: number
  yawRate: number
  speed: number
  accel: number // percepatan halus (untuk badan condong)
  path: Point[]
  mode: 'rest' | 'go' // jalan santai: sedang berhenti atau berjalan ke tujuan
  restUntil: number
  restFace: number | null // arah hadap saat berhenti (null = bebas)
  goal: Point | null // tujuan jalan santai yang sedang dituju
  replans: number // berapa kali jalur dihitung ulang untuk tujuan ini (batas agar tidak berputar-putar)
  gait: 'walk' | 'stroll'
  tripPace: number // variasi kecepatan tiap perjalanan
  interactionId: number
  phase: 'none' | 'approach' | 'engaged'
  phaseStart: number
  thinkUntil: number
  thinkRequested: boolean
  pace: number // variasi kecepatan pribadi (0,9 sampai 1,1)
  gazeId: string | null
  gazeUntil: number
  nextGaze: number
}

const wrapAngle = (a: number) => Math.atan2(Math.sin(a), Math.cos(a))
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))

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
  const selected = useSimulation((s) => s.selectedId === persona.id)
  const [hovered, setHovered] = useState(false)
  useEffect(() => {
    document.body.style.cursor = hovered ? 'pointer' : ''
    return () => {
      document.body.style.cursor = ''
    }
  }, [hovered])
  const modelUrl = persona.model ? characterUrl(persona.model) : characterUrlFor(persona.id)
  const hasModel = useModelAvailable(modelUrl)
  const nav = useNav()

  const group = useRef<Group>(null)
  const nameTag = useRef<HTMLDivElement>(null)
  const anim = useRef<AnimState>({ name: 'idle', speed: 0, turnRate: 0, lookYaw: 0, leanRoll: 0, leanPitch: 0 })
  const designSpeed = useRef<DesignSpeeds>({ walk: 1.2, stroll: 0.7 })
  const brain = useRef<Brain>({
    placed: false,
    yaw: 0,
    yawRate: 0,
    speed: 0,
    accel: 0,
    path: [],
    mode: 'rest',
    restUntil: 0,
    restFace: null,
    goal: null,
    replans: 0,
    gait: 'stroll',
    tripPace: 1,
    interactionId: 0,
    phase: 'none',
    phaseStart: 0,
    thinkUntil: 0,
    thinkRequested: false,
    pace: 0.9 + 0.2 * unitFor(persona.id, 'laju'),
    gazeId: null,
    gazeUntil: 0,
    nextGaze: 2 + 4 * unitFor(persona.id, 'lirik'),
  })

  // Gelembung tampil selama kalimat diucapkan, lalu hilang.
  const [expiredAt, setExpiredAt] = useState(0) // waktu `at` dari kalimat yang gelembungnya sudah hilang
  useEffect(() => {
    if (!line) return
    const timer = setTimeout(() => setExpiredAt(line.at), ((dialogueDuration(line.text) + 1.5) * 1000) / simClock.speed)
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
      releaseGoal(id)
    }
  }, [persona.id])

  useFrame((state) => {
    const g = group.current
    const tag = nameTag.current
    if (!g || !tag) return
    const dist = state.camera.position.distanceTo(g.position)
    const always = useSimulation.getState().selectedId === persona.id
    const o = always ? 1 : Math.max(0, Math.min(1, (LABEL_FAR - dist) / (LABEL_FAR - LABEL_NEAR)))
    const next = o.toFixed(2)
    if (tag.dataset.o !== next) {
      tag.dataset.o = next
      tag.style.opacity = next
      tag.style.visibility = o > 0.02 ? 'visible' : 'hidden'
    }
  })

  // Satu langkah gerak sepanjang `dt` detik simulasi; `time` adalah jam simulasi pada akhir langkah.
  const simulate = (dt: number, time: number) => {
    const g = group.current
    if (!g || !nav) return
    const b = brain.current
    const store = useSimulation.getState()
    const ds = designSpeed.current

    if (!b.placed) {
      // Slot spawn unik dari map.json (map tema); map lama tanpa slot memakai titik acak di zona.
      const [x, z] = nav.spawnPoint(persona.id, persona.zone, store.personas)
      g.position.set(x, 0, z)
      b.yaw = Math.atan2(-x, -z) + (unitFor(persona.id, 'arah') - 0.5) * 2 // awalnya menghadap ke tengah map
      b.restUntil = time + 0.3 + unitFor(persona.id, 'mulai') * 3
      b.placed = true
    }
    const px = g.position.x
    const pz = g.position.z

    // ---- 1. Perintah interaksi dari sutradara (berasal dari event DISCUSSION asli)
    let inter: Interaction | undefined = store.interaction[persona.id]
    if (inter && inter.id !== b.interactionId) {
      b.interactionId = inter.id
      b.phaseStart = time
      b.path = []
      b.mode = 'rest'
      releaseGoal(persona.id)
      if (inter.stand) {
        b.phase = 'approach'
        b.gait = 'walk'
        b.tripPace = 1.15 // menuju lawan bicara: langkah mantap
        b.path = nav.smoothPath([px, pz], nav.findPath(px, pz, inter.stand[0], inter.stand[1]))
      } else {
        b.phase = 'engaged'
        if (inter.role === 'speak' && inter.text) store.showLine(persona.id, inter.text, inter.emotion)
      }
    }
    if (!inter && b.phase !== 'none') b.phase = 'none'

    if (inter && b.phase === 'approach' && inter.stand) {
      const left = Math.hypot(inter.stand[0] - px, inter.stand[1] - pz)
      // Percakapan baru dimulai setelah lawan bicara juga dekat; yang tiba lebih dulu menunggu di tempat.
      const partner = inter.partnerId ? crowd.get(inter.partnerId) : undefined
      const partnerNear = !partner || Math.hypot(partner.x - px, partner.z - pz) < MEET_RANGE
      if ((left < 0.4 && partnerNear) || time - b.phaseStart > APPROACH_TIMEOUT) {
        b.phase = 'engaged'
        if (inter.role === 'speak' && inter.text) store.showLine(persona.id, inter.text, inter.emotion)
        b.phaseStart = time
        b.path = []
      } else if (b.path.length === 0 && left >= 0.4) {
        b.path = nav.smoothPath([px, pz], nav.findPath(px, pz, inter.stand[0], inter.stand[1]))
        if (b.path.length === 0) {
          b.phase = 'engaged'
          b.phaseStart = time
          if (inter.role === 'speak' && inter.text) store.showLine(persona.id, inter.text, inter.emotion)
        }
      }
    }
    if (inter && b.phase === 'engaged' && time - b.phaseStart > inter.duration) {
      store.clearInteraction(persona.id, inter.id)
      b.interactionId = 0
      b.phase = 'none'
      b.restUntil = time + 1 + unitFor(persona.id, String(inter.id)) * 2 // berdiam sebentar setelah bercakap
      b.restFace = null
      inter = undefined
    }
    const interacting = !!inter && b.phase !== 'none'

    // ---- 2. Jalan santai (dekoratif): berhenti sebentar, lalu pergi ke tempat lain di seluruh map.
    // Tidak pernah memunculkan gelembung atau mengubah sikap.
    visit(nav, px, pz, dt, time)
    if (!interacting && b.path.length === 0) {
      if (b.mode === 'go' && b.goal && b.replans < 3 && Math.hypot(b.goal[0] - px, b.goal[1] - pz) > 1.5) {
        // jalur terputus sebelum sampai (tersenggol rintangan atau orang): hitung ulang ke tujuan yang sama
        b.replans++
        b.path = nav.smoothPath([px, pz], nav.findPath(px, pz, b.goal[0], b.goal[1]))
        if (b.path.length === 0) b.goal = null
      } else if (b.mode === 'go') {
        // baru tiba: berhenti. Kadang menghadap orang terdekat, kadang memandang ke arah lain.
        b.mode = 'rest'
        b.goal = null
        releaseGoal(persona.id)
        b.restUntil = time + 2.5 + Math.random() * 7
        b.restFace = null
        let near: string | null = null
        let nearD = 3.5
        for (const [id, other] of crowd) {
          const d = id === persona.id ? Infinity : Math.hypot(other.x - px, other.z - pz)
          if (d < nearD) [near, nearD] = [id, d]
        }
        if (near && Math.random() < 0.5) {
          const o = crowd.get(near)!
          b.restFace = Math.atan2(o.x - px, o.z - pz)
        } else if (Math.random() < 0.5) {
          b.restFace = b.yaw + (Math.random() - 0.5) * 2.4
        }
      } else if (time >= b.restUntil) {
        const goal = pickGoal(nav, persona.id, [px, pz])
        const found = nav.findPath(px, pz, goal[0], goal[1])
        if (found.length === 0) {
          releaseGoal(persona.id)
          b.restUntil = time + 0.8
        } else {
          b.path = nav.smoothPath([px, pz], found)
          b.goal = goal
          b.replans = 0
          const far = Math.hypot(goal[0] - px, goal[1] - pz) > 24
          b.gait = far || Math.random() < 0.3 ? 'walk' : 'stroll'
          b.tripPace = 0.9 + Math.random() * 0.3
          b.mode = 'go'
          b.restFace = null
        }
      }
    }

    // ---- 3. Arah dan kecepatan menuju titik jalur berikutnya, sambil menghindari orang di depan
    let steerYaw: number | null = null
    let wantSpeed = 0
    const partnerId = inter?.partnerId ?? null
    if (b.path.length > 0) {
      const [wx, wz] = b.path[0]
      const dx = wx - px
      const dz = wz - pz
      const dist = Math.hypot(dx, dz)
      const isLast = b.path.length === 1
      if (dist < (isLast ? 0.12 : 0.5)) {
        b.path.shift()
      } else {
        const dirX = dx / dist
        const dirZ = dz / dist
        // Menghindar: orang di depan (di dalam kerucut jalan) mendorong arah ke samping. Semua orang membelok
        // ke kanan dirinya sendiri, jadi dua orang yang berhadapan saling melewati, bukan buntu.
        let ax = 0
        let az = 0
        let slow = 1
        for (const [id, other] of crowd) {
          if (id === persona.id || id === partnerId) continue
          const rx = other.x - px
          const rz = other.z - pz
          const d = Math.hypot(rx, rz)
          if (d > AVOID_RADIUS || d < 1e-3) continue
          const ahead = (rx * dirX + rz * dirZ) / d // 1 = tepat di depan
          if (ahead < 0.2) continue
          const side = dirX * rz - dirZ * rx >= 0 ? -1 : 1
          const w = (1 - d / AVOID_RADIUS) * ahead
          ax += -dirZ * side * w * 1.5
          az += dirX * side * w * 1.5
          if (d < 1.7 && ahead > 0.7) slow = Math.min(slow, 0.5 + 0.5 * (d / 1.7))
        }
        steerYaw = Math.atan2(dirX + ax, dirZ + az)
        let remaining = dist
        for (let i = 1; i < b.path.length; i++) {
          remaining += Math.hypot(b.path[i][0] - b.path[i - 1][0], b.path[i][1] - b.path[i - 1][1])
        }
        const vmax = (b.gait === 'walk' ? ds.walk : ds.stroll) * b.pace * b.tripPace
        const err = Math.abs(wrapAngle(steerYaw - b.yaw))
        // Belokan landai tidak mengurangi laju banyak; belokan tajam membuat orang melambat, lalu berputar di tempat.
        const align = err > TURN_IN_PLACE ? 0 : Math.max(0.3, Math.cos(err * 1.1))
        const brake = Math.max(0.2, Math.sqrt(2 * DECEL * remaining))
        wantSpeed = Math.min(vmax * align * slow, brake)
      }
    }

    // ---- 4. Putar badan: ke arah jalan, atau menghadap lawan bicara saat bercakap (percepatan putar terbatas)
    let faceYaw = steerYaw
    if (faceYaw === null && interacting && inter?.partnerId) {
      const partner = crowd.get(inter.partnerId)
      if (partner) faceYaw = Math.atan2(partner.x - px, partner.z - pz)
    }
    if (faceYaw === null && !interacting && b.restFace !== null) faceYaw = b.restFace
    let turning = false
    if (faceYaw !== null) {
      const err = wrapAngle(faceYaw - b.yaw)
      const maxRate = b.speed > 0.3 ? 2.6 : 3.6
      const desired = clamp(err * 6, -maxRate, maxRate)
      b.yawRate += clamp(desired - b.yawRate, -YAW_ACCEL * dt, YAW_ACCEL * dt)
      if (Math.abs(err) < 0.02 && Math.abs(b.yawRate) < 0.1) b.yawRate = 0
      turning = Math.abs(err) > 0.55 && b.speed < 0.35
    } else {
      b.yawRate *= Math.exp(-8 * dt)
    }
    b.yaw = wrapAngle(b.yaw + b.yawRate * dt)

    // ---- 5. Kecepatan halus (percepatan dan perlambatan), lalu melangkah searah badan
    const prevSpeed = b.speed
    const dv = wantSpeed - b.speed
    b.speed += clamp(dv, -DECEL * dt, ACCEL * dt)
    if (b.speed > 0.01) {
      const nx = px + Math.sin(b.yaw) * b.speed * dt
      const nz = pz + Math.cos(b.yaw) * b.speed * dt
      if (!nav.isBlocked(nx, nz)) {
        g.position.x = nx
        g.position.z = nz
      } else if (!nav.isBlocked(nx, pz) || !nav.isBlocked(px, nz)) {
        // menyentuh tepi rintangan: meluncur menyusurinya (laju turun lembut), bukan berhenti mendadak
        if (!nav.isBlocked(nx, pz)) g.position.x = nx
        else g.position.z = nz
        b.speed *= 1 - Math.min(1, dt * 4)
      } else {
        b.speed *= 1 - Math.min(1, dt * 8)
        b.path = [] // buntu: hitung ulang jalur (lihat langkah 2)
      }
    }
    b.accel += ((b.speed - prevSpeed) / Math.max(dt, 1e-3) - b.accel) * Math.min(1, dt * 5)

    // ---- 6. Menghindari orang lain agar tidak saling menembus (pegas terakhir setelah penghindaran di atas)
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

    // ---- 7. Tatapan: kepala menoleh ke lawan bicara; saat berjalan memandang arah jalan lebih dulu;
    // sesekali melirik orang yang lewat dekat.
    let lookYaw = 0
    if (interacting && b.phase === 'engaged' && inter?.partnerId) {
      const partner = crowd.get(inter.partnerId)
      if (partner) lookYaw = wrapAngle(Math.atan2(partner.x - px, partner.z - pz) - b.yaw)
    } else {
      if (time > b.nextGaze) {
        b.nextGaze = time + 2.5 + Math.random() * 5
        b.gazeId = null
        let best: string | null = null
        let bestD = GAZE_RANGE
        for (const [id, other] of crowd) {
          if (id === persona.id) continue
          const d = Math.hypot(other.x - px, other.z - pz)
          const rel = Math.abs(wrapAngle(Math.atan2(other.x - px, other.z - pz) - b.yaw))
          if (d < bestD && rel < 2.0) [best, bestD] = [id, d]
        }
        if (best && Math.random() < 0.6) {
          b.gazeId = best
          b.gazeUntil = time + 1.2 + Math.random() * 2
        }
      }
      const gazed = b.gazeId && time < b.gazeUntil ? crowd.get(b.gazeId) : undefined
      if (gazed) lookYaw = wrapAngle(Math.atan2(gazed.x - px, gazed.z - pz) - b.yaw)
      else if (steerYaw !== null) lookYaw = clamp(wrapAngle(steerYaw - b.yaw) * 0.9, -1.1, 1.1)
    }

    // ---- 8. Pilih animasi
    if (b.thinkRequested) {
      b.thinkUntil = time + THINK_SECONDS
      b.thinkRequested = false
    }
    const was = anim.current.name
    const moving = b.speed > (was === 'walk' || was === 'stroll' ? 0.08 : 0.25)
    let name: AnimName
    if (moving) {
      // Jalan cepat bila perlu: Walk untuk perjalanan bertujuan, Stroll untuk santai (pindah antar klip bersambung mulus).
      const strollTop = ds.stroll * 1.35
      if (b.gait === 'walk' || b.speed > strollTop) name = 'walk'
      else name = 'stroll'
    } else if (turning) name = 'turn'
    else if (interacting && b.phase === 'engaged' && inter) name = inter.role === 'speak' ? 'talk' : 'listen'
    else if (time < b.thinkUntil) name = 'think'
    else name = 'idle'
    const a = anim.current
    a.name = name
    a.speed = b.speed
    a.turnRate = b.yawRate
    a.lookYaw = lookYaw
    // Badan condong ke dalam tikungan (lebih kuat saat cepat) dan ke depan saat mempercepat langkah.
    a.leanRoll = clamp(b.yawRate * b.speed * 0.05, -0.12, 0.12)
    a.leanPitch = clamp(b.accel * 0.05 + b.speed * 0.02, -0.08, 0.14)
    crowd.set(persona.id, { x: g.position.x, z: g.position.z, yaw: b.yaw, speed: b.speed, anim: name })
  }

  // Pada kecepatan tinggi, waktu satu frame dipecah menjadi langkah kecil supaya gerak, penghindaran,
  // dan tabrakan tetap stabil seperti pada kecepatan normal.
  useFrame(() => {
    const total = simClock.dt
    if (total <= 0) return
    const steps = Math.max(1, Math.ceil(total / MAX_STEP))
    const stepDt = total / steps
    const start = simClock.time - total
    for (let i = 1; i <= steps; i++) simulate(stepDt, start + i * stepDt)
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
      {/* Area klik tak terlihat: hanya ini yang kena raycast (model berkulit terlalu mahal dan kurang tepat untuk dibidik) */}
      <mesh
        visible={false}
        position={[0, 0.95, 0]}
        onClick={(e) => {
          e.stopPropagation()
          useSimulation.getState().select(persona.id)
        }}
        onPointerOver={(e) => {
          e.stopPropagation()
          setHovered(true)
        }}
        onPointerOut={() => setHovered(false)}
      >
        <cylinderGeometry args={[0.55, 0.55, 1.9, 8]} />
      </mesh>
      {/* Cincin sikap di kaki: terbaca sekilas tanpa mengubah warna baju */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, 0]}>
        <ringGeometry args={[0.5, 0.68, 32]} />
        <meshBasicMaterial color={stanceColor[stance]} transparent opacity={0.9} depthWrite={false} />
      </mesh>
      {(selected || hovered) && (
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]}>
          <ringGeometry args={[0.8, selected ? 0.98 : 0.9, 40]} />
          <meshBasicMaterial color={selected ? '#ffffff' : '#ffe6a8'} transparent opacity={selected ? 0.95 : 0.7} depthWrite={false} />
        </mesh>
      )}
      <Html position={[0, 2.4, 0]} center distanceFactor={12}>
        <div className="persona-label">
          {line && bubbleVisible && (line.text || line.emotion) && (
            <div className="bubble" style={{ borderColor: stanceColor[stance] }}>
              {line.emotion && <div className="emotion">{line.emotion}</div>}
              {line.text}
            </div>
          )}
          <div ref={nameTag} className={`name${selected ? ' selected' : ''}`} style={{ visibility: 'hidden', opacity: 0 }}>
            <span className="stance-icon" style={{ background: stanceColor[stance] }}>{stanceIcon[stance]}</span>
            {persona.name} · {persona.role}
          </div>
        </div>
      </Html>
    </group>
  )
}
