import { useEffect, useLayoutEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { useAnimations, useGLTF } from '@react-three/drei'
import {
  Box3,
  Color,
  DoubleSide,
  FrontSide,
  Group,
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
  material.side = cutout ? DoubleSide : FrontSide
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
const isIdle = (clip: string) => IDLE_CLIPS.includes(clip)

/** Karakter berangka dari file .glb. Hanya dipasang jika file-nya ada (lihat Persona.tsx). */
export function CharacterModel({ agentId, url, anim, designSpeed }: Props) {
  const gltf = useGLTF(url)

  // Setiap orang memakai salinan sendiri dari model yang sama (aman untuk model berangka).
  const { root, scale, offsetY, speeds, bones } = useMemo(() => {
    const copy = cloneSkinned(gltf.scene) as Group
    const box = new Box3().setFromObject(copy)
    const size = box.getSize(new Vector3())
    // Tinggi asli tiap model dipertahankan (orang pendek tetap pendek): skala yang sama untuk semua,
    // dengan tinggi rata-rata 1,72 m menjadi CHARACTER_HEIGHT. Ditambah variasi kecil (+-3%).
    const factor = (size.y > 0 ? CHARACTER_HEIGHT / AVERAGE_MODEL_HEIGHT : 1) * (0.97 + 0.06 * unitFor(agentId, 'tinggi'))
    const tint = new Color('#ffffff').lerp(new Color(shirtColorFor(agentId)), OUTFIT_TINT)

    let walk = 1.1
    let stroll = 0.7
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

  useFrame(() => {
    const dt = simClock.dt
    const time = simClock.time
    mixer.timeScale = simClock.speed // klip jalan, bicara, dan diam ikut dipercepat
    const s = anim.current
    const cur = current.current

    // ---- 1. Pilih klip. Berdiri berganti variasi setelah satu-dua putaran; bicara berganti gestur tiap beberapa detik.
    let wanted: string
    if (!cur || cur.name !== s.name) wanted = clipFor(s.name, time)
    else if (s.name === 'idle' && time > idleUntil.current) wanted = clipFor('idle', time)
    else if (s.name === 'talk' && time - talkSince.current > TALK_SWAP_SECONDS) wanted = clipFor('talk', time)
    else wanted = cur.clip

    if (!cur || cur.clip !== wanted) {
      const next = action(wanted)
      const previous = cur ? action(cur.clip) : null
      if (next && next !== previous) {
        // Klip yang masih memudar (bobot > 0) dilanjutkan dari posisinya; hanya klip baru yang diatur ulang.
        if (!blend.has(next)) {
          next.reset()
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
        fadeTime.current = !!cur && isIdle(cur.clip) && isIdle(wanted) ? IDLE_FADE : FADE
      }
      if (isIdle(wanted)) {
        const duration = action(wanted)?.getClip().duration ?? 4
        // satu putaran penuh, kadang dua, sebelum variasi diganti
        idleUntil.current = time + duration * (1 + Math.floor(unitFor(agentId, 'ulang' + Math.floor(time)) * 2))
      }
      if (wanted.startsWith('Talk')) talkSince.current = time
    }
    current.current = { name: s.name, clip: wanted }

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
  })

  return (
    <group ref={outer} scale={scale} position={[0, offsetY, 0]}>
      <primitive object={root} />
    </group>
  )
}
