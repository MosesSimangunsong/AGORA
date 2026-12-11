import { expect, test } from '@playwright/test'
import { frame, installHelpers, OUT, pin, setupWorld, stateOf } from './ms1-helpers'

// MS-1: rekaman video gestur dari dekat di aplikasi (bukti). Disimpan ke docs/tiket/ms-1-bukti/app/ms1-gestures.webm.

installHelpers()
test.use({ video: { mode: 'on', size: { width: 1280, height: 800 } }, viewport: { width: 1280, height: 800 } })
test('MS-1: rekaman gestur dari dekat (bukti video)', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  test.setTimeout(120_000)
  await setupWorld(page, 'kantor', 2)
  await pin(page, 'p1')
  await frame(page, 'p1', 2.5, 0.3)
  await page.waitForTimeout(1200)
  for (const g of ['wave', 'surprised', 'thumbs_up', 'think', 'confused', 'point', 'nod', 'clap', 'sad', 'explain']) {
    await frame(page, 'p1', 2.5, 0.3)
    await page.evaluate((gg) => window.__agora!.react('p1', { gesture: gg as never, source: 'video', priority: 4 }), g)
    await expect.poll(async () => (await stateOf(page, 'p1'))?.clip, { timeout: 9_000 }).toMatch(/^G_/)
    await expect.poll(async () => (await stateOf(page, 'p1'))?.clip, { timeout: 9_000 }).toBe('Listen')
    await page.waitForTimeout(500)
  }
  await page.close()
  await page.video()!.saveAs(`${OUT}/ms1-gestures.webm`)
})
