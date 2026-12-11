// Alat bantu: bandingkan semua map dengan dan tanpa environment map (?env=off), sudut kamera sama.
// Pakai: node tests/tools/envcheck.mjs [map1,map2]   (server dev harus jalan; AGORA_URL, bawaan http://localhost:5174/)
// Hasil: tests/.results/env/<map>-<view>-<on|off>.png dan env-luminance.json (rata-rata luminans layar per gambar).
import { mkdirSync, writeFileSync } from 'node:fs'
import { chromium } from '@playwright/test'

const MAPS = (process.argv[2] ?? 'desa,kantor,sekolah,city').split(',')
const BASE = process.env.AGORA_URL ?? 'http://localhost:5174/'
const OUT = 'tests/.results/env'
mkdirSync(OUT, { recursive: true })
const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const result = {}

for (const map of MAPS) {
  for (const env of ['off', 'on']) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
    const errors = []
    page.on('pageerror', (e) => errors.push(e.message))
    page.on('console', (m) => m.type() === 'error' && !/502|Bad Gateway|ECONNREFUSED|\/api|\/ws/.test(m.text()) && errors.push(m.text()))
    await page.goto(`${BASE}?map=${map}${env === 'off' ? '&env=off' : ''}`)
    await page.waitForFunction(() => !!window.__agora?.getNavSync?.(), null, { timeout: 30_000 })
    await page.evaluate(() => {
      const zones = ['center', 'north', 'south', 'east', 'west']
      const personas = Array.from({ length: 20 }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
      window.__agora.useSimulation.setState({ phase: 'world', scenario: 'uji env', personas })
    })
    await page.waitForFunction(() => !!window.__agora?.three?.scene, null, { timeout: 30_000 })
    await page.waitForTimeout(6000)
    // sudut: tampilan umum, dekat pusat, dan dekat objek logam terbesar (dipilih sama untuk on/off)
    const metal = await page.evaluate(() => {
      const { scene } = window.__agora.three
      let best = null
      scene.traverse((o) => {
        if (!o.isMesh || o.isSkinnedMesh) return
        const m = [o.material].flat()[0]
        if (!m || (m.metalness ?? 0) < 0.3) return
        o.geometry.computeBoundingSphere()
        const r = o.geometry.boundingSphere.radius * o.getWorldScale(o.position.clone()).x
        if (r > 0.2 && r < 6 && (!best || r > best.r || (r === best.r && o.name < best.name))) {
          const c = o.geometry.boundingSphere.center.clone().applyMatrix4(o.matrixWorld)
          best = { name: o.name, mat: m.name, r, c: c.toArray() }
        }
      })
      return best
    })
    const views = {
      overview: { t: [0, 0, 0], c: [60, 52, 60] },
      center: { t: [0, 0.5, 0], c: [9, 7, 9] },
    }
    if (metal) {
      const [x, y, z] = metal.c
      const k = Math.max(metal.r * 3.2, 2.2)
      views.metal = { t: [x, y, z], c: [x + k, y + k * 0.7, z + k] }
    }
    for (const [name, v] of Object.entries(views)) {
      await page.evaluate((v) => {
        const { camera, controls } = window.__agora.three
        controls.target.set(...v.t)
        camera.position.set(...v.c)
        controls.update()
      }, v)
      await page.waitForTimeout(1500)
      const png = await page.screenshot({ path: `${OUT}/${map}-${name}-${env}.png` })
      const lum = await page.evaluate(async (b64) => {
        const img = new Image()
        img.src = `data:image/png;base64,${b64}`
        await img.decode()
        const cv = document.createElement('canvas')
        cv.width = img.width
        cv.height = img.height
        const ctx = cv.getContext('2d')
        ctx.drawImage(img, 0, 0)
        const px = ctx.getImageData(0, 0, cv.width, cv.height).data
        const s = [0, 0, 0]
        let n = 0
        for (let i = 0; i < px.length; i += 32) {
          s[0] += px[i]; s[1] += px[i + 1]; s[2] += px[i + 2]; n++
        }
        const [r, g, b] = s.map((v) => v / n / 255)
        return { mean: +(0.2126 * r + 0.7152 * g + 0.0722 * b).toFixed(4), rgb: [r, g, b].map((v) => +v.toFixed(3)) }
      }, png.toString('base64'))
      result[`${map}/${name}/${env}`] = { ...lum, ...(name === 'metal' ? { object: metal.name, material: metal.mat } : {}) }
    }
    result[`${map}/errors/${env}`] = errors
    console.log(map, env, JSON.stringify(Object.fromEntries(Object.entries(result).filter(([k]) => k.startsWith(`${map}/`) && k.endsWith(env)))))
    await page.close()
  }
}
writeFileSync(`${OUT}/env-luminance.json`, JSON.stringify(result, null, 1))
await browser.close()
