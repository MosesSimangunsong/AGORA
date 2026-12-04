import { chromium } from '@playwright/test'
const b = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist'] })
const p = await b.newPage({ viewport: { width: 1280, height: 800 } })
const log = []
p.on('console', (m) => log.push(m.type() + ': ' + m.text()))
p.on('requestfailed', (r) => log.push('GAGAL ' + r.url() + ' ' + r.failure()?.errorText))
await p.goto(process.argv[2] ?? 'http://localhost:5173/')
await p.waitForTimeout(2500)
console.log('opsi skenario:', await p.locator('select option').count(), '| error:', await p.locator('.error').allTextContents())
await p.getByRole('button', { name: 'Jalankan' }).click()
await p.waitForTimeout(8000)
console.log('orang:', await p.evaluate(() => window.__agora?.useSimulation.getState().personas.length), '| ronde:', await p.evaluate(() => window.__agora?.useSimulation.getState().round), '| error HUD:', await p.locator('.error').allTextContents())
console.log(log.filter((l) => !/GPU stall|WebGL/.test(l)).slice(0, 8).join('\n'))
await b.close()
