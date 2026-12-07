// Alat ukur visual (rencana poles visual, Langkah 0): 3 sudut kamera tetap + FPS, dengan 50 orang.
// Pakai: node tests/tools/baseline.mjs <label>   ->  docs/visual/<label>/{overview,plaza,closeup-0..3}.jpg + fps.txt
// Sudut kamera tetap supaya foto "sebelum" dan "sesudah" bisa dibandingkan berdampingan (penilaian buta).
// Q="?char=stylized" untuk menguji varian lewat parameter alamat.
import { chromium } from '@playwright/test'
import { mkdirSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

const label = process.argv[2] ?? 'before'
const outDir = resolve('..', 'docs', 'visual', label)
mkdirSync(outDir, { recursive: true })

// overview = kesan pertama (kamera awal aplikasi); plaza = jarak menengah; closeup = mengikuti satu orang dari dekat.
const VIEWS = {
  overview: { t: [0, 0, 0], c: [60, 52, 60] },
  plaza: { t: [0, 0, 0], c: [16, 13, 18] },
}

const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('console', (m) => m.type() === 'error' && !/502|unmount|Bad Gateway/.test(m.text()) && errors.push(m.text()))
await page.goto((process.env.AGORA_URL ?? 'http://localhost:5173/') + (process.env.Q ?? ''))
await page.locator('canvas').first().waitFor()
await page.evaluate(() => {
  const { useSimulation } = window.__agora
  const zones = ['center', 'north', 'south', 'east', 'west']
  const personas = Array.from({ length: 50 }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
  useSimulation.setState({ phase: 'world', scenario: 'uji visual', personas })
})
await page.waitForTimeout(8000)

const setCam = (v) =>
  page.evaluate((v) => {
    const { camera, controls } = window.__agora.three
    controls.target.set(...v.t)
    camera.position.set(...v.c)
    controls.update()
  }, v)

for (const [name, v] of Object.entries(VIEWS)) {
  await setCam(v)
  await page.waitForTimeout(1200)
  await page.screenshot({ path: `${outDir}/${name}.jpg`, type: 'jpeg', quality: 85 })
}

// FPS di sudut overview (kondisi terberat: semua orang dan seluruh map terlihat).
await setCam(VIEWS.overview)
await page.waitForTimeout(1500)
const fps = await page.evaluate(
  () =>
    new Promise((done) => {
      let n = 0
      const t0 = performance.now()
      const tick = () => {
        n++
        if (performance.now() - t0 > 5000) done(n / 5)
        else requestAnimationFrame(tick)
      }
      requestAnimationFrame(tick)
    }),
)

// Close-up: kamera mengikuti orang yang paling dekat ke pusat alun-alun, 4 bingkai berjarak 0,5 detik (menilai cara jalan).
const id = await page.evaluate(() => {
  let best = null
  let bestD = Infinity
  for (const [k, e] of window.__agora.crowd) {
    const d = e.x * e.x + e.z * e.z
    if (d < bestD) (bestD = d), (best = k)
  }
  return best
})
for (let i = 0; i < 4; i++) {
  await page.evaluate((id) => {
    const e = window.__agora.crowd.get(id)
    const { camera, controls } = window.__agora.three
    controls.target.set(e.x, 0.9, e.z)
    camera.position.set(e.x + 3.2, 2.4, e.z + 3.6)
    controls.update()
  }, id)
  await page.waitForTimeout(500)
  await page.screenshot({ path: `${outDir}/closeup-${i}.jpg`, type: 'jpeg', quality: 85 })
}

const report = `label: ${label}\nquery: ${process.env.Q ?? '(none)'}\nfps_overview_50: ${fps.toFixed(1)}\ncloseup_agent: ${id}\nerrors: ${JSON.stringify(errors)}\n`
writeFileSync(`${outDir}/fps.txt`, report)
console.log(report)
await browser.close()
