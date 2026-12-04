// Alat bantu: kamera mengikuti satu orang dari dekat (tampak samping) dan menyimpan rangkaian tangkapan layar.
// node tests/tools/follow.mjs prefix jumlahOrang jumlahFrame selangMs [id]
import { chromium } from '@playwright/test'

const [prefix = 'follow', count = '2', frames = '8', every = '450', id = 'p1'] = process.argv.slice(2)
const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 900, height: 700 } })
const errors = []
page.on('pageerror', (e) => errors.push(e.message))
await page.goto('http://localhost:5173/')
await page.locator('canvas').first().waitFor()
await page.evaluate((n) => {
  const { useSimulation } = window.__agora
  const zones = ['center', 'north', 'south', 'east', 'west']
  const personas = Array.from({ length: Number(n) }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
  useSimulation.setState({ phase: 'world', scenario: 'uji', personas })
}, count)
await page.waitForTimeout(3000)
if (process.env.TALK) {
  // p1 bicara kepada p2 (event DISCUSSION seperti dari engine); kamera mengikuti p1 dan melihat keduanya.
  await page.evaluate(() => {
    new window.__agora.Director().enqueue({
      event_id: 'evt_talk', sequence_no: 1, round: 1, type: 'DISCUSSION', actor_ids: ['p1'], target_ids: ['p2'],
      zone_id: 'center', cause_event_ids: [], payload: { dialogue: 'Menurut gue sih ini keputusan yang bagus banget, bro.' }, state_patch: {},
    })
  })
}
for (let i = 0; i < Number(frames); i++) {
  const info = await page.evaluate(
    ({ who, talk, dist, withId }) => {
      const a = window.__agora
      const e = a.crowd.get(who)
      if (!e) return null
      const { camera, controls } = a.three
      const o = a.crowd.get(withId)
      const tx = talk && o ? (e.x + o.x) / 2 : e.x
      const tz = talk && o ? (e.z + o.z) / 2 : e.z
      // kamera di sisi kiri badan p1 (tegak lurus arah hadap), atau di sisi yang melihat kedua orang saat bercakap
      const rx = Math.cos(e.yaw)
      const rz = -Math.sin(e.yaw)
      controls.target.set(tx, 1.0, tz)
      camera.position.set(tx + rx * dist, 1.5, tz + rz * dist)
      controls.update()
      return { anim: e.anim, speed: +e.speed.toFixed(2), other: o ? o.anim : null }
    },
    { who: id, talk: !!process.env.TALK, dist: Number(process.env.DIST ?? 4.2), withId: process.env.TALK_WITH ?? 'p2' },
  )
  await page.waitForTimeout(80)
  await page.screenshot({ path: `${prefix}-${String(i).padStart(2, '0')}.png` })
  console.log(i, JSON.stringify(info))
  await page.waitForTimeout(Number(every))
}
console.log('errors', errors)
await browser.close()
