import { useLayoutEffect, useMemo, useRef } from 'react'
import { BufferGeometry, DoubleSide, Float32BufferAttribute, InstancedMesh, Matrix4, MeshStandardMaterial, Vector3 } from 'three'
import { grassHeightAt, type GroundMask } from '../lib/groundMask'
import { NOISE_GLSL, mapTime } from '../lib/mapShading'
import type { NavGrid } from '../lib/navigation'

// Rumput tiga dimensi: rumpun helai yang bergoyang, ditebar di tanah berumput (bukan jalan, rintangan, atau tepi tebing).
// Satu InstancedMesh (satu draw call). Helai mengecil menjadi nol di kejauhan supaya biaya render tetap kecil.

const TUFTS = 16000
const BLADES_PER_TUFT = 3

function tuftGeometry(): BufferGeometry {
  const pos: number[] = []
  const nor: number[] = []
  const uv: number[] = []
  const idx: number[] = []
  for (let b = 0; b < BLADES_PER_TUFT; b++) {
    const ang = (b / BLADES_PER_TUFT) * Math.PI * 2 + 0.4
    const ox = Math.cos(ang) * 0.07
    const oz = Math.sin(ang) * 0.07
    const dx = Math.cos(ang + Math.PI / 2)
    const dz = Math.sin(ang + Math.PI / 2)
    const lean = 0.05 + 0.03 * b // helai melengkung keluar dari pusat rumpun
    const h = 0.24 + 0.07 * b
    const w = 0.04
    const base = pos.length / 3
    const rows: [number, number, number][] = [
      [0, w, 0], // tinggi relatif, setengah lebar, condong
      [0.55, w * 0.7, lean * 0.4],
      [1, 0.0, lean],
    ]
    for (const [t, half, bend] of rows) {
      const cx = ox + Math.cos(ang) * bend
      const cz = oz + Math.sin(ang) * bend
      if (half > 0) {
        pos.push(cx - dx * half, t * h, cz - dz * half, cx + dx * half, t * h, cz + dz * half)
        nor.push(0, 1, 0, 0, 1, 0)
        uv.push(0, t, 1, t)
      } else {
        pos.push(cx, t * h, cz)
        nor.push(0, 1, 0)
        uv.push(0.5, t)
      }
    }
    idx.push(base, base + 1, base + 2, base + 1, base + 3, base + 2, base + 2, base + 3, base + 4)
  }
  const g = new BufferGeometry()
  g.setAttribute('position', new Float32BufferAttribute(pos, 3))
  g.setAttribute('normal', new Float32BufferAttribute(nor, 3))
  g.setAttribute('uv', new Float32BufferAttribute(uv, 2))
  g.setIndex(idx)
  return g
}

function grassMaterial(): MeshStandardMaterial {
  const m = new MeshStandardMaterial({ roughness: 0.9, metalness: 0, side: DoubleSide })
  m.customProgramCacheKey = () => 'agora-grass'
  m.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = mapTime
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\nuniform float uTime;\nvarying vec3 vTint;\nvarying float vH;\n${NOISE_GLSL}`)
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        {
          vec3 bp = instanceMatrix[3].xyz;
          float hf = uv.y;
          // arah rumpun acak per titik, lalu mengecil di kejauhan
          float a = hash21(bp.xz * 1.7) * 6.2831;
          mat2 r = mat2(cos(a), -sin(a), sin(a), cos(a));
          transformed.xz = r * transformed.xz;
          float fade = 1.0 - smoothstep(30.0, 56.0, distance(bp, cameraPosition));
          transformed.y *= fade * (0.75 + 0.5 * hash21(bp.xz * 3.1));
          float ph = bp.x * 0.55 + bp.z * 0.8;
          float wind = sin(uTime * 1.6 + ph) * 0.5 + sin(uTime * 3.3 + ph * 2.3) * 0.22 + 0.35 * sin(uTime * 0.55 + bp.x * 0.12);
          transformed.x += wind * 0.10 * hf * hf;
          transformed.z += wind * 0.06 * hf * hf;
          vTint = meadow(bp.xz);
          vH = hf;
        }`,
      )
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vTint;\nvarying float vH;`)
      .replace(
        '#include <color_fragment>',
        /* glsl */ `
        #include <color_fragment>
        diffuseColor.rgb = mix(vTint * 0.5, vTint * 1.55 + vec3(0.035, 0.03, 0.0), vH * vH);`,
      )
      .replace(
        '#include <normal_fragment_begin>',
        /* glsl */ `
        #include <normal_fragment_begin>
        normal = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz); // dua sisi helai disinari sama seperti tanah`,
      )
  }
  return m
}

export function GrassField({ mask, nav }: { mask: GroundMask; nav: NavGrid }) {
  const ref = useRef<InstancedMesh>(null)
  const geometry = useMemo(() => tuftGeometry(), [])
  const material = useMemo(() => grassMaterial(), [])

  useLayoutEffect(() => {
    const mesh = ref.current
    if (!mesh) return
    // Pengacak tetap supaya rumput selalu tumbuh di tempat yang sama.
    let seed = 20240611
    const rnd = () => {
      seed = (seed * 1664525 + 1013904223) >>> 0
      return seed / 4294967296
    }
    const m = new Matrix4()
    const pos = new Vector3()
    const x1 = mask.x0 + mask.nx * mask.cell
    const z1 = mask.z0 + mask.nz * mask.cell
    let n = 0
    for (let tries = 0; n < TUFTS && tries < TUFTS * 25; tries++) {
      const x = mask.x0 + rnd() * (x1 - mask.x0)
      const z = mask.z0 + rnd() * (z1 - mask.z0)
      const y = grassHeightAt(mask, x, z)
      if (y === null || nav.isBlocked(x, z)) continue
      const s = 0.75 + rnd() * 0.6
      pos.set(x, y, z)
      m.makeScale(s, s, s).setPosition(pos)
      mesh.setMatrixAt(n++, m)
    }
    mesh.count = n
    mesh.instanceMatrix.needsUpdate = true
    mesh.computeBoundingSphere()
  }, [mask, nav])

  return <instancedMesh ref={ref} args={[geometry, material, TUFTS]} receiveShadow frustumCulled={false} />
}
