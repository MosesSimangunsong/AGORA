import { expect, test } from '@playwright/test'

// Kualitas gerak 50 orang saat tidak ada percakapan: menyebar ke seluruh map, gerak halus (tidak melompat,
// tidak berputar patah), tidak menembus rintangan, dan memakai variasi animasi.
// Tanpa backend: state diisi langsung lewat store.
test('50 orang menjelajah seluruh map dengan gerak yang halus', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(240_000)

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
    useSimulation.setState({ phase: 'world', scenario: 'uji gerak', personas })
  })
  await expect.poll(() => page.evaluate(() => window.__agora!.crowd.size), { timeout: 60_000 }).toBe(50)

  // Dikumpulkan di dalam halaman (dicuplik per frame, kira-kira tiap 0,25 detik) selama 80 detik, lalu diringkas.
  // Memakai requestAnimationFrame, bukan setInterval: timer bisa berbunyi beruntun setelah frame panjang sehingga selang
  // waktu tampak sangat pendek dan kecepatan terukur menggelembung.
  const stats = await page.evaluate(
    () =>
      new Promise<{
        coverage: number
        freeCells: number
        farTravellers: number
        maxSpeed: number
        maxAccel: number
        maxYawRate: number
        maxJump: number
        blocked: number
        anims: string[]
        samples: number
      }>((resolve) => {
        const { crowd, getNavSync } = window.__agora!
        const nav = getNavSync()!
        const CELL = 5
        const hw = 40
        const hd = 30
        const key = (x: number, z: number) => `${Math.floor((x + hw) / CELL)},${Math.floor((z + hd) / CELL)}`
        const free = new Set<string>()
        for (let x = -hw + CELL / 2; x < hw; x += CELL) for (let z = -hd + CELL / 2; z < hd; z += CELL) if (!nav.isBlocked(x, z)) free.add(key(x, z))
        const visited = new Set<string>()
        const start = new Map<string, [number, number]>()
        const far = new Set<string>()
        const prev = new Map<string, { x: number; z: number; yaw: number; speed: number }>()
        const anims = new Set<string>()
        let maxSpeed = 0
        let maxAccel = 0
        let maxYawRate = 0
        let maxJump = 0
        let blocked = 0
        let samples = 0
        const t0 = performance.now()
        let last = t0
        const tick = () => {
          const now = performance.now()
          if (now - last < 250) return void requestAnimationFrame(tick)
          const dt = (now - last) / 1000
          last = now
          for (const [id, e] of crowd) {
            anims.add(e.anim)
            visited.add(key(e.x, e.z))
            if (nav.isBlocked(e.x, e.z)) blocked++
            if (!start.has(id)) start.set(id, [e.x, e.z])
            const s0 = start.get(id)!
            if (Math.hypot(e.x - s0[0], e.z - s0[1]) > 18) far.add(id)
            const p = prev.get(id)
            if (p && dt > 0.05) {
              maxJump = Math.max(maxJump, Math.hypot(e.x - p.x, e.z - p.z) / dt)
              maxAccel = Math.max(maxAccel, Math.abs(e.speed - p.speed) / dt)
              const dyaw = Math.atan2(Math.sin(e.yaw - p.yaw), Math.cos(e.yaw - p.yaw))
              maxYawRate = Math.max(maxYawRate, Math.abs(dyaw) / dt)
            }
            maxSpeed = Math.max(maxSpeed, e.speed)
            prev.set(id, { x: e.x, z: e.z, yaw: e.yaw, speed: e.speed })
          }
          samples++
          if (now - t0 <= 80_000) return void requestAnimationFrame(tick)
          const hit = [...visited].filter((k) => free.has(k)).length
          resolve({ coverage: hit / free.size, freeCells: free.size, farTravellers: far.size, maxSpeed, maxAccel, maxYawRate, maxJump, blocked, anims: [...anims], samples })
        }
        requestAnimationFrame(tick)
      }),
  )

  await page.screenshot({ path: 'tests/.results/motion-spread.png' })
  console.log('liputan map:', (stats.coverage * 100).toFixed(0) + '%', 'dari', stats.freeCells, 'sel | orang yang pergi >18 m dari awal:', stats.farTravellers)
  console.log('kecepatan maks', stats.maxSpeed.toFixed(2), '| percepatan maks', stats.maxAccel.toFixed(1), '| laju putar maks', stats.maxYawRate.toFixed(1), '| lompatan maks', stats.maxJump.toFixed(2), '| di rintangan', stats.blocked, '| animasi', stats.anims.join(','))

  expect(stats.coverage).toBeGreaterThan(0.6) // menyebar ke sebagian besar map, tidak menumpuk di zona asal
  expect(stats.farTravellers).toBeGreaterThan(30) // sebagian besar orang benar-benar pergi jauh dari titik awal
  expect(stats.maxJump).toBeLessThan(2.6) // tidak ada teleport (kecepatan tampak per sampel)
  expect(stats.maxSpeed).toBeLessThan(2.2)
  expect(stats.maxAccel).toBeLessThan(6) // percepatan wajar, bukan hentakan
  expect(stats.maxYawRate).toBeLessThan(7) // putar badan lembut (batas fisik sekitar 3,6 rad/s)
  expect(stats.blocked).toBe(0)
  for (const a of ['walk', 'stroll', 'idle', 'turn']) expect(stats.anims).toContain(a)
})
