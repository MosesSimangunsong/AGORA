import {
  BackSide, BufferAttribute, Color, Mesh, MeshBasicMaterial, PMREMGenerator, Scene, SphereGeometry, Vector3,
  type WebGLRenderer,
} from 'three'
import lighting from './lighting.json'

// Environment map langit senja (pantulan untuk material logam dan mengilap). Tanpa ini krom/stainless hanya
// memantulkan matahari dan tampil hampir hitam. Dipakai components/Lighting.tsx dan viewer uji
// tests/tools/glb-viewer.js, jadi aset diuji dengan pantulan yang sama seperti di dunia.

/** Warna langit senja (sRGB), sama dengan langit latar SunsetSky. */
export const SKY = { zenith: '#3a4a8c', mid: '#d98a6a', horizon: '#ffb36b', glow: '#ff8a3a', top: '#6d5aa8' }
/** Kekuatan environment (scene.environmentIntensity). */
export const ENV_GAIN = 0.5
/** Pengali hemisphereLight saat environment aktif: environment juga menambah cahaya difus langit,
 *  jadi hemisphere dikurangi agar kecerahan map tetap mendekati render Blender. */
export const HEMI_WITH_ENV = 0.8

export const SUN_DIR = new Vector3(...(lighting.sun.direction as [number, number, number])).normalize()

const smooth = (a: number, b: number, x: number) => {
  const t = Math.min(Math.max((x - a) / (b - a), 0), 1)
  return t * t * (3 - 2 * t)
}

/** Kubah langit (warna per vertex: tanah hangat, cakrawala jingga, zenit biru, pendar arah matahari) yang
 *  diubah PMREM menjadi tekstur environment. Matahari sendiri tetap dari directionalLight. */
export function createSkyEnvironment(gl: WebGLRenderer) {
  const geo = new SphereGeometry(10, 64, 32)
  const pos = geo.attributes.position
  const col = new Float32Array(pos.count * 3)
  const [zenith, mid, horizon, glow] = [SKY.zenith, SKY.mid, SKY.horizon, SKY.glow].map((c) => new Color(c))
  const b = lighting.bounce.color
  const ground = new Color().setRGB(b[0], b[1], b[2]).multiplyScalar(0.3)
  const d = new Vector3()
  const c = new Color()
  for (let i = 0; i < pos.count; i++) {
    d.fromBufferAttribute(pos, i).normalize()
    if (d.y < 0) c.copy(horizon).multiplyScalar(0.85).lerp(ground, smooth(0, -0.25, d.y))
    else c.copy(horizon).lerp(mid, smooth(0, 0.28, d.y)).lerp(zenith, smooth(0.18, 0.85, d.y))
    c.add(glow.clone().multiplyScalar(0.55 * Math.max(d.dot(SUN_DIR), 0) ** 6))
    c.toArray(col, i * 3)
  }
  geo.setAttribute('color', new BufferAttribute(col, 3))
  const mat = new MeshBasicMaterial({ vertexColors: true, side: BackSide })
  const envScene = new Scene()
  envScene.add(new Mesh(geo, mat))
  const pmrem = new PMREMGenerator(gl)
  const target = pmrem.fromScene(envScene, 0.02)
  pmrem.dispose()
  geo.dispose()
  mat.dispose()
  return target
}
