// Alat bantu: tangkapan layar map dari beberapa sudut kamera. Pakai: node tests/tools/views.mjs awalan  (hasil: tests/.results/map/<awalan>-<nama>.png)
import { chromium } from '@playwright/test'

const prefix = process.argv[2] ?? 'v'
const VIEWS = {
  overview: { t: [0, 0, 0], c: [60, 52, 60] },
  plaza: { t: [-4, 0, 2], c: [14, 11, 16] },
  houses: { t: [14, 0, -12], c: [34, 12, 6] },
  low: { t: [-8, 1.5, 6], c: [-1, 2.6, 14] },
  edge: { t: [24, 0, 18], c: [58, 20, 46] },
}
const only = process.argv[3]?.split(',')
const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.goto((process.env.AGORA_URL ?? 'http://localhost:5173/') + (process.env.Q ?? ''))
await page.locator('canvas').first().waitFor()
await page.evaluate(() => {
  const { useSimulation } = window.__agora
  const zones = ['center', 'north', 'south', 'east', 'west']
  const personas = Array.from({ length: 30 }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
  useSimulation.setState({ phase: 'world', scenario: 'uji', personas })
})
await page.waitForTimeout(7000)
for (const [name, v] of Object.entries(VIEWS)) {
  if (only && !only.includes(name)) continue
  await page.evaluate((v) => {
    const { camera, controls } = window.__agora.three
    controls.target.set(...v.t)
    camera.position.set(...v.c)
    controls.update()
  }, v)
  await page.waitForTimeout(1200)
  await page.screenshot({ path: `tests/.results/map/${prefix}-${name}.png` })
}
await browser.close()
