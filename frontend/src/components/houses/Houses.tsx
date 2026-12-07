import { Suspense, useEffect, useLayoutEffect } from 'react'
import { useGLTF } from '@react-three/drei'
import type { Mesh, Object3D } from 'three'
import { useModelAvailable } from '../models'
import manifest from './houses.json'

// Rumah-rumah desa dari assets/blender/houses (satu GLB per rumah, tekstur PBR). Posisi dan putaran tiap rumah
// ditulis build.py ke houses.json; slot yang sama di map.glb hanya berisi rintangan (tanpa geometri rumah lama),
// jadi navigasi agen tetap memakai rintangan di map.json. Mesh bernama Foundation_* dipakai untuk mengosongkan
// rumput 3D di bawah rumah (lihat lib/groundMask.ts).

export interface HouseEntry {
  id: string
  url: string
  position: [number, number, number]
  rotationY: number
}

export const HOUSES = manifest.houses as unknown as HouseEntry[]

function HouseGlb({ house, onReady }: { house: HouseEntry; onReady: (id: string, scene: Object3D) => void }) {
  const { scene } = useGLTF(house.url)
  useLayoutEffect(() => {
    scene.traverse((obj) => {
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      mesh.castShadow = true
      mesh.receiveShadow = true
    })
  }, [scene])
  useEffect(() => {
    // Hitung matriks dunia dari akar (termasuk posisi + putaran grup induk) sebelum dipakai mask rumput.
    scene.updateWorldMatrix(true, true)
    onReady(house.id, scene)
  }, [scene, house.id, onReady])
  return <primitive object={scene} />
}

function House({ house, onReady }: { house: HouseEntry; onReady: (id: string, scene: Object3D) => void }) {
  const available = useModelAvailable(house.url)
  if (!available) return null
  return (
    <group name={`house_${house.id}`} position={house.position} rotation={[0, house.rotationY, 0]}>
      <Suspense fallback={null}>
        <HouseGlb house={house} onReady={onReady} />
      </Suspense>
    </group>
  )
}

/** Semua rumah dari houses.json. `onReady` dipanggil per rumah setelah modelnya dimuat. */
export function Houses({ onReady }: { onReady: (id: string, scene: Object3D) => void }) {
  return (
    <>
      {HOUSES.map((house) => (
        <House key={house.id} house={house} onReady={onReady} />
      ))}
    </>
  )
}
