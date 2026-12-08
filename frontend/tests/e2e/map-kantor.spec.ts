import { writeFileSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'

// Map tema kantor (?map=kantor): file yang dimuat, slot spawn unik, dan run engine 5 ronde dengan
// pengukuran jarak antar agen dan ke rintangan. Data map: frontend/public/models/maps/kantor (assets/maps/kantor).

function watchErrors(page: Page) {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text())
  })
  return errors
}

test('?map=kantor memuat map.glb dan map.json kantor tanpa model desa', async ({ page }, info) => {
  const errors = watchErrors(page)
  const models: { url: string; status: number; type: string }[] = []
  page.on('response', (r) => {
    if (r.url().includes('/models/') && !/person\d+\.glb/.test(r.url())) models.push({ url: new URL(r.url()).pathname, status: r.status(), type: r.headers()['content-type'] ?? '' })
  })
  await page.goto('/?map=kantor')
  await expect(page.locator('canvas').first()).toBeVisible({ timeout: 30_000 })
  await expect.poll(() => page.evaluate(() => !!window.__agora?.getNavSync()), { timeout: 20_000 }).toBe(true)
  await page.waitForTimeout(3000)
  await page.screenshot({ path: `tests/.results/map-kantor-${info.project.name}.png` })

  const glb = models.find((m) => m.url === '/models/maps/kantor/map.glb')
  const json = models.find((m) => m.url === '/models/maps/kantor/map.json')
  expect(glb?.status).toBe(200)
  expect(glb?.type).not.toContain('text/html')
  expect(json?.status).toBe(200)
  expect(json?.type).toContain('json')
  expect(models.map((m) => m.url)).not.toContain('/models/map.glb')
  expect(models.map((m) => m.url)).not.toContain('/models/map.json')
  expect(models.map((m) => m.url)).not.toContain('/models/garden.glb')

  const nav = await page.evaluate(() => {
    const n = window.__agora!.getNavSync()!
    return { w: n.halfWidth, h: n.halfDepth, zones: Object.keys(n.zones).sort(), slots: Object.values(n.spawnSlots).flat().length }
  })
  expect(nav).toEqual({ w: 32, h: 26, zones: ['center', 'east', 'north', 'south', 'west'], slots: 50 })
  expect(errors).toEqual([])
})

test('tema tidak dikenal kembali ke map desa dengan peringatan', async ({ page }) => {
  const warnings: string[] = []
  page.on('console', (m) => {
    if (m.type() === 'warning') warnings.push(m.text())
  })
  const jsonReq = page.waitForRequest((r) => r.url().endsWith('/models/map.json'), { timeout: 30_000 })
  await page.goto('/?map=../../etc')
  await jsonReq
  expect(warnings.some((w) => w.includes('tidak dikenal'))).toBe(true)
})

test('50 agen mendapat slot spawn unik di zonanya', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  await page.goto('/?map=kantor')
  await expect.poll(() => page.evaluate(() => !!window.__agora?.getNavSync()), { timeout: 20_000 }).toBe(true)
  await page.evaluate(() => {
    const zones = ['center', 'north', 'south', 'east', 'west']
    const personas = Array.from({ length: 50 }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
    window.__agora!.useSimulation.setState({ phase: 'world', scenario: 'uji spawn', personas })
  })
  await expect.poll(() => page.evaluate(() => window.__agora!.crowd.size), { timeout: 30_000 }).toBe(50)
  const r = await page.evaluate(() => {
    const a = window.__agora!
    const nav = a.getNavSync()!
    const people = a.useSimulation.getState().personas
    const slots = nav.assignSpawns(people.map((p) => ({ id: p.id, zone: p.zone })))
    const pts = people.map((p) => ({ id: p.id, zone: p.zone, p: slots.get(p.id)! }))
    let minPair = Infinity
    for (let i = 0; i < pts.length; i++)
      for (let j = i + 1; j < pts.length; j++) minPair = Math.min(minPair, Math.hypot(pts[i].p[0] - pts[j].p[0], pts[i].p[1] - pts[j].p[1]))
    const outside = pts.filter(({ zone, p }) => Math.hypot(p[0] - nav.zones[zone].center[0], p[1] - nav.zones[zone].center[1]) > nav.zones[zone].radius)
    const blocked = pts.filter(({ p }) => nav.isBlocked(p[0], p[1]))
    // Agen yang belum mulai berjalan harus berdiri tepat di slotnya.
    const placedOnSlot = pts.filter(({ id, p }) => {
      const e = a.crowd.get(id)
      return e && Math.hypot(e.x - p[0], e.z - p[1]) < 0.05
    }).length
    const again = nav.assignSpawns(people.map((p) => ({ id: p.id, zone: p.zone })))
    const stable = pts.every(({ id, p }) => again.get(id)![0] === p[0] && again.get(id)![1] === p[1])
    return { count: slots.size, unique: new Set(pts.map(({ p }) => p.join(','))).size, minPair, outside: outside.length, blocked: blocked.length, placedOnSlot, stable }
  })
  console.log('spawn:', JSON.stringify(r))
  expect(r.count).toBe(50)
  expect(r.unique).toBe(50)
  expect(r.minPair).toBeGreaterThanOrEqual(1.5 - 1e-6)
  expect(r.outside).toBe(0)
  expect(r.blocked).toBe(0)
  expect(r.stable).toBe(true)
  expect(r.placedOnSlot).toBeGreaterThan(40) // sebagian kecil mungkin sudah mulai melangkah saat dibaca
})

