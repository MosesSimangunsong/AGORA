import { expect, test } from '@playwright/test'

// Alur sungguhan: prompt -> engine agen (AI) mengalirkan event lewat SSE -> 50 agen berjalan,
// bercakap (Talk/Listen), dan berubah sikap hanya dari event engine.
// Memerlukan backend (npm run dev dari folder root). Dengan Gemini gratis satu run sekitar 4 menit;
// isi LLM_MOCK=1 di .env backend agar tes cepat dan tidak memakai kuota.
test('engine menggerakkan 50 agen: berjalan, bercakap, dan sikap berubah dari event', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(420_000)

  await page.goto('/')
  await page.getByRole('button', { name: 'Buat skenario' }).click()
  await page.locator('canvas').first().waitFor()

  // Zoom kamera agar karakter terlihat pada tangkapan layar.
  await page.mouse.move(720, 450)
  for (let i = 0; i < 25; i++) await page.mouse.wheel(0, -300)

  await expect.poll(() => page.evaluate(() => window.__agora!.crowd.size), { timeout: 40_000 }).toBe(50)

  const seen = new Set<string>()
  const blocked: string[] = []
  let maxSpeed = 0
  let minRound = 99
  let maxRound = 0
  let bubbles = 0
  let thinkers = 0
  let sample = { stances: {} as Record<string, string> }
  for (let i = 0; i < 360; i++) {
    await page.waitForTimeout(1000)
    const s = await page.evaluate(() => {
      const a = window.__agora!
      const st = a.useSimulation.getState()
      const nav = a.getNavSync()
      const people = [...a.crowd].map(([id, e]) => ({ id, anim: e.anim, speed: e.speed, blocked: nav ? nav.isBlocked(e.x, e.z) : false }))
      return {
        people,
        round: st.round,
        bubbles: Object.keys(st.lastLine).length,
        thinkers: Object.values(st.thinkTick).filter((t) => t > 0).length,
        stances: st.stances,
        phase: st.phase,
      }
    })
    s.people.forEach((p) => {
      seen.add(p.anim)
      maxSpeed = Math.max(maxSpeed, p.speed)
      if (p.blocked) blocked.push(p.id)
    })
    if (s.round > 0) {
      minRound = Math.min(minRound, s.round)
      maxRound = Math.max(maxRound, s.round)
    }
    bubbles = s.bubbles
    thinkers = s.thinkers
    sample = s
    if (i === 20 || i === 50) await page.screenshot({ path: `tests/.results/engine-${i}.png` })
    if (s.phase === 'report') break
  }

  const counts = { setuju: 0, netral: 0, menolak: 0 } as Record<string, number>
  Object.values(sample.stances).forEach((v) => counts[v]++)
  console.log('animasi terlihat:', [...seen].join(','), '| ronde', minRound, '->', maxRound, '| agen pernah bicara:', bubbles, '| agen pernah berpikir:', thinkers)
  console.log('kecepatan maks:', maxSpeed.toFixed(2), '| distribusi:', JSON.stringify(counts), '| di rintangan:', blocked.length)

  expect(seen.has('walk')).toBe(true)
  expect(seen.has('talk')).toBe(true) // pembicara dari event DISCUSSION
  expect(seen.has('listen')).toBe(true) // lawan bicara
  expect(bubbles).toBeGreaterThan(3)
  expect(maxRound).toBeGreaterThanOrEqual(1)
  expect(maxSpeed).toBeLessThan(2.2)
  expect(blocked).toEqual([])
  expect(counts.setuju + counts.netral + counts.menolak).toBe(50) // invarian PRD: total selalu 50
})
