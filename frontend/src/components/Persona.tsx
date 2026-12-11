import { Suspense, useEffect, useRef, useState } from 'react'
import { useFrame } from '@react-three/fiber'
import { Html } from '@react-three/drei'
import type { Group } from 'three'
import { useSimulation, type Interaction } from '../store'
import type { Persona as PersonaType, Stance } from '../types'
import { crowd, type AnimName, type AnimState, type CrowdEntry, type DesignSpeeds } from '../lib/crowd'
import { dialogueDuration } from '../lib/director'
import { simClock } from '../lib/simClock'
import { expressionForEmotion, hashUnit, PRIORITY, react, reactionFacing, speakerGesture, type ReactionRequest } from '../lib/expressions'
import { AGENT_RADIUS, useNav } from '../lib/navigation'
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
// Jarak minimal antar pusat dua orang: 2 x radius agen (1,10 m) + margin 0,15 m. Dijaga sebagai batasan keras
// tiap langkah gerak (langkah yang memperpendek jarak di bawah batas ini ditolak atau dibelokkan menyusuri),
// bukan sekadar pegas yang bisa kalah oleh dorongan menuju tujuan. Margin menutup selisih karena QA menyampel
// posisi tiap 250 ms dan menarik garis lurus di antaranya.
const SEPARATION = 2 * AGENT_RADIUS + 0.15
const AVOID_RADIUS = 5 // orang dalam jarak ini ikut dinilai saat memilih arah menghindar
const AVOID_HORIZON = 2.5 // detik ke depan yang diperhitungkan saat memilih arah
// Simpangan arah calon dari arah jalur (rad); negatif = ke kanan.
const HEADING_OFFSETS = [0, -0.2, 0.2, -0.4, 0.4, -0.65, 0.65, -0.9, 0.9, -1.2, 1.2]
const BLOCK_WAIT = 0.6 // detik; terhalang orang: berhenti sejenak sebelum mencoba melangkah lagi
const STUCK_GIVE_UP = 2.5 // detik terhalang orang terus-menerus sebelum mengganti rencana
const YIELD_STEP = 1.4 // jarak menepi saat menghalangi orang lain

// Permintaan menepi: id orang yang menghalangi -> siapa yang terhalang dan dari mana.
const yieldAsks = new Map<string, { from: string; x: number; z: number; prio: number; until: number }>()
const APPROACH_TIMEOUT = 40 // detik; jika lawan bicara tak kunjung tiba, percakapan tetap dimulai
const MEET_RANGE = 2.2 // jarak antar dua orang yang dianggap sudah bertemu
const MAX_STEP = 0.05 // detik simulasi terbesar per langkah gerak
const THINK_SECONDS = 2.6
const GAZE_RANGE = 5 // melirik orang lain yang lewat dalam jarak ini
const LABEL_NEAR = 26 // nama tampil penuh bila kamera lebih dekat dari ini
const LABEL_FAR = 48 // nama hilang sepenuhnya bila kamera lebih jauh dari ini
const LISTENER_NOD_DELAY = 1.2 // detik setelah pembicara mulai: pendengar mengangguk tanda menyimak

// Pasangan yang sudah saling menyapa (lambaian hanya saat pertama kali bertemu di sesi ini).
const greeted = new Set<string>()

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
  waitUntil: number // terhalang orang lain: tidak melangkah sampai waktu ini
  stuckFor: number // lama (detik) ingin berjalan tetapi terhalang orang lain
  avoidOff: number // simpangan arah menghindar yang dipilih langkah sebelumnya (rad)
  delayed: { at: number; request: ReactionRequest } | null // reaksi terjadwal (mis. anggukan pendengar)
}

const wrapAngle = (a: number) => Math.atan2(Math.sin(a), Math.cos(a))
const clamp = (v: number, lo: number, hi: number) => Math.max(lo, Math.min(hi, v))

/**
 * Detik sampai jarak titik relatif r (bergerak dengan kecepatan relatif w) turun di bawah `radius`.
 * 0 bila sudah di dalam dan masih mendekat, Infinity bila tidak akan bersinggungan.
 */
