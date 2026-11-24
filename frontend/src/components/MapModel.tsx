import { Suspense, useEffect } from 'react'
import { useGLTF } from '@react-three/drei'
import { Mesh } from 'three'
import { MODEL_URLS, useModelAvailable } from './models'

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
  useEffect(() => {
    scene.traverse((obj) => {
      const mesh = obj as Mesh
      if (mesh.isMesh) {
        mesh.receiveShadow = true
        mesh.castShadow = true // rumah, pohon, dan kios melempar bayangan ke tanah
      }
    })
  }, [scene])
  return <primitive object={scene} />
}

/** Map dari file .glb jika ada, kalau tidak bidang hijau datar. */
export function MapModel() {
  const hasMap = useModelAvailable(MODEL_URLS.map)
  return hasMap ? (
    <Suspense fallback={<FlatGround />}>
      <MapGlb />
    </Suspense>
  ) : (
    <FlatGround />
  )
}
