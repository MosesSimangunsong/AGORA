import { useMemo } from 'react'
import { useThree } from '@react-three/fiber'
import { Color, DoubleSide, Vector2, Vector3 } from 'three'
import lighting from '../lib/lighting.json'
import { NOISE_GLSL, mapTime } from '../lib/mapShading'

// Lautan awan di bawah pulau melayang: mengisi ruang kosong di bawah dan di sekitar pulau, memberi kedalaman,
// dan menyatu dengan cakrawala senja di kejauhan. Awan bergeser pelan dan terkena cahaya matahari rendah dari sisinya.

const CLOUD_Y = -26

const VERTEX = /* glsl */ `
  varying vec3 vW;
  void main() {
    vec4 w = modelMatrix * vec4(position, 1.0);
    vW = w.xyz;
    gl_Position = projectionMatrix * viewMatrix * w;
  }
`
const FRAGMENT = /* glsl */ `
  varying vec3 vW;
  uniform float uTime;
  uniform vec3 sunDir;
  uniform vec3 litColor;
  uniform vec3 shadeColor;
  uniform vec3 hazeColor;
  uniform vec3 skyMid;
  uniform vec3 skyTop;
  uniform vec2 res;
  ${NOISE_GLSL}
  void main() {
    vec2 p = vW.xz * 0.02 + vec2(uTime * 0.006, uTime * 0.003);
    float base = fbm(p);
    float detail = fbm(p * 3.1 + 11.0);
    float d = clamp(base * 0.75 + detail * 0.35, 0.0, 1.0);
    // sisi awan yang menghadap matahari lebih terang: bandingkan kepadatan sedikit ke arah matahari
    vec2 toSun = normalize(sunDir.xz + 1e-4) * 0.035;
    float ahead = fbm(p + toSun) * 0.75 + fbm((p + toSun) * 3.1 + 11.0) * 0.35;
    float lit = clamp(0.5 + (d - ahead) * 9.0, 0.0, 1.0);
    vec3 col = mix(shadeColor, litColor, lit * smoothstep(0.3, 0.8, d) + 0.1);
    col = mix(col, litColor * 1.1, smoothstep(0.62, 0.9, d) * 0.4);
    float dist = distance(vW.xz, cameraPosition.xz);
    // Di kejauhan awan memudar ke warna langit di baris layar yang sama (gradasi senja mengikuti tinggi layar, lihat Lighting.tsx),
    // jadi tidak ada garis pertemuan antara lautan awan dan langit.
    float v = gl_FragCoord.y / res.y;
    vec3 sky = mix(hazeColor, mix(skyMid, skyTop, smoothstep(0.55, 1.0, v)), smoothstep(0.35, 0.95, v) * 0.85);
    col = mix(col, sky, smoothstep(120.0, 420.0, dist));
    gl_FragColor = vec4(col, 1.0);
    #include <colorspace_fragment>
  }
`

export function CloudSea() {
  const size = useThree((s) => s.size)
  const dpr = useThree((s) => s.viewport.dpr)
  const uniforms = useMemo(
    () => ({
      uTime: mapTime,
      sunDir: { value: new Vector3(...(lighting.sun.direction as [number, number, number])).normalize() },
      litColor: { value: new Color('#ffd09a') },
      shadeColor: { value: new Color('#7a4a78') },
      skyMid: { value: new Color('#d98a6a') },
      skyTop: { value: new Color('#6d5aa8') },
      res: { value: new Vector2(1, 1) },
      hazeColor: { value: new Color('#ffb36b').multiplyScalar(0.97) }, // sama dengan cakrawala langit agar tidak ada garis pertemuan,
    }),
    [],
  )
  uniforms.res.value.set(size.width * dpr, size.height * dpr)
  return (
    <mesh position={[0, CLOUD_Y, 0]} rotation={[-Math.PI / 2, 0, 0]} frustumCulled={false}>
      <planeGeometry args={[1400, 1400, 1, 1]} />
      <shaderMaterial vertexShader={VERTEX} fragmentShader={FRAGMENT} uniforms={uniforms} side={DoubleSide} fog={false} toneMapped={false} />
    </mesh>
  )
}
