import { expect, test } from '@playwright/test'

// Uji beban 50 orang (target produk) dan alur percakapan dari sutradara. Tanpa backend:
// state diisi langsung lewat store, event 'chat' dibuat lewat handleChat seperti yang dilakukan socket.ts.
test('50 orang tetap lancar dan dua orang bercakap saling berhadapan', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(120_000)

  await page.goto('/')
  await page.locator('canvas').first().waitFor()
  await page.evaluate(async () => {
    const { useSimulation } = window.__agora!
    const personas = Array.from({ length: 50 }, (_, i) => ({
      id: `p${i + 1}`,
      name: `Orang ${i + 1}`,
      role: 'Warga',
      position: [(i % 10) * 4 - 18, Math.floor(i / 10) * 4 - 8] as [number, number],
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

  // Percakapan: p1 bicara, lalu p30 menjawab. Lawan bicara p30 = p1 (pembicara sebelumnya), jadi
  // p30 yang berbicara dan p1 yang mendengarkan; keduanya berjalan ke titik tengah.
  const trace = await page.evaluate(async () => {
    const { handleChat, crowd } = window.__agora!
    const dist = () => {
      const a = crowd.get('p1')!
      const b = crowd.get('p30')!
      return Math.hypot(a.x - b.x, a.z - b.z)
    }
    const start = dist()
    handleChat('p1', 'Eh, lu udah denger belum kabar tadi?')
    handleChat('p30', 'Udah dong, gila sih ini.')
    const log: { t: number; d: number; s1: number; s30: number; a1: string; a30: string }[] = []
    const seen = new Set<string>()
    const t0 = performance.now()
    while (performance.now() - t0 < 40000) {
      await new Promise((r) => setTimeout(r, 1000))
      const a = crowd.get('p1')!
      const b = crowd.get('p30')!
      log.push({ t: Math.round((performance.now() - t0) / 1000), d: +dist().toFixed(2), s1: +a.speed.toFixed(2), s30: +b.speed.toFixed(2), a1: a.anim, a30: b.anim })
      seen.add(`p1:${a.anim}`).add(`p30:${b.anim}`)
      if (a.anim === 'listen' && b.anim === 'talk') break
    }
    return { start: +start.toFixed(1), log, seen: [...seen] }
  })
  console.log('jarak awal p1-p30:', trace.start, 'm')
  console.log(trace.log.map((l) => `${l.t}s d=${l.d} ${l.a1}/${l.a30}`).join(' | '))
  await page.waitForTimeout(500)
  await page.screenshot({ path: 'tests/.results/conversation.png' })

  expect(fps).toBeGreaterThan(20)
  const engaged = trace.log.find((l) => l.a1 === 'listen' && l.a30 === 'talk')!
  expect(engaged).toBeTruthy()
  expect(trace.seen).toContain('p1:walk') // berjalan menuju lawan bicara
  expect(trace.seen).toContain('p30:talk') // yang bicara memakai klip Talk
  expect(trace.seen).toContain('p1:listen') // lawan bicara memakai klip Listen
  expect(engaged.d).toBeGreaterThan(0.9) // berdiri berhadapan, tidak bertumpuk
  expect(engaged.d).toBeLessThan(2.2) // cukup dekat untuk bercakap
})
