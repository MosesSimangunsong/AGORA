import { useEffect, useLayoutEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { useAnimations, useGLTF } from '@react-three/drei'
import {
  Box3,
  Color,
  DoubleSide,
  FrontSide,
  Group,
  LoopOnce,
  LoopRepeat,
  Mesh,
  MeshStandardMaterial,
  Object3D,
  Quaternion,
  SkinnedMesh,
  Vector3,
  type AnimationAction,
} from 'three'
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js'
import type { AnimName, AnimState, DesignSpeeds } from '../lib/crowd'
import { simClock } from '../lib/simClock'
import { faceEnvelope, GESTURE_CLIP, takeReaction, type Expression, type GestureMeta, type Reaction } from '../lib/expressions'
import { CHARACTER_HEIGHT, shirtColorFor, unitFor } from './models'

// Bahan pakaian yang diberi warna berbeda per orang (dicampur lembut dengan tekstur aslinya).
// Kulit, rambut, mata, dan sepatu tetap seperti di model.
const OUTFIT_MATERIAL = /shirt|baju|cloth|suit|top/i
const OUTFIT_TINT = 0.4

// Model dari MPFB mengekspor SEMUA bahan sebagai transparan (BLEND). Dengan banyak lapisan transparan
// (kulit, gigi, lidah, rambut) urutan gambar jadi acak: wajah tampak merah dan tertutup rambut.
// Solusi: badan dan pakaian dibuat opak; rambut, alis, bulu mata memakai alpha cutout.
const CUTOUT_MATERIAL = /eyebrow|eyelash|hair|short\d|long\d|beard|mustache/i

function fixTransparency(material: MeshStandardMaterial) {
  const cutout = CUTOUT_MATERIAL.test(material.name)
  material.transparent = false
  material.depthWrite = true
  material.alphaTest = cutout ? 0.5 : 0
  // Pakaian dua sisi: saat lengan terangkat tinggi kain di bahu bisa terlipat (segitiga terbalik); dengan satu sisi
  // lipatan itu hilang dan tampak seperti lubang tembus ke latar.
  material.side = cutout || OUTFIT_MATERIAL.test(material.name) ? DoubleSide : FrontSide
  material.needsUpdate = true
}

const FADE = 0.3 // detik pindah antar animasi
const IDLE_FADE = 0.7 // pindah antar variasi berdiri dibuat lebih pelan
const AVERAGE_MODEL_HEIGHT = 1.72 // tinggi model MPFB rata-rata (meter)

// Klip di GLB (dibuat oleh assets/blender/character-rig/rig_character.py). Beberapa keadaan punya beberapa
// variasi supaya orang yang diam atau bicara tidak mengulang gerakan yang sama terus-menerus.
const IDLE_CLIPS = ['Idle', 'IdleShift', 'LookAround']
const IDLE_WEIGHTS = [0.45, 0.35, 0.2]
const TALK_CLIPS = ['Talk', 'Talk2']
const TALK_SWAP_SECONDS = 7

// Klip pengganti jika sebuah model belum punya klip baru (model dibangun ulang lewat build_characters.py).
// Pengganti berantai (mis. Talk2 -> Talk -> Idle), agar model tanpa klip bicara tetap bergerak.
const FALLBACK: Record<string, string> = {
  Stroll: 'Walk',
  TurnStep: 'Walk',
  IdleShift: 'Idle',
  LookAround: 'Idle',
  Talk2: 'Talk',
  Talk: 'Idle',
  Listen: 'Idle',
  Think: 'Idle',
}

// Kepala menoleh ke lawan bicara atau arah jalan: leher, kepala, dan sedikit dada berbagi sudutnya.
const MAX_LOOK = 1.25 // rad (sekitar 72 derajat)
const LOOK_SHARE = { Neck: 0.3, Head: 0.55, Chest: 0.15 }
const LOOK_STIFFNESS = 7 // makin besar makin cepat kepala menyusul
const LEAN_STIFFNESS = 6

interface Props {
  agentId: string
  url: string // file model karakter (/models/person<N>.glb)
  anim: RefObject<AnimState>
  /** Diisi saat model dimuat: kecepatan rancangan klip Walk dan Stroll dalam satuan dunia. */
  designSpeed: RefObject<DesignSpeeds>
}

// Alat hitung bersama (dipakai ulang agar tidak membuat objek baru tiap frame).
const Q_PARENT = new Quaternion()
const Q_ROT = new Quaternion()
const Q_DELTA = new Quaternion()
const AXIS = new Vector3()
const UP = new Vector3(0, 1, 0)

/** Menambahkan rotasi sumbu-dunia pada sebuah tulang, di atas hasil animasi klip. */
function addWorldRotation(bone: Object3D | null, axis: Vector3, angle: number) {
  if (!bone || !bone.parent || Math.abs(angle) < 1e-4) return
  bone.parent.getWorldQuaternion(Q_PARENT)
  Q_ROT.setFromAxisAngle(axis, angle)
  // world' = Qrot * world  =>  local' = parent^-1 * Qrot * parent * local
  Q_DELTA.copy(Q_PARENT).invert().multiply(Q_ROT).multiply(Q_PARENT)
  bone.quaternion.premultiply(Q_DELTA)
}

// Lapisan prosedural menambah rotasi di atas hasil klip. AnimationMixer Three.js hanya menulis ke tulang jika nilai
// hasil campurannya berubah; pada track konstan (mis. perut dan leher yang diam sepanjang klip jalan) mixer
// berhenti menulis, sehingga rotasi tambahan menumpuk tiap frame dan badan terlipat. Karena itu, sebelum lapisan
// diterapkan, tulang yang tidak disentuh mixer sejak frame lalu dikembalikan ke pose klipnya.
interface LayerState {
  base: Quaternion // pose klip sebelum lapisan
  written: Quaternion // pose yang ditulis lapisan frame lalu
}

function beginLayer(bone: Object3D | null, state: Map<Object3D, LayerState>) {
  if (!bone) return
  let st = state.get(bone)
  if (!st) {
    st = { base: bone.quaternion.clone(), written: new Quaternion(NaN, NaN, NaN, NaN) }
    state.set(bone, st)
  }
  if (bone.quaternion.equals(st.written)) bone.quaternion.copy(st.base) // mixer tidak menulis: buang lapisan lama
  st.base.copy(bone.quaternion)
}

function endLayer(bone: Object3D | null, state: Map<Object3D, LayerState>) {
  const st = bone && state.get(bone)
  if (st) st.written.copy(bone.quaternion)
}

function pickWeighted(weights: number[], u: number): number {
  let acc = 0
  for (let i = 0; i < weights.length; i++) {
    acc += weights[i]
    if (u < acc) return i
  }
  return weights.length - 1
}

const isWalking = (clip: string) => clip === 'Walk' || clip === 'Stroll'

// ---- MS-1: gestur sekali-main dan wajah
const GESTURE_FADE_IN = 0.3 // detik; klip gestur mulai dan berakhir di pose berdiri, jadi peralihan cukup singkat
const GESTURE_FADE_OUT = 0.45
const FACE_STIFFNESS = 12 // otot wajah menyusul target (1/detik)
// LOD wajah: lebih jauh dari ini wajah tidak terbaca di layar, jadi bobot morph dibuat tepat 0 (shader three.js
// melewati morph berbobot 0). Gestur badan tetap dimainkan di jarak berapa pun.
const FACE_LOD_DIST = 14
const lodPos = new Vector3()
const HOLD_ATTACK = 0.25
const HOLD_RELEASE = 0.6
// Raut dasar per keadaan (lemah): orang yang bicara tampak terlibat, pendengar menyimak, yang berpikir mengernyit.
const BASE_MOOD: Partial<Record<AnimName, [Expression, number]>> = {
  talk: ['engaged', 0.55],
  listen: ['neutral_focus', 0.5],
  think: ['thinking', 0.8],
}

interface FaceTarget {
  mesh: Mesh
  index: number[] // indeks morph per kunci wajah (-1 bila mesh ini tidak punya kunci itu)
}

interface ActiveGesture {
  clip: string
  action: AnimationAction
  meta: GestureMeta | null
  reaction: Reaction
  ending: boolean
}

interface HeldExpression {
  expression: Expression
  intensity: number
  start: number // waktu simulasi
  until: number
}

/** Membaca string JSON dari extras glTF (userData). */
function readJson<T>(value: unknown): T | null {
  if (typeof value !== 'string') return null
  try {
    return JSON.parse(value) as T
  } catch {
    return null
  }
}
const isIdle = (clip: string) => IDLE_CLIPS.includes(clip)

/** Karakter berangka dari file .glb. Hanya dipasang jika file-nya ada (lihat Persona.tsx). */
export function CharacterModel({ agentId, url, anim, designSpeed }: Props) {
  const gltf = useGLTF(url)

  // Setiap orang memakai salinan sendiri dari model yang sama (aman untuk model berangka).
  const { root, scale, offsetY, speeds, bones, face } = useMemo(() => {
    const copy = cloneSkinned(gltf.scene) as Group
    const box = new Box3().setFromObject(copy)
    const size = box.getSize(new Vector3())
    // Tinggi asli tiap model dipertahankan (orang pendek tetap pendek): skala yang sama untuk semua,
    // dengan tinggi rata-rata 1,72 m menjadi CHARACTER_HEIGHT. Ditambah variasi kecil (+-3%).
    const factor = (size.y > 0 ? CHARACTER_HEIGHT / AVERAGE_MODEL_HEIGHT : 1) * (0.97 + 0.06 * unitFor(agentId, 'tinggi'))
    const tint = new Color('#ffffff').lerp(new Color(shirtColorFor(agentId)), OUTFIT_TINT)

    let walk = 1.1
    let stroll = 0.7
    // MS-1: metadata dari Blender (rig_character.py): kunci wajah, preset ekspresi, dan waktu tiap gestur.
    let keys: string[] = []
    let presets: Record<string, Record<string, number>> = {}
    let gestures: Record<string, GestureMeta> = {}
    copy.traverse((obj: Object3D) => {
      keys = readJson<string[]>(obj.userData?.agora_face_keys) ?? keys
      presets = readJson<Record<string, Record<string, number>>>(obj.userData?.agora_expressions) ?? presets
      gestures = readJson<Record<string, GestureMeta>>(obj.userData?.agora_gestures) ?? gestures
    })
    const faceTargets: FaceTarget[] = []
    copy.traverse((obj: Object3D) => {
      const m = obj as Mesh
      if (m.isMesh && m.morphTargetDictionary && m.morphTargetInfluences && keys.length) {
        const index = keys.map((k) => m.morphTargetDictionary![k] ?? -1)
        if (index.some((i) => i >= 0)) faceTargets.push({ mesh: m, index })
      }
    })
    copy.traverse((obj: Object3D) => {
      const w = obj.userData?.agora_walk_speed
      if (typeof w === 'number') walk = w
      const st = obj.userData?.agora_stroll_speed
      if (typeof st === 'number') stroll = st
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      mesh.castShadow = true
      mesh.raycast = () => {} // klik ditangani area bidik di Persona; raycast ke mesh berkulit mahal
      mesh.receiveShadow = true
      if ((mesh as SkinnedMesh).isSkinnedMesh) mesh.frustumCulled = false // batas kulit mengikuti rangka, bukan pose awal
      const original = mesh.material as MeshStandardMaterial
      fixTransparency(original)
      if (OUTFIT_MATERIAL.test(original.name)) {
        const own = original.clone()
        own.color.copy(tint)
        mesh.material = own
      }
    })
    const find = (name: string) => copy.getObjectByName(name) ?? null
    return {
      root: copy,
      scale: factor,
      offsetY: -box.min.y * factor,
      speeds: { walk: walk * factor, stroll: stroll * factor } as DesignSpeeds,
      bones: { Neck: find('Neck'), Head: find('Head'), Chest: find('Chest'), Spine: find('Spine') },
      face: { keys, presets, gestures, targets: faceTargets },
    }
  }, [gltf.scene, agentId])

  const { actions, mixer } = useAnimations(gltf.animations, root)
  // Hanya mode dev: mixer dibuka untuk alat audit (tests/tools/armaudit.mjs).
  if (import.meta.env.DEV) root.userData.agoraMixer = mixer
  const outer = useRef<Group>(null)
  const current = useRef<{ name: AnimName; clip: string } | null>(null)
  const idleUntil = useRef(0) // kapan variasi berdiri diganti
  const talkSince = useRef(0)
  const look = useRef(0) // arah pandang yang sedang diterapkan (rad, halus)
  const lean = useRef({ roll: 0, pitch: 0 })
  const layerState = useRef(new Map<Object3D, LayerState>()).current
  const blend = useRef(new Map<AnimationAction, number>()).current // bobot mentah tiap klip yang sedang dicampur
  const blendTarget = useRef<AnimationAction | null>(null)
  const fadeTime = useRef(FADE)
  const gesture = useRef<ActiveGesture | null>(null)
  const held = useRef<HeldExpression | null>(null)
  const faceNow = useRef(new Float32Array(face.keys.length)).current
  const faceGoal = useRef(new Float32Array(face.keys.length)).current
  const blink = useRef({ next: 1 + 4 * unitFor(agentId, 'kedip'), start: -1 })
  const realTime = useRef(0)
  if (import.meta.env.DEV) {
    // MS-1, hanya dev: tes e2e membaca siapa pemilik model, klip yang diputar, dan nilai otot wajah saat ini.
    root.userData.agoraAgent = agentId
    root.userData.agoraFace = { keys: face.keys, values: faceNow }
  }

  useEffect(() => {
    designSpeed.current = speeds
  }, [designSpeed, speeds])

  const action = (clip: string): AnimationAction | null => {
    for (let c: string | undefined = clip; c; c = FALLBACK[c]) if (actions[c]) return actions[c]
    return null
  }

  // Pose awal sebelum frame pertama digambar. Tanpa ini, karakter yang baru dimuat tampil beberapa frame dalam pose
  // diam rangka (A-pose, lengan terentang) sampai useFrame pertama memilih klip.
  // Saat dilepas (termasuk pasang-lepas-pasang StrictMode, yang membuat drei menghentikan semua klip), data campuran
  // dibersihkan agar pose awal dipasang lagi.
  useLayoutEffect(() => {
    const first = action('Idle')
    if (first) {
      first.reset().play()
      first.time = unitFor(agentId, 'fase-awal') * first.getClip().duration
      first.setEffectiveWeight(1)
      blend.set(first, 1)
      blendTarget.current = first
      current.current = null
      mixer.update(0)
    }
    return () => {
      blend.clear()
      blendTarget.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- sekali per model (mixer dan root tetap)
  }, [mixer, root])

  /** Klip untuk keadaan ini. Variasi berdiri dan bicara dipilih acak tetapi stabil per orang dan waktu. */
  const clipFor = (name: AnimName, time: number): string => {
    switch (name) {
      case 'walk':
        return 'Walk'
      case 'stroll':
        return 'Stroll'
      case 'turn':
        return 'TurnStep'
      case 'listen':
        return 'Listen'
      case 'think':
        return 'Think'
      case 'talk':
        return TALK_CLIPS[Math.floor(unitFor(agentId, 'bicara' + Math.floor(time / TALK_SWAP_SECONDS)) * TALK_CLIPS.length)]
      default:
        return IDLE_CLIPS[pickWeighted(IDLE_WEIGHTS, unitFor(agentId, 'idle' + Math.floor(time / 3)))]
    }
  }

  useFrame((state, realDelta) => {
    const dt = simClock.dt
    const time = simClock.time
    mixer.timeScale = simClock.speed // klip jalan, bicara, dan diam ikut dipercepat
    const s = anim.current
    const cur = current.current
    const moving = s.name === 'walk' || s.name === 'stroll' || s.name === 'turn'

    // ---- 0. MS-1: permintaan reaksi (gestur dan/atau ekspresi) dari pemicu yang bermakna.
    const req = takeReaction(agentId)
    if (req) {
      if (req.expression && (!req.gesture || req.hold)) {
        // ekspresi berdiri sendiri, atau ditahan lebih lama dari gesturnya
        held.current = { expression: req.expression, intensity: req.intensity ?? 1, start: time, until: time + (req.hold ?? 2.5) }
      }
      const clip = req.gesture ? GESTURE_CLIP[req.gesture] : null
      const act = clip ? actions[clip] : null
      const g = gesture.current
      // Gestur tidak diputar sambil berjalan (lengan dipakai mengayun); model lama tanpa klip G_* hanya berganti raut.
      const allowed = act && !moving && (!g || g.ending || (req.priority ?? 0) >= (g.reaction.priority ?? 0))
      if (act && allowed && !(g && !g.ending && g.clip === clip)) {
        act.setLoop(LoopOnce, 1)
        act.clampWhenFinished = true
        gesture.current = { clip: clip!, action: act, meta: face.gestures[clip!] ?? null, reaction: req, ending: false }
        if (!req.hold && req.expression) held.current = null
      } else if (!act && req.expression && !req.hold) {
        held.current = { expression: req.expression, intensity: req.intensity ?? 1, start: time, until: time + 2.5 }
      }
    }
    let g = gesture.current
    if (g && moving) {
      g.ending = true // mulai berjalan: gestur dibatalkan, campuran kembali ke klip jalan
    }
    if (g && !g.ending && g.action.time >= g.action.getClip().duration - GESTURE_FADE_OUT) g.ending = true
    if (g && g.ending && !blend.has(g.action)) {
      gesture.current = null
      g = null
    }

    // ---- 1. Pilih klip. Berdiri berganti variasi setelah satu-dua putaran; bicara berganti gestur tiap beberapa detik.
    let wanted: string
    if (!cur || cur.name !== s.name) wanted = clipFor(s.name, time)
    else if (s.name === 'idle' && time > idleUntil.current) wanted = clipFor('idle', time)
    else if (s.name === 'talk' && time - talkSince.current > TALK_SWAP_SECONDS) wanted = clipFor('talk', time)
    else wanted = cur.clip.startsWith('G_') ? clipFor(s.name, time) : cur.clip
    if (g && !g.ending) wanted = g.clip

    if (!cur || cur.clip !== wanted) {
      const next = action(wanted)
      const previous = cur ? action(cur.clip) : null
      if (next && next !== previous) {
        // Klip yang masih memudar (bobot > 0) dilanjutkan dari posisinya; hanya klip baru yang diatur ulang.
        // Klip gestur selalu diputar dari awal (antisipasi -> aksi -> tahan -> pemulihan).
        if (wanted.startsWith('G_')) {
          next.reset()
          next.play()
          if (!blend.has(next)) blend.set(next, 0)
        } else if (!blend.has(next)) {
          next.reset()
          next.setLoop(LoopRepeat, Infinity)
          next.clampWhenFinished = false
          if (previous && cur && isWalking(cur.clip) && isWalking(wanted)) {
            // Walk <-> Stroll: lanjutkan di fase langkah yang sama supaya kaki tidak melompat.
            next.time = (previous.time / previous.getClip().duration) * next.getClip().duration
          } else if (wanted !== 'TurnStep' && !isWalking(wanted)) {
            // Fase awal acak untuk klip berulang, supaya orang tidak bergerak serempak.
            next.time = unitFor(agentId, 'fase' + wanted + Math.floor(time)) * next.getClip().duration
          }
          next.play()
          blend.set(next, 0)
        }
        blendTarget.current = next
        fadeTime.current = wanted.startsWith('G_')
          ? GESTURE_FADE_IN
          : cur?.clip.startsWith('G_') && !moving
            ? GESTURE_FADE_OUT
            : !!cur && isIdle(cur.clip) && isIdle(wanted)
              ? IDLE_FADE
              : FADE
      }
      if (isIdle(wanted)) {
        const duration = action(wanted)?.getClip().duration ?? 4
        // satu putaran penuh, kadang dua, sebelum variasi diganti
        idleUntil.current = time + duration * (1 + Math.floor(unitFor(agentId, 'ulang' + Math.floor(time)) * 2))
      }
      if (wanted.startsWith('Talk')) talkSince.current = time
    }
    current.current = { name: s.name, clip: wanted }
    if (import.meta.env.DEV) root.userData.agoraClip = wanted // dibaca tes e2e

    // ---- 1b. Campur bobot klip. Total bobot SELALU 1: jika kurang, AnimationMixer mengisi sisanya dengan pose diam
    // rangka (A-pose, lengan terentang). fadeIn/fadeOut bawaan Three.js tidak menjamin itu saat keadaan berganti cepat
    // (klip lama memudar dari sisa bobotnya sementara klip baru mulai dari 0), sehingga lengan sempat terentang.
    const tgt = blendTarget.current
    if (tgt) {
      const step = dt / fadeTime.current
      let sum = 0
      for (const [a, w] of blend) {
        const nw = a === tgt ? Math.min(1, w + step) : Math.max(0, w - step)
        blend.set(a, nw)
        sum += nw
      }
      if (sum < 1e-6) {
        blend.set(tgt, 1) // klip pertama: langsung penuh
        sum = 1
      }
      for (const [a, w] of blend) {
        if (w <= 0 && a !== tgt) {
          a.stop()
          blend.delete(a)
        } else {
          a.enabled = true
          a.setEffectiveWeight(w / sum)
        }
      }
    }

    // ---- 2. Kecepatan putar klip mengikuti gerak sebenarnya agar telapak tidak meluncur.
    const act = action(wanted)
    if (act) {
      const ds = designSpeed.current
      if (s.name === 'walk') act.timeScale = Math.min(1.7, Math.max(0.5, s.speed / ds.walk))
      else if (s.name === 'stroll') act.timeScale = Math.min(1.7, Math.max(0.5, s.speed / ds.stroll))
      else if (s.name === 'turn') act.timeScale = Math.min(1.9, Math.max(0.6, Math.abs(s.turnRate) / 1.8))
      else if (wanted.startsWith('G_')) act.timeScale = 1 // tempo per karakter sudah dipanggang di klip
      else act.timeScale = 0.94 + 0.12 * unitFor(agentId, 'tempo')
    }

    // ---- 3. Lapisan prosedural di atas klip: kepala menoleh, badan condong mengikuti tikungan dan percepatan.
    const layered = [bones.Neck, bones.Head, bones.Chest, bones.Spine]
    for (const b of layered) beginLayer(b, layerState)
    const target = Math.max(-MAX_LOOK, Math.min(MAX_LOOK, s.lookYaw))
    look.current += (target - look.current) * (1 - Math.exp(-LOOK_STIFFNESS * dt))
    addWorldRotation(bones.Neck, UP, look.current * LOOK_SHARE.Neck)
    addWorldRotation(bones.Head, UP, look.current * LOOK_SHARE.Head)
    addWorldRotation(bones.Chest, UP, look.current * LOOK_SHARE.Chest)

    const kl = 1 - Math.exp(-LEAN_STIFFNESS * dt)
    lean.current.roll += (s.leanRoll - lean.current.roll) * kl
    lean.current.pitch += (s.leanPitch - lean.current.pitch) * kl
    const yaw = outer.current?.parent?.rotation.y ?? 0
    // Sumbu maju badan (f) dan sumbu putar condong-ke-depan (u x f), dari arah hadap. Roll positif = condong ke kiri
    // = berputar -f; pitch positif = condong ke depan = berputar u x f.
    AXIS.set(Math.sin(yaw), 0, Math.cos(yaw))
    addWorldRotation(bones.Spine, AXIS, -lean.current.roll)
    AXIS.set(Math.cos(yaw), 0, -Math.sin(yaw))
    addWorldRotation(bones.Spine, AXIS, lean.current.pitch)
    for (const b of layered) endLayer(b, layerState)

    // ---- 4. MS-1: wajah. Lapisan (dari bawah): raut dasar keadaan, ekspresi yang ditahan, ekspresi gestur; lalu
    // kedipan dan gerak rahang saat bicara. Tiap lapisan MENGGANTIKAN yang di bawahnya sesuai bobotnya (senyum dan
    // cemberut tidak dijumlahkan). Otot wajah menyusul target dengan lembut, tidak pernah melompat.
    const nk = face.keys.length
    if (nk && face.targets.length) {
      const rdt = Math.min(0.1, realDelta)
      realTime.current += rdt
      faceGoal.fill(0)
      const layer = (expression: Expression | undefined, w: number) => {
        if (!expression || w <= 0) return
        const preset = face.presets[expression] ?? {}
        for (let i = 0; i < nk; i++) faceGoal[i] = faceGoal[i] * (1 - w) + (preset[face.keys[i]] ?? 0) * w
      }
      const mood = BASE_MOOD[s.name]
      if (mood) layer(mood[0], mood[1])
      const h = held.current
      if (h) {
        if (time > h.until + HOLD_RELEASE) held.current = null
        else {
          const w = Math.min(1, (time - h.start) / HOLD_ATTACK) * Math.min(1, Math.max(0, (h.until + HOLD_RELEASE - time) / HOLD_RELEASE))
          layer(h.expression, w * h.intensity)
        }
      }
      const ga = gesture.current
      if (ga && ga.meta) {
        const w = faceEnvelope(ga.action.time, ga.meta) * (ga.reaction.intensity ?? 1) * (ga.meta.intensity ?? 1)
        layer(ga.reaction.expression ?? ga.meta.face, ga.ending && !blend.has(ga.action) ? 0 : w)
      }
      const iBlink = face.keys.indexOf('Blink')
      const iJaw = face.keys.indexOf('JawOpen')
      const iWide = face.keys.indexOf('EyeWide')
      // Kedipan: tiap 2-6 detik (waktu nyata), 0,16 detik; mata yang terbelalak berkedip lebih jarang.
      const bl = blink.current
      const rt = realTime.current
      if (rt > bl.next) {
        bl.start = rt
        bl.next = rt + 2 + 4 * Math.random() + (iWide >= 0 && faceGoal[iWide] > 0.5 ? 2 : 0)
      }
      if (iBlink >= 0 && bl.start >= 0 && rt - bl.start < 0.16) {
        faceGoal[iBlink] = Math.max(faceGoal[iBlink], Math.sin((Math.PI * (rt - bl.start)) / 0.16))
      }
      if (iJaw >= 0 && s.name === 'talk') {
        // suku kata: dua gelombang tak sebanding, jadi mulut tidak membuka-tutup seperti metronom
        const syl = 0.5 + 0.5 * Math.sin(time * 11.3 + 1.7) * Math.sin(time * 4.1)
        faceGoal[iJaw] = Math.max(faceGoal[iJaw], 0.05 + 0.22 * syl)
      }
      const far = root.getWorldPosition(lodPos).distanceTo(state.camera.position) > FACE_LOD_DIST
      if (far) faceGoal.fill(0)
      const kf = 1 - Math.exp(-FACE_STIFFNESS * rdt)
      for (let i = 0; i < nk; i++) {
        // kedipan perlu cepat; selain itu menyusul lembut
        const k = i === iBlink ? 1 - Math.exp(-40 * rdt) : kf
        faceNow[i] += (faceGoal[i] - faceNow[i]) * k
        if (far && faceNow[i] < 0.004) faceNow[i] = 0
      }
      for (const t of face.targets) {
        const inf = t.mesh.morphTargetInfluences!
        for (let i = 0; i < nk; i++) if (t.index[i] >= 0) inf[t.index[i]] = faceNow[i]
      }
    }
  })

  return (
    <group ref={outer} scale={scale} position={[0, offsetY, 0]}>
      <primitive object={root} />
    </group>
  )
}
