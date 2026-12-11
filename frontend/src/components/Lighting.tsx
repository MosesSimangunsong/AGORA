import { useEffect, useMemo } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { BackSide, Color, Vector2 } from 'three'
import { Bloom, EffectComposer, HueSaturation, SMAA, ToneMapping, Vignette } from '@react-three/postprocessing'
import { ToneMappingMode } from 'postprocessing'
import lighting from '../lib/lighting.json'
import { NOISE_GLSL } from '../lib/mapShading'
import { createSkyEnvironment, ENV_GAIN, HEMI_WITH_ENV, SKY, SUN_DIR } from '../lib/skyEnvironment'

// Suasana sore yang hangat (golden hour). Semua angka berasal dari Blender:
// assets/blender/map-generator/lighting.py menulis lib/lighting.json, jadi ubah di sana, bukan di sini.

// Efek layar (bloom, tone mapping, vinyet) bisa dimatikan lewat alamat ?fx=off untuk perangkat lemah atau debugging.
const EFFECTS = new URLSearchParams(window.location.search).get('fx') !== 'off'
const SUN_DISTANCE = 110
// Angka Blender (watt/m2) ke intensitas Three.js; dicocokkan dengan mata terhadap render Blender.
const SUN_GAIN = 0.95
const SKY_GAIN = 3.2
// Environment map langit (lib/skyEnvironment.ts) untuk pantulan logam. ?env=off mematikannya (untuk membandingkan).
const ENV = new URLSearchParams(window.location.search).get('env') !== 'off'
// Warna dari Blender ditulis linear; setRGB tanpa ruang warna memakai ruang linear Three.js juga.
const lin = (c: number[]) => new Color().setRGB(c[0], c[1], c[2])

// Langit senja: gradasi dari cakrawala jingga ke biru keunguan, dengan pendar di sisi matahari.
const SKY_VERTEX = /* glsl */ `
  varying vec3 vDir;
  void main() {
    vDir = normalize(position);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`
const SKY_FRAGMENT = /* glsl */ `
  varying vec3 vDir;
  uniform vec3 sunDir;
  uniform vec3 zenith;
  uniform vec3 mid;
  uniform vec3 horizon;
  uniform vec3 glow;
  uniform vec3 top;
  uniform vec2 res;
  uniform float t;
  ${NOISE_GLSL}
  void main() {
    vec3 d = normalize(vDir);
    float h = clamp(d.y, -0.2, 1.0);
    vec3 col = mix(horizon, mid, smoothstep(0.0, 0.28, h));
    col = mix(col, zenith, smoothstep(0.18, 0.85, h));
    // Kamera menatap ke bawah, jadi yang tampak hanya pita langit dekat cakrawala. Gradasi senja tambahan mengikuti
    // tinggi layar: emas hangat di bawah, jingga muda ke rose dan ungu lembut di atas.
    float v = gl_FragCoord.y / res.y;
    col = mix(col, mix(mid, top, smoothstep(0.55, 1.0, v)), smoothstep(0.35, 0.95, v) * 0.85);
    float s = max(dot(d, sunDir), 0.0);
    // Awan tipis di langit: lapisan datar yang diproyeksikan dari arah pandang, terang di sisi matahari, ungu di sisi lain.
    {
      vec2 cp = d.xz / (max(d.y, 0.0) + 0.22) * 0.9 + vec2(t * 0.004, 0.0);
      float c1 = fbm(cp * 1.3);
      float c2 = fbm(cp * 4.0 + 5.0);
      float cloud = smoothstep(0.50, 0.78, c1 * 0.8 + c2 * 0.3) * smoothstep(-0.02, 0.25, d.y);
      vec3 cloudCol = mix(vec3(0.58, 0.34, 0.5), vec3(1.0, 0.7, 0.42), clamp(0.35 + 0.9 * s + 0.4 * c2, 0.0, 1.0));
      col = mix(col, cloudCol, cloud * 0.85);
    }
    col += glow * (0.55 * pow(s, 6.0) + 0.9 * pow(s, 40.0));
    col += vec3(1.0, 0.85, 0.6) * smoothstep(0.9993, 0.9998, s) * 1.6; // piringan matahari
    // Bawah cakrawala memudar ke kabut agar tepi pulau tidak bertemu garis tajam.
    col = mix(col, horizon * 0.85, smoothstep(0.0, -0.2, d.y));
    gl_FragColor = vec4(col, 1.0);
    #include <colorspace_fragment>
  }
`

