// Alat bantu: ukur FPS dunia 3D dengan 50 orang (kamera zoom seperti tes crowd). Q="?fx=off" untuk variasi.
import { chromium } from '@playwright/test'

const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
await page.goto((process.env.BASE ?? 'http://localhost:5173/') + (process.env.Q ?? ''))
await page.locator('canvas').first().waitFor()
await page.evaluate(() => {
  const { useSimulation } = window.__agora
  const zones = ['center', 'north', 'south', 'east', 'west']
  const personas = Array.from({ length: 50 }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
  useSimulation.setState({ phase: 'world', scenario: 'uji', personas })
})
await page.mouse.move(720, 450)
for (let i = 0; i < Number(process.env.ZOOM ?? 40); i++) await page.mouse.wheel(0, -300)
await page.waitForTimeout(6000)
const fps = await page.evaluate(() => new Promise((resolve) => { let n = 0; const t0 = performance.now(); const tick = () => { n++; if (performance.now() - t0 > 5000) resolve(n / 5); else requestAnimationFrame(tick) }; requestAnimationFrame(tick) }))
console.log(process.env.Q ?? '(default)', 'ZOOM', process.env.ZOOM ?? 40, 'FPS', fps.toFixed(1))
await browser.close()