// Run engine demo (tanpa LLM) 5 ronde. Memerlukan backend (npm run dev dari root). Map desa dijalankan dengan
// seed yang sama sebagai pembanding, supaya perilaku navigasi lama terpisah dari efek map kantor.
for (const map of ['kantor', 'desa']) test(`run engine 5 ronde di ${map}: jarak antar agen dan ke rintangan`, async ({ page, request }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(420_000)
  const profiles = await request.get('/api/demo/profiles').catch(() => null)
  test.skip(!profiles || !profiles.ok(), 'backend tidak berjalan')
  const profile = ((await profiles!.json()) as { id: string }[])[0].id
  const errors = watchErrors(page)
  await page.goto(`/?map=${map}`)
  await expect.poll(() => page.evaluate(() => !!window.__agora?.getNavSync()), { timeout: 20_000 }).toBe(true)
  const seed = 20261208
  await page.evaluate(([p, s]) => window.__agora!.startEngine(p as string, s as number), [profile, seed])
  await expect.poll(() => page.evaluate(() => window.__agora!.crowd.size), { timeout: 60_000 }).toBe(50)
  await page.mouse.move(720, 450)
  for (let i = 0; i < 12; i++) await page.mouse.wheel(0, -300)

  // Sampel posisi tiap 250 ms di dalam halaman; jarak minimum dihitung sebagai disk tersapu antar sampel.
  const result = await page.evaluate(async () => {
    const a = window.__agora!
    const nav = a.getNavSync()!
    const boxes = Object.entries(nav.bounds).map(([k, b]) => ({ k, x0: b.min[0], z0: b.min[2], x1: b.max[0], z1: b.max[2] }))
    const boxDist = (x: number, z: number, b: (typeof boxes)[number]) => Math.hypot(Math.max(b.x0 - x, 0, x - b.x1), Math.max(b.z0 - z, 0, z - b.z1))
    const swept = (a0: P, a1: P, b0: P, b1: P) => {
      const dx = a0[0] - b0[0], dz = a0[1] - b0[1]
      const vx = a1[0] - a0[0] - (b1[0] - b0[0]), vz = a1[1] - a0[1] - (b1[1] - b0[1])
      const vv = vx * vx + vz * vz
      const t = vv > 0 ? Math.max(0, Math.min(1, -(dx * vx + dz * vz) / vv)) : 0
      return Math.hypot(dx + t * vx, dz + t * vz)
    }
    type P = [number, number]
    let prev = new Map<string, P>()
    let minPair = { d: Infinity, t: 0, ids: '' }
    let minObs = { d: Infinity, t: 0, id: '', box: '' }
    const under06: string[] = []
    const under11 = new Set<string>()
    const obsUnder055: string[] = []
    let frames = 0
    let maxRound = 0
    const anims = new Set<string>()
    const t0 = performance.now()
    let raf = 0
    const count = () => {
      frames++
      raf = requestAnimationFrame(count)
    }
    raf = requestAnimationFrame(count)
    while (performance.now() - t0 < 360_000) {
      await new Promise((r) => setTimeout(r, 250))
      const t = Math.round((performance.now() - t0) / 100) / 10
      const st = a.useSimulation.getState()
      maxRound = Math.max(maxRound, st.round)
      const cur = new Map<string, P>([...a.crowd].map(([id, e]) => [id, [e.x, e.z] as P]))
      for (const e of a.crowd.values()) anims.add(e.anim)
      const ids = [...cur.keys()]
      for (let i = 0; i < ids.length; i++) {
        const A1 = cur.get(ids[i])!
        const A0 = prev.get(ids[i]) ?? A1
        for (const b of boxes) {
          const d = Math.min(boxDist(A1[0], A1[1], b), boxDist((A0[0] + A1[0]) / 2, (A0[1] + A1[1]) / 2, b))
          if (d < minObs.d) minObs = { d, t, id: ids[i], box: b.k }
          if (d < 0.55) obsUnder055.push(`${t}s ${ids[i]}~${b.k} ${d.toFixed(2)}`)
        }
        for (let j = i + 1; j < ids.length; j++) {
          const B1 = cur.get(ids[j])!
          const B0 = prev.get(ids[j]) ?? B1
          const d = swept(A0, A1, B0, B1)
          if (d < minPair.d) minPair = { d, t, ids: `${ids[i]}/${ids[j]}` }
          if (d < 0.6) under06.push(`${t}s ${ids[i]}/${ids[j]} ${d.toFixed(2)}`)
          if (d < 1.1) under11.add(`${ids[i]}/${ids[j]}`)
        }
      }
      prev = cur
      if (st.phase === 'report') break
    }
    cancelAnimationFrame(raf)
    const seconds = (performance.now() - t0) / 1000
    return {
      seconds: Math.round(seconds),
      fps: +(frames / seconds).toFixed(1),
      maxRound,
      phase: a.useSimulation.getState().phase,
      anims: [...anims].sort(),
      minPair: { ...minPair, d: +minPair.d.toFixed(3) },
      minObs: { ...minObs, d: +minObs.d.toFixed(3) },
      pairsUnder06: under06.length,
      under06: under06.slice(0, 12),
      pairsUnder11: under11.size,
      obsUnder055: obsUnder055.length,
      obsSamples: obsUnder055.slice(0, 12),
    }
  })
  const summary = { map, seed, profile, viewport: page.viewportSize(), ...result }
  console.log(`${map} run:`, JSON.stringify(summary))
  writeFileSync(`tests/.results/map-${map}-run.json`, JSON.stringify(summary, null, 1))
  await page.screenshot({ path: `tests/.results/map-${map}-run.png` })
  expect(result.maxRound).toBe(5)
  expect(result.anims).toEqual(expect.arrayContaining(['walk', 'talk', 'listen']))
  expect(errors).toEqual([])
})
