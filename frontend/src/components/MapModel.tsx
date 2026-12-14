import { Suspense, useEffect, useLayoutEffect, useMemo, useState } from 'react'
import { useFrame } from '@react-three/fiber'
import { useGLTF } from '@react-three/drei'
import { Mesh, type Object3D } from 'three'
import { MODEL_URLS, useModelAvailable } from './models'
import { MAP_THEME } from '../lib/mapTheme'
import { reportMapError, useNav } from '../lib/navigation'
import { buildGroundMask } from '../lib/groundMask'
import { mapTime, patchMapMaterial } from '../lib/mapShading'
import { GrassField } from './GrassField'
import { CloudSea } from './CloudSea'
import { ProceduralMap } from './ProceduralMap'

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

// Map tema selain desa: tampil apa adanya dengan bayangan, tanpa kebun, rumput, dan shader alam.
function ThemeMapGlb() {
  const { scene } = useGLTF(MODEL_URLS.map)
  useLayoutEffect(() => {
    scene.updateMatrixWorld(true)
    scene.traverse((obj) => {
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      mesh.receiveShadow = true
      mesh.castShadow = mesh.name !== 'Floor' // lantai hanya menerima bayangan
    })
  }, [scene])
  return <primitive object={scene} />
}

function MapGlb() {
  const { scene } = useGLTF(MODEL_URLS.map)
  const nav = useNav()
  const hasGarden = useModelAvailable(MODEL_URLS.garden)
  const [garden, setGarden] = useState<Object3D | null>(null)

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

  // Mask rumput dihitung ulang setelah kebun dimuat, supaya rumput tidak menembus bedeng.
  const mask = useMemo(() => {
    scene.updateMatrixWorld(true)
    return buildGroundMask(scene, garden)
  }, [scene, garden])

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
      {mask && nav && <GrassField mask={mask} nav={nav} />}
    </>
  )
}

/**
 * Map dari file .glb jika ada, kalau tidak bidang hijau datar. Map prosedural (denah AI) dibangun tanpa .glb.
 * Awan di bawah pulau selalu ada.
 */
export function MapModel() {
  if (MAP_THEME.procedural) {
    return (
      <>
        <CloudSea />
        <ProceduralMap />
      </>
    )
  }
  return <GlbMapModel />
}

function GlbMapModel() {
  const hasMap = useModelAvailable(MODEL_URLS.map)
  useEffect(() => {
    if (hasMap === false && !MAP_THEME.village) reportMapError(`Model map "${MAP_THEME.id}" tidak ditemukan (${MODEL_URLS.map}).`)
  }, [hasMap])
  return (
    <>
      <CloudSea />
      {hasMap ? (
        <Suspense fallback={<FlatGround />}>
          {MAP_THEME.village ? <MapGlb /> : <ThemeMapGlb />}
        </Suspense>
      ) : (
        <FlatGround />
      )}
    </>
  )
}
