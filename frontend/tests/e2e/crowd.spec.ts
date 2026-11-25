import { expect, test } from '@playwright/test'

// Uji beban 50 orang (target produk) dan alur percakapan dari sutradara. Tanpa backend:
// state diisi langsung lewat store, event 'chat' dibuat lewat handleChat seperti yang dilakukan socket.ts.
test('50 orang tetap lancar dan dua orang bercakap saling berhadapan', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(120_000)

  await page.goto('/')
  await page.locator('canvas').first().waitFor()
  await page.evaluate(() => {
    const { useSimulation } = window.__agora!
    const zones = ['center', 'north', 'south', 'east', 'west']
    const personas = Array.from({ length: 50 }, (_, i) => ({
      id: `p${i + 1}`,
      name: `Orang ${i + 1}`,
      role: 'Warga',
      zone: zones[i % 5],
      appearance: 'casual',
      model: i + 1,
    }))
    useSimulation.setState({ phase: 'world', scenario: 'uji beban', personas })
  })
  await page.mouse.move(720, 450)
  for (let i = 0; i < 40; i++) await page.mouse.wheel(0, -300)
  await page.waitForTimeout(6000)

  const fps = await page.evaluate(
    () =>
      new Promise<number>((resolve) => {
        let n = 0
        const t0 = performance.now()
        const tick = () => {
          n++
          if (performance.now() - t0 > 4000) resolve(n / 4)
          else requestAnimationFrame(tick)
        }
        requestAnimationFrame(tick)
      }),
  )
  console.log('FPS dengan 50 orang:', fps.toFixed(1))
  await page.screenshot({ path: 'tests/.results/crowd-50.png' })

  // Percakapan dari event DISCUSSION (bentuk sama dengan yang dikirim engine): p1 bicara kepada p30.
  const trace = await page.evaluate(async () => {
    const { Director, crowd } = window.__agora!
    const dist = () => {
      const a = crowd.get('p1')!
      const b = crowd.get('p30')!
      return Math.hypot(a.x - b.x, a.z - b.z)
    }
    const start = dist()
    new Director().enqueue({
      event_id: 'evt_test', sequence_no: 1, round: 1, type: 'DISCUSSION', actor_ids: ['p1'], target_ids: ['p30'],
      zone_id: 'center', cause_event_ids: [], payload: { dialogue: 'Udah dong, gila sih ini.' }, state_patch: {},
    })
    const log: { t: number; d: number; a1: string; a30: string }[] = []
    const seen = new Set<string>()
    const t0 = performance.now()
    while (performance.now() - t0 < 60000) {
      await new Promise((r) => setTimeout(r, 1000))
      const a = crowd.get('p1')!
      const b = crowd.get('p30')!
      log.push({ t: Math.round((performance.now() - t0) / 1000), d: +dist().toFixed(2), a1: a.anim, a30: b.anim })
      seen.add(`p1:${a.anim}`).add(`p30:${b.anim}`)
      if (a.anim === 'talk' && b.anim === 'listen') break
    }
    return { start: +start.toFixed(1), log, seen: [...seen] }
  })
  console.log('jarak awal p1-p30:', trace.start, 'm')
  console.log(trace.log.map((l) => `${l.t}s d=${l.d} ${l.a1}/${l.a30}`).join(' | '))
  await page.waitForTimeout(500)
  await page.screenshot({ path: 'tests/.results/conversation.png' })

  const engaged = trace.log.find((l) => l.a1 === 'talk' && l.a30 === 'listen')!
  expect(engaged).toBeTruthy()
  expect(trace.seen).toContain('p1:walk') // berjalan menuju titik temu
  expect(engaged.d).toBeGreaterThan(0.9) // berdiri berhadapan, tidak bertumpuk
  expect(engaged.d).toBeLessThan(2.2) // cukup dekat untuk bercakap
  expect(fps).toBeGreaterThan(10) // batas kasar: FPS bergantung pada beban GPU saat tes berjalan
})