function timeToContact(rx: number, rz: number, wx: number, wz: number, radius: number): number {
  const c = rx * rx + rz * rz - radius * radius
  const bh = rx * wx + rz * wz // setengah koefisien b
  if (c <= 0) return bh < 0 ? 0 : Infinity
  const a = wx * wx + wz * wz
  if (a < 1e-9 || bh >= 0) return Infinity
  const disc = bh * bh - a * c
  if (disc < 0) return Infinity
  return (-bh - Math.sqrt(disc)) / a
}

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
    waitUntil: 0,
    stuckFor: 0,
    avoidOff: 0,
    delayed: null,
  })

  // Gelembung tampil selama kalimat diucapkan, lalu hilang.
  const [expiredAt, setExpiredAt] = useState(0) // waktu `at` dari kalimat yang gelembungnya sudah hilang
  useEffect(() => {
    if (!line) return
    const timer = setTimeout(() => setExpiredAt(line.at), ((dialogueDuration(line.text) + 1.5) * 1000) / simClock.speed)
    return () => clearTimeout(timer)
  }, [line])
  const bubbleVisible = !!line && expiredAt !== line.at

  // MS-1: dipilih pengguna (klik) -> menoleh menyapa dengan lambaian dan senyum. Sedang bercakap: cukup tersenyum.
  useEffect(() => {
    if (!selected) return
    const busy = !!useSimulation.getState().interaction[persona.id]
    react(persona.id, busy ? { expression: 'happy', hold: 1.5, priority: PRIORITY.user, source: 'user:select' } : { gesture: 'wave', expression: 'happy', priority: PRIORITY.user, source: 'user:select' })
  }, [selected, persona.id])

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
      let [x, z] = nav.spawnPoint(persona.id, persona.zone, store.personas)
      if (Object.keys(nav.spawnSlots).length === 0) {
        // Map lama tanpa slot: titik acak di zona, dicari yang tidak bertumpuk dengan orang yang sudah berdiri.
        const crowded = (px: number, pz: number) => [...crowd.values()].some((o) => Math.hypot(o.x - px, o.z - pz) < SEPARATION + 0.25)
        for (let i = 0; i < 30 && crowded(x, z); i++) [x, z] = nav.zonePoint(persona.zone)
      }
      g.position.set(x, 0, z)
      b.yaw = Math.atan2(-x, -z) + (unitFor(persona.id, 'arah') - 0.5) * 2 // awalnya menghadap ke tengah map
      b.restUntil = time + 0.3 + unitFor(persona.id, 'mulai') * 3
      b.placed = true
    }
    const px = g.position.x
    const pz = g.position.z

    // Seberapa penting gerak saya sekarang (untuk menentukan siapa yang menepi).
    const priority = () => (b.phase !== 'none' ? 2 : b.mode === 'go' ? 1 : 0)
    // Titik menepi: sejauh YIELD_STEP dari posisi sekarang, ke samping/menjauhi peminta, bebas
    // rintangan, dan tetap berjarak dari orang lain.
    const sidestep = (fx: number, fz: number): Point | null => {
      let ux = px - fx
      let uz = pz - fz
      const len = Math.hypot(ux, uz) || 1
      ;[ux, uz] = [ux / len, uz / len]
      for (const ang of [-1.2, 1.2, -0.7, 0.7, 0, -1.8, 1.8]) {
        const c = Math.cos(ang)
        const s = Math.sin(ang)
        const x = px + (ux * c + uz * s) * YIELD_STEP
        const z = pz + (-ux * s + uz * c) * YIELD_STEP
        if (nav.isBlocked(x, z) || !nav.segmentClear(px, pz, x, z)) continue
        let free = true
        for (const [id, o] of crowd) {
          if (id !== persona.id && Math.hypot(o.x - x, o.z - z) < SEPARATION + 0.25) {
            free = false
            break
          }
        }
        if (free) return [x, z]
      }
      return null
    }

    // Jalur baru yang memutari orang-orang yang sedang berdiri diam (kecuali lawan bicara sendiri).
    const detour = (goal: Point): Point[] => {
      const standing: Point[] = []
      for (const [id, o] of crowd) if (id !== persona.id && id !== inter?.partnerId && o.speed < 0.3) standing.push([o.x, o.z])
      return nav.planAround(px, pz, goal[0], goal[1], standing, SEPARATION)
    }

    // MS-1: saat percakapan benar-benar dimulai (keduanya sudah berhadapan), wajah dan tubuh ikut bicara.
    // Pembicara memperagakan emosi dari engine; pendengar menyapa bila baru pertama bertemu, atau mengangguk menyimak.
    const engage = (it: Interaction) => {
      if (it.role === 'speak' && it.text) {
        store.showLine(persona.id, it.text, it.emotion)
        const expression = expressionForEmotion(it.emotion)
        react(persona.id, {
          gesture: speakerGesture(expression, it.expressedStance, it.emotion),
          expression,
          hold: it.duration,
          priority: PRIORITY.conversation,
          source: 'discussion:speaker',
        })
      } else if (it.partnerId) {
        const pair = [persona.id, it.partnerId].sort().join('|')
        if (!greeted.has(pair)) {
          greeted.add(pair)
          react(persona.id, { gesture: 'wave', expression: 'happy', priority: PRIORITY.conversation, source: 'meet:greeting' })
        } else if (hashUnit(persona.id + it.id) < 0.65) {
          b.delayed = { at: time + LISTENER_NOD_DELAY, request: { gesture: 'nod', expression: 'engaged', priority: PRIORITY.conversation, source: 'discussion:listener' } }
        }
      }
    }
    if (b.delayed && time >= b.delayed.at) {
      if (b.phase === 'engaged') react(persona.id, b.delayed.request)
      b.delayed = null
    }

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
        // menuju lawan bicara: langkah mantap; bila jauh (lawan bicara menunggu), bergegas seperti orang yang
        // ditunggu (~1,4 m/s, masih kecepatan jalan biasa manusia)
        b.tripPace = Math.hypot(inter.stand[0] - px, inter.stand[1] - pz) > 20 ? 1.3 : 1.15
        b.path = nav.smoothPath([px, pz], nav.findPath(px, pz, inter.stand[0], inter.stand[1]))
      } else {
        b.phase = 'engaged'
        engage(inter)
      }
    }
    if (!inter && b.phase !== 'none') b.phase = 'none'

    if (inter && b.phase === 'approach' && inter.stand) {
      const left = Math.hypot(inter.stand[0] - px, inter.stand[1] - pz)
      // Percakapan baru dimulai setelah lawan bicara juga dekat; yang tiba lebih dulu menunggu di tempat.
      const partner = inter.partnerId ? crowd.get(inter.partnerId) : undefined
      const partnerDist = partner ? Math.hypot(partner.x - px, partner.z - pz) : 0
      const partnerNear = !partner || partnerDist < MEET_RANGE
      // Titik berdiri terhalang orang lain (yang tidak boleh diterobos): bila sudah dekat, mulai dari posisi ini.
      const blockedNear = b.stuckFor > STUCK_GIVE_UP && left < 3
      // Sudah berhadapan dalam jarak bercakap dengan lawan bicara di dekat titik temu: tidak perlu memutarinya
      // hanya untuk berdiri tepat di titik berdiri (jarak antar agen tetap dijaga >= SEPARATION).
      const faceToFace = !!partner && partnerDist < MEET_RANGE - 0.2 && left < 2.5
      if (((left < 0.4 || blockedNear || faceToFace) && partnerNear) || time - b.phaseStart > APPROACH_TIMEOUT) {
        b.stuckFor = 0
        b.phase = 'engaged'
        engage(inter)
        b.phaseStart = time
        b.path = []
      } else if (b.stuckFor > STUCK_GIVE_UP) {
        // Jalan tertutup orang yang berdiri: cari jalan memutari mereka.
        b.path = detour(inter.stand)
        b.stuckFor = 0
      } else if (b.path.length === 0 && left >= 0.4) {
        b.path = nav.smoothPath([px, pz], nav.findPath(px, pz, inter.stand[0], inter.stand[1]))
        if (b.path.length === 0) {
          b.phase = 'engaged'
          b.phaseStart = time
          engage(inter)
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

    // ---- 1b. Menepi: orang lain terhalang oleh saya. Yang sedang bercakap tidak bergeser; selain itu yang
    // urusannya kalah penting (jalan santai < menuju lawan bicara; seri: urutan ID) melangkah ke samping
    // sejauh YIELD_STEP, supaya dua orang yang saling menghalangi (atau kerumunan di lorong) tidak macet.
    const ask = yieldAsks.get(persona.id)
    if (ask) {
      yieldAsks.delete(persona.id)
      const mine = priority()
      const engaged = interacting && b.phase === 'engaged'
      const outranks = mine > ask.prio || (mine === ask.prio && persona.id < ask.from)
      if (ask.until > time && !engaged && !outranks) {
        const spot = sidestep(ask.x, ask.z)
        if (spot) {
          if (interacting) b.path.unshift(spot)
          else {
            b.path = [spot]
            b.mode = 'go'
            b.goal = null
            b.gait = 'stroll'
            b.restFace = null
          }
          b.waitUntil = 0
          b.stuckFor = 0
        }
      }
    }

    // ---- 2. Jalan santai (dekoratif): berhenti sebentar, lalu pergi ke tempat lain di seluruh map.
    // Tidak pernah memunculkan gelembung atau mengubah sikap.
    visit(nav, px, pz, dt, time)
    if (!interacting && b.mode === 'go' && b.path.length > 0 && b.stuckFor > STUCK_GIVE_UP) {
      // Jalan santai terhalang orang lain terlalu lama: memutari mereka sekali; bila masih buntu, berhenti di
      // sini dan pilih tujuan lain nanti.
      b.path = b.goal && b.replans < 3 ? detour(b.goal) : []
      b.replans++
      if (b.path.length === 0) b.goal = null
      b.stuckFor = 0
    }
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
      // Titik antara boleh dilewati lebih awal bila titik sesudahnya sudah terlihat langsung (misalnya titik itu
      // sedang ditempati orang yang berdiri, sehingga tidak bisa didekati sampai 0,5 m).
      const skip = !isLast && dist < 1.5 && nav.segmentClear(px, pz, b.path[1][0], b.path[1][1])
      if (dist < (isLast ? 0.12 : 0.5) || skip) {
        b.path.shift()
      } else {
        const desired = Math.atan2(dx, dz)
        const vmax = (b.gait === 'walk' ? ds.walk : ds.stroll) * b.pace * b.tripPace
        // Menghindar orang lain: beberapa arah calon di sekitar arah jalur dinilai dengan waktu sampai jarak
        // antar orang jatuh di bawah SEPARATION (orang lain diprediksi lurus dengan laju dan arahnya sekarang).
        // Arah dengan biaya terendah dipilih: dekat arah jalur, jauh dari tabrakan, sedikit condong ke kanan
        // (dua orang berhadapan saling melewati di kanan), dan tidak meloncat dari pilihan sebelumnya.
        const v = Math.max(0.4, Math.min(vmax, b.speed + 0.3))
        let bestOff = 0
        let bestCost = Infinity
        let bestTtc = Infinity
        for (const off of HEADING_OFFSETS) {
          const hx = Math.sin(desired + off)
          const hz = Math.cos(desired + off)
          let ttc = Infinity
          for (const [id, other] of crowd) {
            if (id === persona.id) continue
            const rx = other.x - px
            const rz = other.z - pz
            if (rx * rx + rz * rz > AVOID_RADIUS * AVOID_RADIUS) continue
            const wx = Math.sin(other.yaw) * other.speed - hx * v
            const wz = Math.cos(other.yaw) * other.speed - hz * v
            // Lawan bicara juga dihindari (supaya memutarinya menuju titik berdiri), tanpa margin tambahan karena
            // titik berdiri berdua berjarak MEET_DISTANCE (1,3 m) yang hanya sedikit di atas SEPARATION.
            // Margin 0,05 m hanya selama masih di luarnya; yang sudah berdiri tepat di batas (mis. baru saja
            // menyusuri orang itu) dinilai dengan SEPARATION supaya arah menyamping tidak dianggap menabrak.
            const d = Math.hypot(rx, rz)
            const r = id === partnerId || d < SEPARATION + 0.05 ? SEPARATION - 0.01 : SEPARATION + 0.05
            ttc = Math.min(ttc, timeToContact(rx, rz, wx, wz, r))
          }
          if (off !== 0) {
            // arah menyimpang dari jalur A* tidak boleh menuju rintangan
            for (const s of [0.4, 0.8, 1.2]) {
              if (nav.isBlocked(px + hx * s, pz + hz * s)) {
                ttc = Math.min(ttc, s / v)
                break
              }
            }
          }
          const cost =
            Math.abs(off) * 0.9 +
            (off > 0 ? 0.08 : 0) +
            Math.abs(off - b.avoidOff) * 0.25 +
            (ttc < AVOID_HORIZON ? ((AVOID_HORIZON - ttc) / AVOID_HORIZON) * 3 : 0)
          if (cost < bestCost) [bestCost, bestOff, bestTtc] = [cost, off, ttc]
        }
        b.avoidOff = bestOff
        steerYaw = desired + bestOff
        // Masih akan bersinggungan dalam waktu dekat: perlambat (batas keras di langkah 5 tetap berlaku).
        const slow = bestTtc < AVOID_HORIZON ? 0.35 + 0.65 * (bestTtc / AVOID_HORIZON) : 1
        let remaining = dist
        for (let i = 1; i < b.path.length; i++) {
          remaining += Math.hypot(b.path[i][0] - b.path[i - 1][0], b.path[i][1] - b.path[i - 1][1])
        }
        const err = Math.abs(wrapAngle(steerYaw - b.yaw))
        // Belokan landai tidak mengurangi laju banyak; belokan tajam membuat orang melambat, lalu berputar di tempat.
        const align = err > TURN_IN_PLACE ? 0 : Math.max(0.3, Math.cos(err * 1.1))
        const brake = Math.max(0.2, Math.sqrt(2 * DECEL * remaining))
        wantSpeed = Math.min(vmax * align * slow, brake)
        // Terhalang orang: diam sejenak (badan tetap berputar ke arah menghindar), lalu mencoba lagi.
        if (time < b.waitUntil) wantSpeed = 0
      }
    }
    if (b.path.length === 0) b.stuckFor = 0

    // ---- 4. Putar badan: ke arah jalan, atau menghadap lawan bicara saat bercakap (percepatan putar terbatas)
    let faceYaw = steerYaw
    if (faceYaw === null && interacting && inter?.partnerId) {
      const partner = crowd.get(inter.partnerId)
      if (partner) faceYaw = Math.atan2(partner.x - px, partner.z - pz)
    }
    // MS-1: reaksi yang punya sasaran (menunjuk ke suatu tempat) memutar badan ke arahnya selama berdiri
    const aim = steerYaw === null ? reactionFacing(persona.id) : null
    if (aim && Math.hypot(aim[0] - px, aim[1] - pz) > 0.3) faceYaw = Math.atan2(aim[0] - px, aim[1] - pz)
    if (faceYaw === null && !interacting && b.restFace !== null) faceYaw = b.restFace
    let turning = false
    if (faceYaw !== null) {
      const err = wrapAngle(faceYaw - b.yaw)
      const maxRate = b.speed > 0.3 ? 2.6 : 3.6
      const desired = clamp(err * 6, -maxRate, maxRate)
      b.yawRate += clamp(desired - b.yawRate, -YAW_ACCEL * dt, YAW_ACCEL * dt)
      if (Math.abs(err) < 0.02 && Math.abs(b.yawRate) < 0.1) b.yawRate = 0
      // berputar menghadap sasaran reaksi tidak memakai klip melangkah (klip itu membatalkan gestur)
      turning = Math.abs(err) > 0.55 && b.speed < 0.35 && !aim
    } else {
      b.yawRate *= Math.exp(-8 * dt)
    }
    b.yaw = wrapAngle(b.yaw + b.yawRate * dt)

    // ---- 5. Kecepatan halus (percepatan dan perlambatan), lalu melangkah searah badan
    const prevSpeed = b.speed
    const dv = wantSpeed - b.speed
    b.speed += clamp(dv, -DECEL * dt, ACCEL * dt)
    // Langkah (dari px, pz ke x, z) sah bila tidak masuk ke jarak aman rintangan dan tidak memperpendek jarak ke
    // orang lain di bawah SEPARATION. Posisi orang lain dibaca dari `crowd` yang diperbarui tiap orang sesudah
    // melangkah, jadi batas ini berlaku juga untuk dua orang yang bergerak bersamaan.
    let blockerId = ''
    const crowdBlocker = (x: number, z: number): CrowdEntry | null => {
      for (const [id, other] of crowd) {
        if (id === persona.id) continue
        const d = Math.hypot(x - other.x, z - other.z)
        if (d < SEPARATION && d < Math.hypot(px - other.x, pz - other.z) - 1e-6) {
          blockerId = id
          return other
        }
      }
      return null
    }
    const stepOk = (x: number, z: number) => nav.canStep(px, pz, x, z) && !crowdBlocker(x, z)
    let blockedByPeople = false
    if (b.speed > 0.01) {
      const mx = Math.sin(b.yaw) * b.speed * dt
      const mz = Math.cos(b.yaw) * b.speed * dt
      if (stepOk(px + mx, pz + mz)) {
        g.position.x = px + mx
        g.position.z = pz + mz
      } else {
        // Menyentuh rintangan atau orang: meluncur menyusurinya (komponen langkah yang menuju rintangan/orang
        // dibuang), bukan berhenti mendadak atau menembus.
        const wallHit = !nav.canStep(px, pz, px + mx, pz + mz)
        const person = crowdBlocker(px + mx, pz + mz)
        const personId = blockerId
        let [tx, tz] = [mx, mz]
        const dropToward = (n: Point | null) => {
          if (!n) return
          const dot = tx * n[0] + tz * n[1]
          if (dot < 0) [tx, tz] = [tx - dot * n[0], tz - dot * n[1]]
        }
        if (wallHit) dropToward(nav.obstacleNormal(px, pz))
        if (person) {
          const d = Math.hypot(px - person.x, pz - person.z) || 1
          dropToward([(px - person.x) / d, (pz - person.z) / d])
        }
        const options: Point[] = [[tx, tz], [mx, 0], [0, mz]]
        const ok = options.find(([ox, oz]) => Math.hypot(ox, oz) > 1e-5 && stepOk(px + ox, pz + oz))
        if (ok) {
          g.position.x = px + ok[0]
          g.position.z = pz + ok[1]
          b.speed *= 1 - Math.min(1, dt * (wallHit ? 4 : 1.5))
        } else {
          b.speed *= 1 - Math.min(1, dt * 8)
          if (person) {
            blockedByPeople = true
            b.speed = Math.min(b.speed, 0.05)
            b.waitUntil = time + BLOCK_WAIT * (0.7 + 0.6 * Math.random())
            // Minta orang yang menghalangi untuk menepi (dipenuhi bila ia tidak sedang bercakap dan
            // urusannya tidak lebih penting; lihat langkah 1b).
            yieldAsks.set(personId, { from: persona.id, x: px, z: pz, prio: priority(), until: time + 1.5 })
          } else b.path = [] // buntu karena rintangan: hitung ulang jalur (lihat langkah 2)
        }
      }
    }
    if (b.path.length > 0 && (blockedByPeople || time < b.waitUntil)) b.stuckFor += dt
    else if (Math.hypot(g.position.x - px, g.position.z - pz) > 0.2 * dt) b.stuckFor = 0
    b.accel += ((b.speed - prevSpeed) / Math.max(dt, 1e-3) - b.accel) * Math.min(1, dt * 5)

    // ---- 6. Pemulihan: bila terlanjur lebih dekat dari SEPARATION ke orang lain (mis. tepat saat spawn),
    // menjauh perlahan, tetap dengan uji langkah yang sama.
    let sx = 0
    let sz = 0
    const cx = g.position.x
    const cz = g.position.z
    for (const [id, other] of crowd) {
      if (id === persona.id) continue
      const ox = cx - other.x
      const oz = cz - other.z
      const d2 = ox * ox + oz * oz
      if (d2 > 1e-4 && d2 < SEPARATION * SEPARATION) {
        const d = Math.sqrt(d2)
        const push = Math.min(SEPARATION - d, ((SEPARATION - d) / SEPARATION) * 1.5 * dt)
        sx += (ox / d) * push
        sz += (oz / d) * push
      }
    }
    if ((sx !== 0 || sz !== 0) && nav.canStep(cx, cz, cx + sx, cz + sz)) {
      const worse = [...crowd].some(([id, o]) => id !== persona.id && Math.hypot(cx + sx - o.x, cz + sz - o.z) < Math.min(SEPARATION, Math.hypot(cx - o.x, cz - o.z)) - 1e-6)
      if (!worse) {
        g.position.x += sx
        g.position.z += sz
      }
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
          {/* MS-1: hanya ucapan. Emosi tidak pernah ditulis atau diberi ikon: wajah dan gestur karakter yang menunjukkannya. */}
          {line && bubbleVisible && line.text && (
            <div className="bubble" style={{ borderColor: stanceColor[stance] }}>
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
