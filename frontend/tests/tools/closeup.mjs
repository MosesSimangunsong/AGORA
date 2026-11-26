// Alat bantu: beberapa orang dalam tampilan dekat, beberapa tangkapan layar berurutan. node tests/tools/closeup.mjs prefix jumlah detik
import { chromium } from '@playwright/test'

const [prefix = 'close', count = '2', seconds = '10'] = process.argv.slice(2)
const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
page.on('console', (m) => m.type() === 'error' && !/502|unmount|Bad Gateway/.test(m.text()) && errors.push(m.text()))
await page.goto('http://localhost:5173/')
await page.locator('canvas').first().waitFor()
await page.evaluate((n) => {
  const { useSimulation } = window.__agora
  const personas = Array.from({ length: Number(n) }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: 'center', appearance: 'casual', model: i + 1 }))
  useSimulation.setState({ phase: 'world', scenario: 'uji', personas })
}, count)
await page.mouse.move(640, 400)
for (let i = 0; i < 18; i++) await page.mouse.wheel(0, -300)
const frames = Math.ceil(Number(seconds) / 1.5)
for (let i = 0; i < frames; i++) {
  await page.waitForTimeout(1500)
  await page.screenshot({ path: `${prefix}-${String(i).padStart(2, '0')}.png`, clip: { x: 240, y: 100, width: 800, height: 600 } })
}
console.log('errors', errors)
await browser.close()
