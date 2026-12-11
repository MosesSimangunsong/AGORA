import { expect, test } from '@playwright/test'
import { frame, installHelpers, OUT, pin, setupWorld, stateOf, watchErrors } from './ms1-helpers'

// MS-1: ekspresi wajah dan gestur karakter di aplikasi sungguhan (model GLB hasil rig_character.py).
// Bukti: klip G_* benar-benar diputar, otot wajah (morph target) bergerak sesuai ekspresi, karakter kembali ke
// keadaan semula sesudahnya, sela antar gestur, dan semua map. Tangkapan layar dan video: docs/tiket/ms-1-bukti/app/.

// Disimpan di luar tests/.results (folder itu dikosongkan Playwright tiap kali tes dijalankan).
installHelpers()

// Gestur wajib MS-1 dan ciri wajah yang harus terlihat pada puncaknya.
const GESTURE_CASES: { gesture: string; clip: string; peak: number; expect: Record<string, number> }[] = [
  { gesture: 'surprised', clip: 'G_Surprised', peak: 1.0, expect: { EyeWide: 0.5, BrowUp_L: 0.5, JawOpen: 0.25 } },
  { gesture: 'thumbs_up', clip: 'G_ThumbsUp', peak: 1.1, expect: { Smile_L: 0.3, Smile_R: 0.3 } },
  { gesture: 'wave', clip: 'G_Wave', peak: 1.1, expect: { Smile_L: 0.3 } },
  { gesture: 'nod', clip: 'G_Nod', peak: 0.6, expect: { Smile_L: 0.15 } },
  { gesture: 'point', clip: 'G_Point', peak: 1.0, expect: { BrowDown: 0.05 } },
  { gesture: 'think', clip: 'G_Think', peak: 1.6, expect: { BrowDown: 0.2 } },
  { gesture: 'confused', clip: 'G_Confused', peak: 1.0, expect: { BrowUp_L: 0.4 } },
  { gesture: 'clap', clip: 'G_Clap', peak: 1.1, expect: { Smile_L: 0.4 } },
  { gesture: 'sad', clip: 'G_Sad', peak: 2.0, expect: { BrowInnerUp: 0.5, Frown: 0.4 } },
  { gesture: 'explain', clip: 'G_Explain', peak: 1.4, expect: { BrowUp_L: 0.1 } },
]

test('MS-1: tiap gestur diputar dengan wajah yang sesuai lalu kembali ke keadaan semula', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(240_000)
  const errors = watchErrors(page)
  await setupWorld(page, 'kantor', 4)
  await pin(page, 'p1')
  await page.waitForTimeout(1500)
  const report: Record<string, unknown> = {}
  for (const c of GESTURE_CASES) {
    await frame(page, 'p1')
    const before = await stateOf(page, 'p1')
    expect(before?.clip.startsWith('G_')).toBe(false)
    await page.evaluate((g) => window.__agora!.react('p1', { gesture: g as never, source: 'e2e', priority: 4 }), c.gesture)
    await page.waitForTimeout(c.peak * 1000)
    const peak = await stateOf(page, 'p1')
    await page.screenshot({ path: `${OUT}/gesture-${c.gesture}.png` })
    expect(peak?.clip, c.gesture).toBe(c.clip)
    for (const [k, v] of Object.entries(c.expect)) expect(peak!.face[k], `${c.gesture}: ${k}`).toBeGreaterThanOrEqual(v)
    // kembali: klip gestur berakhir sendiri dan berpindah lagi ke klip keadaan (Listen)
    await expect.poll(async () => (await stateOf(page, 'p1'))?.clip, { timeout: 8_000 }).toBe('Listen')
    await page.waitForTimeout(900)
    report[c.gesture] = { peakFace: peak!.face, after: (await stateOf(page, 'p1'))?.face }
  }
  console.log('MS1_GESTURES', JSON.stringify(report))
  expect(errors).toEqual([])
})

