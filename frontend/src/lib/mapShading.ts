import type { Material, MeshStandardMaterial, WebGLProgramParametersWithUniforms } from 'three'

// Penyempurnaan tampilan map saat dijalankan di browser (tanpa membangun ulang map.glb):
// padang rumput yang bervariasi, daun yang bergoyang, dan air yang bergelombang.
// Semuanya menambah potongan shader ke material standar glTF, jadi tetap menerima cahaya dan bayangan dari matahari.

/** Waktu bersama untuk semua animasi map (detik). Diisi tiap frame oleh MapModel. */
export const mapTime = { value: 0 }

/** Noise dan palet padang rumput; dipakai tanah dan helai rumput supaya warnanya menyatu. */
export const NOISE_GLSL = /* glsl */ `
  float hash21(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float vnoise(vec2 p) {
    vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x), mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x), f.y);
  }
  float fbm(vec2 p) { float a = 0.5; float s = 0.0; for (int i = 0; i < 4; i++) { s += a * vnoise(p); p = p * 2.03 + 17.1; a *= 0.5; } return s; }
  // Warna padang rumput (ruang linear) di posisi tanah xz: hijau segar, hijau tua teduh, dan bercak kering keemasan.
  vec3 meadow(vec2 xz) {
    float n1 = fbm(xz * 0.05);
    float n2 = fbm(xz * 0.16 + 9.7);
    float n3 = vnoise(xz * 1.3);
    vec3 shade = vec3(0.075, 0.10, 0.035);
    vec3 fresh = vec3(0.22, 0.235, 0.06);
    vec3 dry = vec3(0.37, 0.28, 0.085);
    vec3 c = mix(shade, fresh, smoothstep(0.28, 0.62, n1));
    c = mix(c, dry, smoothstep(0.52, 0.80, n2) * 0.8);
    return c * (0.82 + 0.36 * n3);
  }
`

type Shader = WebGLProgramParametersWithUniforms

function patch(material: Material, key: string, edit: (shader: Shader) => void) {
  if (material.userData.agoraPatch === key) return
  material.userData.agoraPatch = key
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uTime = mapTime
    edit(shader)
  }
  material.customProgramCacheKey = () => key
  material.needsUpdate = true
}

const WORLD_POS_VERTEX = /* glsl */ `
  varying vec3 vWPos;
  `

/** Tanah: warna padang rumput bervariasi skala besar (tidak lagi ubin berulang), tekstur asli tetap memberi detail halus. */
export function patchGround(material: MeshStandardMaterial) {
  patch(material, 'agora-ground', (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\n${WORLD_POS_VERTEX}`)
      .replace('#include <project_vertex>', `#include <project_vertex>\n  vWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;`)
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vWPos;\n${NOISE_GLSL}`)
      .replace(
        '#include <map_fragment>',
        /* glsl */ `
        #include <map_fragment>
        {
          float lum = dot(diffuseColor.rgb, vec3(0.299, 0.587, 0.114));
          // tekstur dipakai hanya untuk detail terang-gelap halus, warna dasarnya dari palet padang rumput
          float detail = clamp(lum / 0.11, 0.55, 1.5);
          diffuseColor.rgb = meadow(vWPos.xz) * detail;
        }`,
      )
  })
}

/** Tajuk pohon: bergoyang ditiup angin, puncak lebih terang dan sedikit menguning, tiap pohon sedikit berbeda warna. */
export function patchCanopy(material: MeshStandardMaterial) {
  patch(material, 'agora-canopy', (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\n${WORLD_POS_VERTEX}\nuniform float uTime;`)
      .replace(
        '#include <begin_vertex>',
        /* glsl */ `
        #include <begin_vertex>
        {
          vec3 wp = (modelMatrix * vec4(position, 1.0)).xyz;
          float sway = clamp((position.y - 1.8) / 4.0, 0.0, 1.0);
          float ph = wp.x * 0.35 + wp.z * 0.5;
          transformed.x += (sin(uTime * 1.2 + ph) + 0.4 * sin(uTime * 2.7 + ph * 2.1)) * 0.07 * sway;
          transformed.z += cos(uTime * 1.0 + ph * 1.3) * 0.06 * sway;
        }`,
      )
      .replace('#include <project_vertex>', `#include <project_vertex>\n  vWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;`)
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vWPos;\n${NOISE_GLSL}`)
      .replace(
        '#include <map_fragment>',
        /* glsl */ `
        #include <map_fragment>
        {
          float tree = vnoise(floor(vWPos.xz / 5.0) * 1.7 + 3.0);
          float top = clamp((vWPos.y - 2.2) / 5.0, 0.0, 1.0);
          vec3 warm = vec3(1.35, 1.12, 0.55);
          vec3 cool = vec3(0.82, 1.0, 0.9);
          vec3 c = diffuseColor.rgb * mix(cool, warm, smoothstep(0.3, 0.72, tree)) * mix(0.8, 1.3, top);
          float l = dot(c, vec3(0.299, 0.587, 0.114));
          diffuseColor.rgb = mix(vec3(l), c, 0.72) + vec3(0.012, 0.008, 0.0);
        }`,
      )
  })
}

/** Air sungai: riak halus yang bergerak, pantulan langit di sudut landai, dan kilau matahari. */
export function patchWater(material: MeshStandardMaterial) {
  patch(material, 'agora-water', (shader) => {
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', `#include <common>\n${WORLD_POS_VERTEX}`)
      .replace('#include <project_vertex>', `#include <project_vertex>\n  vWPos = (modelMatrix * vec4(transformed, 1.0)).xyz;`)
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vWPos;\nuniform float uTime;\n${NOISE_GLSL}`)
      .replace(
        '#include <normal_fragment_maps>',
        /* glsl */ `
        #include <normal_fragment_maps>
        {
          vec2 w = vWPos.xz;
          diffuseColor.rgb = mix(vec3(0.015, 0.11, 0.15), vec3(0.06, 0.24, 0.26), fbm(w * 0.35 + uTime * 0.03));
          vec2 g = vec2(0.0);
          g += vec2(cos(w.x * 1.1 + uTime * 0.9 + w.y * 0.6), sin(w.y * 0.9 - uTime * 0.7 + w.x * 0.4)) * 0.55;
          g += vec2(cos(w.x * 2.9 - uTime * 1.5 + w.y * 1.3), sin(w.y * 2.5 + uTime * 1.3 - w.x * 1.1)) * 0.30;
          g += vec2(cos(w.x * 6.3 + uTime * 2.2), sin(w.y * 5.7 - uTime * 2.0)) * 0.12;
          vec3 wn = normalize(vec3(-g.x * 0.10, 1.0, -g.y * 0.10));
          normal = normalize((viewMatrix * vec4(wn, 0.0)).xyz);
        }`,
      )
      .replace(
        '#include <emissivemap_fragment>',
        /* glsl */ `
        #include <emissivemap_fragment>
        {
          float fres = pow(1.0 - clamp(dot(normalize(vViewPosition), normal), 0.0, 1.0), 3.0);
          totalEmissiveRadiance += vec3(0.95, 0.5, 0.36) * fres * 0.55; // pantulan langit senja
        }`,
      )
  })
}

/** Pasang semua penyempurnaan ke material map berdasarkan namanya. */
export function patchMapMaterial(material: Material) {
  const m = material as MeshStandardMaterial
  if (!m.isMeshStandardMaterial) return
  if (m.name === 'M_grass') patchGround(m)
  else if (m.name.startsWith('M_canopy')) patchCanopy(m)
  else if (m.name === 'M_water') patchWater(m)
}
