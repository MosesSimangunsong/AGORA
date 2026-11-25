import { useEffect, useMemo, useRef, type RefObject } from 'react'
import { useFrame } from '@react-three/fiber'
import { useAnimations, useGLTF } from '@react-three/drei'
import { Box3, Color, DoubleSide, FrontSide, Group, Mesh, MeshStandardMaterial, Object3D, SkinnedMesh, Vector3 } from 'three'
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js'
import type { AnimName, AnimState } from '../lib/crowd'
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
const FADE = 0.25 // detik pindah antar animasi
const AVERAGE_MODEL_HEIGHT = 1.72 // tinggi model MPFB rata-rata (meter)

// Nama klip di GLB (dibuat oleh assets/blender/character-rig/rig_character.py).
const CLIP: Record<AnimName, string> = {
  idle: 'Idle',
  walk: 'Walk',
  talk: 'Talk',
  listen: 'Listen',
  think: 'Think',
}

interface Props {
  agentId: string
  url: string // file model karakter (/models/person<N>.glb)
  anim: RefObject<AnimState>
  /** Diisi saat model dimuat: kecepatan jalan rancangan klip Walk dalam satuan dunia. */
  designSpeed: RefObject<number>
}

/** Karakter berangka dari file .glb. Hanya dipasang jika file-nya ada (lihat Persona.tsx). */
export function CharacterModel({ agentId, url, anim, designSpeed }: Props) {
  const gltf = useGLTF(url)

  // Setiap orang memakai salinan sendiri dari model yang sama (aman untuk model berangka).
  const { root, scale, offsetY, walkSpeed } = useMemo(() => {
    const copy = cloneSkinned(gltf.scene) as Group
    const box = new Box3().setFromObject(copy)
    const size = box.getSize(new Vector3())
    // Tinggi asli tiap model dipertahankan (orang pendek tetap pendek): skala yang sama untuk semua,
    // dengan tinggi rata-rata 1,72 m menjadi CHARACTER_HEIGHT. Ditambah variasi kecil (+-3%).
    const factor = (size.y > 0 ? CHARACTER_HEIGHT / AVERAGE_MODEL_HEIGHT : 1) * (0.97 + 0.06 * unitFor(agentId, 'tinggi'))
    const tint = new Color('#ffffff').lerp(new Color(shirtColorFor(agentId)), OUTFIT_TINT)

    let designed = 1.1
    copy.traverse((obj: Object3D) => {
      const speed = obj.userData?.agora_walk_speed
      if (typeof speed === 'number') designed = speed
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      mesh.castShadow = true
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
    return { root: copy, scale: factor, offsetY: -box.min.y * factor, walkSpeed: designed * factor }
  }, [gltf.scene, agentId])

  const { actions } = useAnimations(gltf.animations, root)
  const current = useRef<AnimName | null>(null)

  useEffect(() => {
    designSpeed.current = walkSpeed
  }, [designSpeed, walkSpeed])

  useFrame(() => {
    const state = anim.current
    if (state.name !== current.current) {
      const next = actions[CLIP[state.name]]
      const previous = current.current ? actions[CLIP[current.current]] : null
      if (next) {
        next.reset()
        // Fase awal acak untuk klip berulang yang dimulai dari nol, supaya orang tidak bergerak serempak.
        if (!previous) next.time = unitFor(agentId, 'fase') * next.getClip().duration
        next.setEffectiveWeight(1).fadeIn(FADE).play()
        previous?.fadeOut(FADE)
        current.current = state.name
      }
    }
    // Langkah kaki mengikuti kecepatan gerak sebenarnya agar telapak tidak meluncur.
    const walk = actions[CLIP.walk]
    if (walk && current.current === 'walk') {
      walk.timeScale = state.turning ? 0.6 : Math.min(1.6, Math.max(0.4, state.speed / walkSpeed))
    }
  })

  return (
    <group scale={scale} position={[0, offsetY, 0]}>
      <primitive object={root} />
    </group>
  )
}