test('MS-1: ekspresi wajah saja (tanpa gestur) untuk enam emosi dasar', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(120_000)
  const errors = watchErrors(page)
  await setupWorld(page, 'kantor', 2)
  await pin(page, 'p2')
  await page.waitForTimeout(1500)
  const cases: [string, Record<string, number>][] = [
    ['neutral', {}],
    ['surprised', { EyeWide: 0.7, BrowUp_R: 0.7 }],
    ['happy', { Smile_L: 0.6, Squint: 0.3 }],
    ['sad', { BrowInnerUp: 0.7, Frown: 0.5 }],
    ['confused', { BrowUp_L: 0.6, BrowDown: 0.15 }],
    ['approval', { Smile_R: 0.4 }],
  ]
  for (const [expression, want] of cases) {
    await frame(page, 'p2', 1.1, 0.15)
    await page.evaluate((e) => window.__agora!.react('p2', { expression: e as never, hold: 2, source: 'e2e', priority: 4 }), expression)
    await page.waitForTimeout(900)
    await page.screenshot({ path: `${OUT}/face-${expression}.png` })
    const s = await stateOf(page, 'p2')
    expect(s?.clip.startsWith('G_')).toBe(false) // tanpa gestur: badan tetap di klip keadaannya
    for (const [k, v] of Object.entries(want)) expect(s!.face[k], `${expression}: ${k}`).toBeGreaterThanOrEqual(v)
    if (expression === 'neutral') expect(s!.face.Smile_L).toBeLessThan(0.2)
    await page.waitForTimeout(2600) // ekspresi dilepas lembut sebelum yang berikutnya
  }
  expect(errors).toEqual([])
})

test('MS-1: gestur prioritas lebih tinggi menyela; yang lebih rendah tidak', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(90_000)
  await setupWorld(page, 'kantor', 1)
  await pin(page, 'p1')
  await page.waitForTimeout(1000)
  await page.evaluate(() => window.__agora!.react('p1', { gesture: 'think', source: 'e2e', priority: 2 }))
  await expect.poll(async () => (await stateOf(page, 'p1'))?.clip).toBe('G_Think')
  await page.waitForTimeout(700)
  await page.evaluate(() => window.__agora!.react('p1', { gesture: 'nod', source: 'e2e', priority: 1 }))
  await page.waitForTimeout(400)
  expect((await stateOf(page, 'p1'))?.clip).toBe('G_Think') // anggukan ambient tidak memotong
  await page.evaluate(() => window.__agora!.react('p1', { gesture: 'surprised', source: 'e2e', priority: 3 }))
  await expect.poll(async () => (await stateOf(page, 'p1'))?.clip).toBe('G_Surprised')
  await frame(page, 'p1')
  await page.waitForTimeout(800)
  await page.screenshot({ path: `${OUT}/interrupt-surprised.png` })
  await expect.poll(async () => (await stateOf(page, 'p1'))?.clip, { timeout: 8_000 }).toBe('Listen')
})

for (const map of ['', 'kantor', 'sekolah', 'city']) {
  test(`MS-1: gestur jalan di map ${map || 'desa'} untuk beberapa model karakter`, async ({ page }, info) => {
    test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
    test.setTimeout(120_000)
    const errors = watchErrors(page)
    await setupWorld(page, map, 4)
    for (const id of ['p1', 'p2', 'p3', 'p4']) await pin(page, id)
    const gestures = ['wave', 'thumbs_up', 'surprised', 'clap']
    for (let i = 0; i < 4; i++) {
      const g = gestures[i]
      await page.evaluate(([a, gg]) => window.__agora!.react(a, { gesture: gg as never, source: 'e2e', priority: 4 }), [`p${i + 1}`, g] as const)
    }
    await page.waitForTimeout(1100)
    const clips = await Promise.all(['p1', 'p2', 'p3', 'p4'].map(async (id) => (await stateOf(page, id))?.clip))
    expect(clips).toEqual(['G_Wave', 'G_ThumbsUp', 'G_Surprised', 'G_Clap'])
    for (const id of ['p1', 'p3']) {
      await frame(page, id, 3.2, 0.4)
      await page.waitForTimeout(150)
      await page.screenshot({ path: `${OUT}/map-${map || 'desa'}-${id}.png` })
    }
    expect(errors).toEqual([])
  })
}

