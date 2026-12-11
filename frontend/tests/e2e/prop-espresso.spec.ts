import { writeFileSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'

// Prop mesin espresso (dibangun skill blender-3d-artist, sumber assets/blender/props/espresso-machine)
// dimuat dengan Three.js aplikasi lewat tests/tools/glb-viewer.html: file, 3 LOD, tekstur PBR,
// ukuran nyata (meter), orientasi (depan +Z), dan tangkapan layar di cahaya dunia AGORA vs studio.

const VIEWER = '/tests/tools/glb-viewer.html'
// [file, sisi tekstur atlas yang diharapkan]
const LODS: [string, number][] = [
  ['/models/props/espresso.glb', 2048],
  ['/models/props/espresso_LOD1.glb', 1024],
  ['/models/props/espresso_LOD2.glb', 512],
]

type Stats = {
  meshes: number
  tris: number
  loadMs: number
  materials: { name: string; transmission: number; transparent: boolean; opacity: number; textures: Record<string, { w: number; h: number }> }[]
  bbox: { min: number[]; max: number[]; size: number[] }
  lumNoGround: { coverage: number; mean: number }
}

async function open(page: Page, query: string) {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()))
  await page.goto(`${VIEWER}?${query}`)
  await expect
    .poll(() => page.evaluate(() => (window as any).__viewer?.ready || (window as any).__viewer?.error), { timeout: 30_000 })
    .toBeTruthy()
  const v = await page.evaluate(() => (window as any).__viewer)
  expect(v.error).toBeNull()
  return { stats: v.stats as Stats, errors }
}

test.skip(({ isMobile }) => isMobile, 'aset sama di semua layar; cukup desktop')

test('espresso: 3 LOD termuat, tekstur PBR lengkap, ukuran dan orientasi benar', async ({ page }) => {
  const res: Record<string, string> = {}
  page.on('response', (r) => {
    if (r.url().includes('/models/props/')) res[new URL(r.url()).pathname] = `${r.status()} ${r.headers()['content-type']}`
  })
  const tris: number[] = []
  const report: Record<string, unknown> = {}
  for (const [url, texSize] of LODS) {
    const { stats, errors } = await open(page, `src=${url}`)
    expect(errors).toEqual([])
    expect(res[url]).toMatch(/^200 /)
    expect(res[url]).not.toContain('text/html')

    // material utama ter-bake: semua peta PBR ada dan resolusinya sesuai LOD
    const baked = stats.materials.find((m) => m.name === 'Espresso_Baked')!
    expect(baked, 'material Espresso_Baked').toBeTruthy()
    for (const slot of ['map', 'normalMap', 'aoMap', 'roughnessMap', 'metalnessMap']) {
      expect(baked.textures[slot], slot).toEqual({ w: texSize, h: texSize })
    }
    // kaca manometer: alpha blend, BUKAN transmisi (transmisi = 1 render scene tambahan per frame dan
    // membuat dial di belakangnya hitam di Three.js)
    const glass = stats.materials.find((m) => m.name === 'Espresso_Glass')!
    expect(glass).toMatchObject({ transmission: 0, transparent: true })
    expect(glass.opacity).toBeLessThan(0.5)
    expect(stats.materials.every((m) => m.transmission === 0)).toBe(true)

    // ukuran nyata dalam meter (glTF Y atas): lebar 0.30, tinggi 0.48, kedalaman 0.855 (gagang s/d steker)
    const [w, h, d] = stats.bbox.size
    expect(w).toBeCloseTo(0.304, 2)
    expect(h).toBeCloseTo(0.4785, 2)
    expect(d).toBeCloseTo(0.855, 2)
    expect(Math.abs(stats.bbox.min[1])).toBeLessThan(0.003) // dasar di lantai
    expect(stats.bbox.max[2]).toBeGreaterThan(0.45) // gagang portafilter di depan (+Z)
    expect(stats.bbox.min[2]).toBeLessThan(-0.35) // steker kabel di belakang
    tris.push(stats.tris)
    report[url] = { tris: stats.tris, meshes: stats.meshes, loadMs: stats.loadMs, materials: stats.materials.map((m) => m.name) }
  }
  expect(tris[1]).toBeLessThan(tris[0] * 0.65)
  expect(tris[2]).toBeLessThan(tris[1] * 0.65)
  writeFileSync('tests/.results/prop-espresso-lod.json', JSON.stringify(report, null, 1))
})

test('espresso: tangkapan layar di cahaya dunia AGORA dan studio, dengan orang untuk skala', async ({ page }) => {
  // 'app' = cahaya dunia AGORA termasuk environment langit (lib/skyEnvironment.ts). '&env=off' = kondisi lama
  // tanpa environment: logam hanya memantulkan matahari dan tampil hampir hitam (dicatat sebagai pembanding).
  const shots = [
    ['app', 'three_quarter', '&ref=/models/person1.glb'],
    ['app', 'front', ''],
    ['app', 'three_quarter', ''],
    ['app', 'back', ''],
    ['app', 'three_quarter', '&env=off'],
    ['studio', 'three_quarter', ''],
  ]
  const lum: Record<string, unknown> = {}
  for (const [light, view, ref] of shots) {
    const { stats, errors } = await open(page, `src=/models/props/espresso.glb&light=${light}&view=${view}${ref}`)
    expect(errors).toEqual([])
    const tag = `${light}-${view}${ref.includes('person') ? '-skala' : ''}${ref.includes('env=off') ? '-tanpa-env' : ''}`
    await page.screenshot({ path: `tests/.results/prop-espresso-${tag}.png` })
    lum[tag] = stats.lumNoGround
    // aset benar-benar tergambar (bukan layar kosong / hitam)
    expect(stats.lumNoGround.coverage).toBeGreaterThan(0.03)
    expect(stats.lumNoGround.mean).toBeGreaterThan(0.03)
    // dengan pantulan lingkungan (semua kecuali env=off), logam tidak boleh tampil hitam
    if (!ref.includes('env=off')) expect(stats.lumNoGround.mean).toBeGreaterThan(0.15)
  }
  writeFileSync('tests/.results/prop-espresso-luminance.json', JSON.stringify(lum, null, 1))
})
