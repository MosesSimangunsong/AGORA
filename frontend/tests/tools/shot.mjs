// Alat bantu: ambil tangkapan layar dunia 3D dengan 50 orang. Pakai: node tests/tools/shot.mjs out.png [waktuTunggu_ms] [x z tinggi]
import { chromium } from '@playwright/test'

const [out = 'shot.png', wait = '6000'] = process.argv.slice(2)
const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
const logs = []
page.on('console', (m) => m.type() === 'error' && logs.push(m.text()))
await page.goto((process.env.AGORA_URL ?? 'http://localhost:5173/') + (process.env.Q ?? ''))
await page.locator('canvas').first().waitFor()
await page.evaluate(() => {
  const { useSimulation } = window.__agora
  const zones = ['center', 'north', 'south', 'east', 'west']
  const personas = Array.from({ length: 50 }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
  useSimulation.setState({ phase: 'world', scenario: 'uji', personas })
})
await page.waitForTimeout(Number(wait))
await page.screenshot({ path: out })
console.log('errors:', logs.filter((l) => !/502|unmount|Bad Gateway/.test(l)))
await browser.close()