function SunsetSky() {
  const size = useThree((s) => s.size)
  const dpr = useThree((s) => s.viewport.dpr)
  const uniforms = useMemo(
    () => ({
      t: { value: 0 },
      top: { value: new Color(SKY.top) },
      res: { value: new Vector2(1, 1) },
      sunDir: { value: SUN_DIR.clone() },
      zenith: { value: new Color(SKY.zenith) },
      mid: { value: new Color(SKY.mid) },
      horizon: { value: new Color(SKY.horizon) },
      glow: { value: new Color(SKY.glow) },
    }),
    [],
  )
  uniforms.res.value.set(size.width * dpr, size.height * dpr)
  useFrame((state) => {
    uniforms.t.value = state.clock.elapsedTime
  })
  return (
    <mesh renderOrder={-1} frustumCulled={false}>
      <sphereGeometry args={[480, 32, 24]} />
      <shaderMaterial
        vertexShader={SKY_VERTEX}
        fragmentShader={SKY_FRAGMENT}
        uniforms={uniforms}
        side={BackSide}
        depthWrite={false}
        fog={false}
        toneMapped={false}
      />
    </mesh>
  )
}

/** Pasang environment langit senja (lib/skyEnvironment.ts) sebagai scene.environment, sekali. */
function SkyEnvironment() {
  const gl = useThree((s) => s.gl)
  const get = useThree((s) => s.get)
  useEffect(() => {
    const scene = get().scene
    const target = createSkyEnvironment(gl)
    scene.environment = target.texture
    scene.environmentIntensity = ENV_GAIN
    return () => {
      if (scene.environment === target.texture) scene.environment = null
      target.dispose()
    }
  }, [gl, get])
  return null
}

/** Matahari rendah, cahaya langit dan pantulan hangat, kabut senja, langit, serta grading warna. */
export function Lighting() {
  const sunPosition = SUN_DIR.clone().multiplyScalar(SUN_DISTANCE).toArray()
  return (
    <>
      <color attach="background" args={[lin(lighting.fog.color)]} />
      <fog attach="fog" args={[lin(lighting.fog.color), 140, 520]} />
      <SunsetSky />
      {ENV && <SkyEnvironment />}
      {/* Cahaya langit: atas biru ungu lembut, bawah pantulan hangat dari rumput dan tanah. */}
      <hemisphereLight
        args={[lin(lighting.skyFill.color), lin(lighting.bounce.color), lighting.skyFill.strength * SKY_GAIN * (ENV ? HEMI_WITH_ENV : 1)]}
      />
      <directionalLight
        position={sunPosition}
        color={lin(lighting.sun.color)}
        intensity={lighting.sun.strength * SUN_GAIN}
        castShadow
        shadow-mapSize={[3072, 3072]}
        shadow-camera-left={-62}
        shadow-camera-right={62}
        shadow-camera-top={62}
        shadow-camera-bottom={-62}
        shadow-camera-near={1}
        shadow-camera-far={260}
        shadow-bias={-0.0003}
        shadow-normalBias={0.04}
      />
      {EFFECTS && (
        // Tanpa multisampling (mahal di GPU lemah); tepi dihaluskan SMAA. ?fx=off mematikan semua efek ini.
        <EffectComposer multisampling={0}>
          <Bloom intensity={0.35} luminanceThreshold={0.82} luminanceSmoothing={0.25} mipmapBlur />
          <ToneMapping mode={ToneMappingMode.ACES_FILMIC} />
          <HueSaturation saturation={0.04} />
          <Vignette offset={0.3} darkness={0.5} />
          <SMAA />
        </EffectComposer>
      )}
    </>
  )
}