test('MS-1: pemicu dari event engine (sapaan, gestur pembicara, perubahan sikap, pengumuman), tanpa teks emosi', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(180_000)
  const errors = watchErrors(page)
  await setupWorld(page, 'kantor', 6)
  const base = { zone_id: 'center', cause_event_ids: [], state_patch: {} }
  await page.evaluate((b) => {
    const a = window.__agora!
    const d = new a.Director()
    ;(window as unknown as { __dir: unknown }).__dir = d
    d.enqueue({ ...b, event_id: 'e1', sequence_no: 1, round: 1, type: 'DISCUSSION', actor_ids: ['p1'], target_ids: ['p2'],
      payload: { dialogue: 'Saya sangat mendukung rencana ini, hasilnya bagus untuk kita semua!', emotion: 'antusias', expressed_stance: 'support' } } as never)
    d.enqueue({ ...b, event_id: 'e2', sequence_no: 2, round: 1, type: 'STANCE_CHANGE', actor_ids: ['p2'], target_ids: [], cause_event_ids: ['e1'], payload: {},
      state_patch: { p2: { stance_before: 0.0, stance_after: 0.45, label_before: 'neutral', label_after: 'support' } } } as never)
  }, base)
  const log = () => page.evaluate(() => window.__agora!.reactionLog.map((r) => `${r.agentId}:${r.gesture ?? '-'}:${r.expression ?? '-'}:${r.source}`))
  // keduanya berjalan ke titik temu; saat bertemu pendengar menyapa, pembicara memperagakan emosinya
  await expect.poll(log, { timeout: 90_000 }).toContain('p1:fist_pump:happy:discussion:speaker')
  expect(await log()).toContain('p2:wave:happy:meet:greeting')
  await expect.poll(async () => (await stateOf(page, 'p1'))?.clip, { timeout: 5_000 }).toBe('G_FistPump')
  await frame(page, 'p1', 3.4, 0.9)
  await page.waitForTimeout(500)
  await page.screenshot({ path: `${OUT}/engine-discussion.png` })
  // gelembung hanya berisi ucapan; tidak ada label emosi
  const bubble = await page.locator('.bubble').first().innerText()
  expect(bubble).toContain('Saya sangat mendukung')
  expect(bubble.toLowerCase()).not.toContain('antusias')
  expect(await page.locator('.bubble .emotion').count()).toBe(0)
  // setelah percakapan selesai, sikap p2 berubah ke setuju -> jempol
  await expect.poll(log, { timeout: 60_000 }).toContain('p2:thumbs_up:approval:stance:support')
  await expect.poll(async () => (await stateOf(page, 'p2'))?.clip, { timeout: 5_000 }).toBe('G_ThumbsUp')
  await frame(page, 'p2', 2.8, 0.4)
  await page.waitForTimeout(700)
  await page.screenshot({ path: `${OUT}/engine-stance-thumbs-up.png` })
  // pengumuman: orang yang berdiri bereaksi (kaget / berpikir / mengangguk), tidak serempak
  await page.evaluate((b) => {
    const d = (window as unknown as { __dir: { enqueue(e: unknown): void } }).__dir
    d.enqueue({ ...b, zone_id: null, event_id: 'e3', sequence_no: 3, round: 2, type: 'ANNOUNCEMENT', actor_ids: [], target_ids: [], payload: { text: 'Kantor pindah ke gedung baru bulan depan.' } })
  }, base)
  await expect.poll(async () => (await log()).filter((l) => l.endsWith(':announcement')).length, { timeout: 20_000 }).toBeGreaterThan(0)
  console.log('MS1_TRIGGERS', JSON.stringify(await log()))
  expect(errors).toEqual([])
})


