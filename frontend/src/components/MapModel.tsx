import { Suspense, useCallback, useLayoutEffect, useMemo, useState } from 'react'
import { useFrame } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'
import { Mesh, type Object3D } from 'three'
import { MODEL_URLS, useModelAvailable } from './models'
import { useNav } from '../lib/navigation'
import { buildGroundMask } from '../lib/groundMask'
import { mapTime, patchMapMaterial } from '../lib/mapShading'
import { GrassField } from './GrassField'
import { CloudSea } from './CloudSea'
import { Houses } from './houses/Houses'

// Cadangan jika map.glb belum ada: bidang hijau datar.
function FlatGround() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[60, 60]} />
      <meshStandardMaterial color="#7fa36b" />
    </mesh>
  )
}

// Kebun sayur (garden.glb) sudah berada di koordinat map; cukup ditambahkan apa adanya.
function GardenGlb({ onReady }: { onReady: (scene: Object3D) => void }) {
  const { scene } = useGLTF(MODEL_URLS.garden)
  useLayoutEffect(() => {
    scene.traverse((obj) => {
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      mesh.receiveShadow = true
      mesh.castShadow = true
    })
    scene.updateMatrixWorld(true)
    onReady(scene)
  }, [scene, onReady])
  return <primitive object={scene} />
}

function MapGlb() {
  const { scene } = useGLTF(MODEL_URLS.map)
  const nav = useNav()
  const hasGarden = useModelAvailable(MODEL_URLS.garden)
  const [garden, setGarden] = useState<Object3D | null>(null)
  const [houses, setHouses] = useState<Record<string, Object3D>>({})
  const onHouse = useCallback((id: string, house: Object3D) => setHouses((prev) => ({ ...prev, [id]: house })), [])

  useLayoutEffect(() => {
    scene.updateMatrixWorld(true)
    scene.traverse((obj) => {
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      mesh.receiveShadow = true
      mesh.castShadow = true // rumah, pohon, dan kios melempar bayangan ke tanah
      for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) patchMapMaterial(material)
    })
  }, [scene])

  // Mask rumput dihitung ulang setiap kebun atau rumah selesai dimuat, supaya rumput tidak menembus bedeng dan lantai rumah.
  const mask = useMemo(() => {
    scene.updateMatrixWorld(true)
    return buildGroundMask(scene, [garden, ...Object.values(houses)])
  }, [scene, garden, houses])

  useFrame((state) => {
    mapTime.value = state.clock.elapsedTime
  })

  return (
    <>
      <primitive object={scene} />
      {hasGarden && (
        <Suspense fallback={null}>
          <GardenGlb onReady={setGarden} />
        </Suspense>
      )}
      <Houses onReady={onHouse} />
      {mask && nav && <GrassField mask={mask} nav={nav} />}
    </>
  )
}

/** Map dari file .glb jika ada, kalau tidak bidang hijau datar. Awan di bawah pulau selalu ada. */
export function MapModel() {
  const hasMap = useModelAvailable(MODEL_URLS.map)
  return (
    <>
      <CloudSea />
      {hasMap ? (
        <Suspense fallback={<FlatGround />}>
          <MapGlb />
        </Suspense>
      ) : (
        <FlatGround />
      )}
    </>
  )
}
