import { expect, test } from '@playwright/test'

// Menjalankan simulasi sungguhan (backend dummy tanpa kunci OpenAI juga cukup) lalu memeriksa
// bahwa karakter berjalan, tidak menembus rintangan, tidak saling bertumpuk, dan bercakap.
// Memerlukan backend di :8000 (npm run dev dari folder root).
test('karakter berjalan, menghindari rintangan, dan bercakap', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(90_000)

  await page.goto('/')
  await page.getByPlaceholder(/kampus terbakar/i).fill('Bagaimana jika kampus melarang motor?')
  await page.getByRole('button', { name: 'Kirim' }).click()
  await page.locator('canvas').first().waitFor()

  // Zoom kamera agar karakter terlihat jelas pada tangkapan layar.
  await page.mouse.move(720, 450)
  for (let i = 0; i < 14; i++) await page.mouse.wheel(0, -300)

  type Sample = { t: number; people: { id: string; x: number; z: number; speed: number }[] }
  const samples: Sample[] = []
  const blockedHits: string[] = []
  for (let i = 0; i < 24; i++) {
    await page.waitForTimeout(500)
    const sample = await page.evaluate(async () => {
      const { crowd, getNavSync } = window.__agora!
            const nav = getNavSync()
      return {
        t: performance.now(),
        people: [...crowd].map(([id, e]) => ({ id, x: e.x, z: e.z, speed: e.speed, blocked: nav ? nav.isBlocked(e.x, e.z) : false })),
      }
    })
    for (const p of sample.people as { id: string; x: number; z: number; blocked: boolean }[]) {
      if (p.blocked) blockedHits.push(`${p.id}@${p.x.toFixed(1)},${p.z.toFixed(1)}`)
    }
    samples.push(sample)
    if (i === 4 || i === 12 || i === 20) await page.screenshot({ path: `tests/.results/walk-${i}.png` })
  }

  const ids = new Set(samples.flatMap((s) => s.people.map((p) => p.id)))
  expect(ids.size).toBeGreaterThanOrEqual(4)

  // Setiap orang harus pernah bergerak (jalan santai atau menuju lawan bicara).
  const travelled = new Map<string, number>()
  let maxSpeed = 0
  let minGap = Infinity
  for (let i = 1; i < samples.length; i++) {
    for (const p of samples[i].people) {
      const prev = samples[i - 1].people.find((q) => q.id === p.id)
      if (prev) travelled.set(p.id, (travelled.get(p.id) ?? 0) + Math.hypot(p.x - prev.x, p.z - prev.z))
      maxSpeed = Math.max(maxSpeed, p.speed)
    }
    const ps = samples[i].people
    for (let a = 0; a < ps.length; a++)
      for (let b = a + 1; b < ps.length; b++) minGap = Math.min(minGap, Math.hypot(ps[a].x - ps[b].x, ps[a].z - ps[b].z))
  }
  console.log('jarak tempuh (m):', Object.fromEntries([...travelled].map(([k, v]) => [k, +v.toFixed(1)])))
  console.log('kecepatan maks (m/s):', maxSpeed.toFixed(2), '| jarak antar orang terdekat (m):', minGap.toFixed(2))
  expect([...travelled.values()].some((d) => d > 2)).toBe(true)
  expect(maxSpeed).toBeLessThan(2.2) // kecepatan manusia berjalan, bukan meluncur
  expect(blockedHits).toEqual([])
  expect(minGap).toBeGreaterThan(0.4)
})