test('MS-1: menunjuk ke sasaran tertentu (badan berputar menghadap sasaran sambil mengangkat lengan)', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(90_000)
  await setupWorld(page, 'kantor', 1)
  await pin(page, 'p1')
  await page.waitForTimeout(800)
  const target = await page.evaluate(() => {
    const e = window.__agora!.crowd.get('p1')!
    // sasaran 90 derajat di kiri badan, 6 m jauhnya
    const yaw = e.yaw + Math.PI / 2
    const t: [number, number] = [e.x + Math.sin(yaw) * 6, e.z + Math.cos(yaw) * 6]
    window.__agora!.react('p1', { gesture: 'point', target: t, source: 'e2e', priority: 4 })
    return { t, yaw0: e.yaw }
  })
  await page.waitForTimeout(1300)
  const r = await page.evaluate((t) => {
    const e = window.__agora!.crowd.get('p1')!
    const want = Math.atan2(t[0] - e.x, t[1] - e.z)
    return { err: Math.abs(Math.atan2(Math.sin(want - e.yaw), Math.cos(want - e.yaw))), anim: e.anim }
  }, target.t)
  expect(r.err).toBeLessThan(0.2) // sudah menghadap sasaran
  expect((await stateOf(page, 'p1'))?.clip).toBe('G_Point')
  await frame(page, 'p1', 3.2, 1.0)
  await page.waitForTimeout(150)
  await page.screenshot({ path: `${OUT}/point-target.png` })
})

test('MS-1: performa 50 orang, tanpa gestur vs semua bergestur bergiliran', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(180_000)
  await setupWorld(page, '', 50)
  await page.mouse.move(720, 450)
  for (let i = 0; i < 40; i++) await page.mouse.wheel(0, -300)
  await page.waitForTimeout(4000)
  const measure = (withGestures: boolean) =>
    page.evaluate(
      (g) =>
        new Promise<{ fps: number; p95: number }>((resolve) => {
          const a = window.__agora!
          const list = ['surprised', 'thumbs_up', 'wave', 'nod', 'point', 'think', 'confused', 'explain'] as const
          let n = 0
          let k = 0
          const dts: number[] = []
          const t0 = performance.now()
          let last = t0
          const timer = g
            ? setInterval(() => {
                // 10 orang memulai gestur tiap 0,5 dtk: sebagian besar dari 50 orang bergestur bersamaan
                for (let j = 0; j < 10; j++, k++) {
                  const id = `p${(k % 50) + 1}`
                  a.react(id, { gesture: list[k % list.length], source: 'e2e:perf', priority: 4 })
                }
              }, 500)
            : 0
          const tick = () => {
            const now = performance.now()
            dts.push(now - last)
            last = now
            n++
            if (now - t0 > 6000) {
              clearInterval(timer)
              dts.sort((x, y) => x - y)
              resolve({ fps: n / ((now - t0) / 1000), p95: dts[Math.floor(dts.length * 0.95)] })
            } else requestAnimationFrame(tick)
          }
          requestAnimationFrame(tick)
        }),
      withGestures,
    )
  const idle = await measure(false)
  const busy = await measure(true)
  const playing = await page.evaluate(() => {
    let c = 0
    window.__agora!.three!.scene.traverse((o: { userData: { agoraClip?: string } }) => {
      if (o.userData.agoraClip?.startsWith('G_')) c++
    })
    return c
  })
  console.log(`FPS 50 orang: diam ${idle.fps.toFixed(1)} (p95 ${idle.p95.toFixed(1)} ms), bergestur ${busy.fps.toFixed(1)} (p95 ${busy.p95.toFixed(1)} ms), klip G_* aktif di akhir: ${playing}`)
  await page.screenshot({ path: `${OUT}/perf-50-gestures.png` })
  expect(busy.fps).toBeGreaterThan(idle.fps * 0.8) // gestur tidak menurunkan FPS lebih dari 20%
})
