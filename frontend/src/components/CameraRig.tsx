import { useEffect, useRef } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { MapControls } from '@react-three/drei'
import type { MapControls as MapControlsImpl } from 'three-stdlib'
import { MOUSE, TOUCH } from 'three'
import { useSimulation } from '../store'
import { crowd } from '../lib/crowd'
import { useNav } from '../lib/navigation'
import { MAP_THEME } from '../lib/mapTheme'

const MARGIN = 2 // titik pandang boleh sedikit melewati tepi area jalan
const FOLLOW_SPEED = 4 // seberapa cepat kamera menyusul orang yang diikuti
// Ukuran pulau map prosedural luar ruangan (backend/app/world.py HALF_W, HALF_D), patokan jarak kamera awal.
const ISLAND_HALF_WIDTH = 34
const ISLAND_HALF_DEPTH = 28
const CLOSEST_FIT = 0.22 // ruangan kecil dari foto (sekitar 10 m): kamera sekitar 22 m dari titik pandang

/**
 * Kamera ala strategi (seperti Clash of Clans): geser bebas ke seluruh map, bukan berputar mengelilingi satu titik.
 *  - seret kiri / satu jari: geser di atas tanah
 *  - roda mouse / cubit: zoom ke arah kursor
 *  - seret kanan / dua jari: putar dan miringkan
 *  - tombol panah: geser
 * Titik pandang dibatasi di dalam map dan kamera tidak bisa masuk ke bawah tanah.
 */
export function CameraRig() {
  const controls = useRef<MapControlsImpl>(null)
  const camera = useThree((s) => s.camera)
  const gl = useThree((s) => s.gl)
  const nav = useNav()

  // Tombol panah menggeser kamera.
  useEffect(() => {
    const c = controls.current
    if (!c) return
    c.listenToKeyEvents(window as unknown as HTMLElement)
    c.keyPanSpeed = 14
    return () => c.stopListenToKeyEvents()
  }, [])

  // Pengguna mulai menyeret: berhenti mengikuti.
  useEffect(() => {
    const c = controls.current
    if (!c) return
    const stop = () => {
      if (useSimulation.getState().following) useSimulation.getState().setFollowing(false)
    }
    c.addEventListener('start', stop)
    return () => c.removeEventListener('start', stop)
  }, [])

  useEffect(() => {
    gl.domElement.style.touchAction = 'none'
  }, [gl])

  // Map prosedural yang lebih kecil dari pulau penuh (ruangan dalam gedung): kamera awal mendekat seimbang,
  // arah pandangnya tetap. Sekali saja per map, sebelum pengguna sempat menggeser.
  const fitted = useRef(false)
  useEffect(() => {
    const c = controls.current
    if (!c || !nav || fitted.current || !MAP_THEME.procedural) return
    fitted.current = true
    const k = Math.max(nav.halfWidth / ISLAND_HALF_WIDTH, nav.halfDepth / ISLAND_HALF_DEPTH)
    if (k >= 1) return
    camera.position.sub(c.target).multiplyScalar(Math.max(k * 1.25, CLOSEST_FIT)).add(c.target)
    c.update()
  }, [nav, camera])

  useFrame((_, delta) => {
    const c = controls.current
    if (!c) return
    const { following, selectedId } = useSimulation.getState()
    if (following && selectedId) {
      const e = crowd.get(selectedId)
      if (e) {
        // Titik pandang dan kamera digeser sama besar supaya sudut dan jarak pandang tidak berubah.
        const k = Math.min(1, delta * FOLLOW_SPEED)
        const dx = (e.x - c.target.x) * k
        const dz = (e.z - c.target.z) * k
        c.target.x += dx
        c.target.z += dz
        camera.position.x += dx
        camera.position.z += dz
      }
    }
    if (nav) {
      // Batasi titik pandang; kamera ikut bergeser sebesar koreksinya.
      const lx = nav.halfWidth + MARGIN
      const lz = nav.halfDepth + MARGIN
      const nx = Math.max(-lx, Math.min(lx, c.target.x))
      const nz = Math.max(-lz, Math.min(lz, c.target.z))
      if (nx !== c.target.x || nz !== c.target.z) {
        camera.position.x += nx - c.target.x
        camera.position.z += nz - c.target.z
        c.target.x = nx
        c.target.z = nz
      }
    }
  })

  return (
    <MapControls
      ref={controls}
      makeDefault
      screenSpacePanning={false} // geser sejajar tanah, bukan sejajar layar
      zoomToCursor
      enableDamping
      dampingFactor={0.12}
      minDistance={6}
      maxDistance={120}
      minPolarAngle={0.35}
      maxPolarAngle={Math.PI / 2.15}
      mouseButtons={{ LEFT: MOUSE.PAN, MIDDLE: MOUSE.DOLLY, RIGHT: MOUSE.ROTATE }}
      touches={{ ONE: TOUCH.PAN, TWO: TOUCH.DOLLY_ROTATE }}
    />
  )
}
