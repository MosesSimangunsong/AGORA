// Alat bantu: rekam cara jalan satu karakter dari samping (kamera ikut), 8 bingkai tiap 0,15 dtk, dijadikan satu lembar.
// Pakai: node tests/tools/walkcheck.mjs <keluar.png> [nomorModel=1] [query] [side|front|top]
import { chromium } from '@playwright/test'

const [out = 'walk.png', model = '1', query = '', view = 'side'] = process.argv.slice(2)
const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
await page.goto(`http://localhost:5173/${query}`)
await page.locator('canvas').first().waitFor()
await page.evaluate((m) => {
  const personas = [{ id: 'p1', name: 'Uji', role: 'Warga', zone: 'center', appearance: 'casual', model: Number(m) }]
  window.__agora.useSimulation.setState({ phase: 'world', scenario: 'uji jalan', personas })
}, model)
// Tunggu sampai orang itu berjalan cukup cepat.
await page.waitForFunction(() => (window.__agora.crowd.get('p1')?.speed ?? 0) > 0.6, null, { timeout: 30000 })
const shots = []
for (let i = 0; i < 8; i++) {
  await page.evaluate((view) => {
    const e = window.__agora.crowd.get('p1')
    const { camera, controls } = window.__agora.three
    const fx = Math.sin(e.yaw), fz = Math.cos(e.yaw) // arah hadap
    const sx = Math.cos(e.yaw), sz = -Math.sin(e.yaw) // samping
    controls.target.set(e.x, 0.9, e.z)
    if (view === 'front') camera.position.set(e.x + fx * 4.2, 1.3, e.z + fz * 4.2)
    else if (view === 'top') camera.position.set(e.x - fx * 2.2 + sx * 1.2, 4.2, e.z - fz * 2.2 + sz * 1.2) // atas-belakang
    else camera.position.set(e.x + sx * 4.2, 1.3, e.z + sz * 4.2)
    controls.update()
  }, view)
  await page.waitForTimeout(150)
  shots.push((await page.screenshot({ clip: { x: 440, y: 150, width: 400, height: 520 } })).toString('base64'))
}
// Susun jadi satu lembar memakai canvas di halaman kosong.
const sheet = await browser.newPage({ viewport: { width: 3200, height: 520 } })
await sheet.setContent(`<body style="margin:0;display:flex">${shots.map((b) => `<img src="data:image/png;base64,${b}">`).join('')}</body>`)
await sheet.screenshot({ path: out })
console.log('ok', out, await page.evaluate(() => window.__agora.crowd.get('p1')))
await browser.close()
