import { Suspense, useLayoutEffect, useState } from 'react'
import { useFrame } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'
import { Mesh } from 'three'
import { MODEL_URLS, useModelAvailable } from './models'
import { useNav } from '../lib/navigation'
import { buildGroundMask, type GroundMask } from '../lib/groundMask'
import { mapTime, patchMapMaterial } from '../lib/mapShading'
import { GrassField } from './GrassField'
import { CloudSea } from './CloudSea'

// Cadangan jika map.glb belum ada: bidang hijau datar.
function FlatGround() {
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[60, 60]} />
      <meshStandardMaterial color="#7fa36b" />
    </mesh>
  )
}

function MapGlb() {
  const { scene } = useGLTF(MODEL_URLS.map)
  const nav = useNav()
  const [mask, setMask] = useState<GroundMask | null>(null)

  useLayoutEffect(() => {
    scene.updateMatrixWorld(true)
    scene.traverse((obj) => {
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      mesh.receiveShadow = true
      mesh.castShadow = true // rumah, pohon, dan kios melempar bayangan ke tanah
      for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) patchMapMaterial(material)
    })
    setMask(buildGroundMask(scene))
  }, [scene])

  useFrame((state) => {
    mapTime.value = state.clock.elapsedTime
  })

  return (
    <>
      <primitive object={scene} />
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
