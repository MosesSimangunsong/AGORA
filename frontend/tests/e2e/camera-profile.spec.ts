import { expect, test } from '@playwright/test'

// Kamera geser bebas ala strategi + klik orang untuk membuka profil. Tanpa backend: state diisi lewat store.
async function openWorld(page: import('@playwright/test').Page, count = 10) {
  await page.goto('/')
  await page.locator('canvas').first().waitFor()
  await page.evaluate((n) => {
    const { useSimulation } = window.__agora!
    const zones = ['center', 'north', 'south', 'east', 'west']
    const personas = Array.from({ length: n }, (_, i) => ({
      id: `p${i + 1}`,
      name: `Orang ${i + 1}`,
      role: 'Warga',
      zone: zones[i % 5],
      appearance: 'casual',
      model: i + 1,
    }))
    useSimulation.setState({ phase: 'world', scenario: 'uji kamera', personas, stances: { p1: 'setuju' }, scores: { p1: 0.42 } })
  }, count)
  await expect.poll(() => page.evaluate(() => window.__agora!.crowd.size), { timeout: 60_000 }).toBe(count)
}

const targetOf = (page: import('@playwright/test').Page) =>
  page.evaluate(() => {
    const c = window.__agora!.three!.controls as { target: { x: number; z: number } }
    return { x: c.target.x, z: c.target.z }
  })

test('kamera bisa digeser ke seluruh map (bukan berpusat di tengah)', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'seret mouse hanya di desktop')
  await openWorld(page)
  const start = await targetOf(page)
  expect(Math.hypot(start.x, start.z)).toBeLessThan(1) // awalnya di tengah

  const box = (await page.locator('canvas').first().boundingBox())!
  const cx = box.x + box.width / 2
  const cy = box.y + box.height / 2
  // Seret kiri berkali-kali ke satu arah: titik pandang harus menjauh dari tengah, sampai batas map.
  for (let i = 0; i < 12; i++) {
    await page.mouse.move(cx + 300, cy)
    await page.mouse.down()
    await page.mouse.move(cx - 300, cy, { steps: 8 })
    await page.mouse.up()
  }
  await page.waitForTimeout(800)
  const moved = await targetOf(page)
  console.log('titik pandang setelah geser:', moved)
  expect(Math.hypot(moved.x - start.x, moved.z - start.z)).toBeGreaterThan(25)

  // Dibatasi di dalam map (setengah lebar 40 + margin 6).
  const nav = await page.evaluate(() => {
    const n = window.__agora!.getNavSync()!
    return { w: n.halfWidth, d: n.halfDepth }
  })
  expect(Math.abs(moved.x)).toBeLessThanOrEqual(nav.w + 6.01)
  expect(Math.abs(moved.z)).toBeLessThanOrEqual(nav.d + 6.01)

  // Kamera tidak boleh turun ke bawah tanah.
  const camY = await page.evaluate(() => (window.__agora!.three!.camera as { position: { y: number } }).position.y)
  expect(camY).toBeGreaterThan(1)
  await page.screenshot({ path: 'tests/.results/camera-pan.png' })
})

test('klik orang membuka profil, klik tanah / Esc menutupnya', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'klik presisi di desktop')
  await openWorld(page)

  // Perbesar ke p1 supaya mudah diklik, lalu hitung posisi layarnya.
  const pos = await page.evaluate(() => {
    const e = window.__agora!.crowd.get('p1')!
    const { camera, controls } = window.__agora!.three! as {
      camera: { position: { set: (x: number, y: number, z: number) => void } }
      controls: { target: { set: (x: number, y: number, z: number) => void }; update: () => void }
    }
    controls.target.set(e.x, 0, e.z)
    camera.position.set(e.x + 10, 9, e.z + 10)
    controls.update()
    return { x: e.x, z: e.z }
  })
  await page.waitForTimeout(600)
  // Orang berjalan terus, jadi posisi layarnya dihitung ulang tepat sebelum tiap klik.
  const screenPos = () =>
    page.evaluate(() => {
      const e = window.__agora!.crowd.get('p1')!
      const cam = window.__agora!.three!.camera as { updateMatrixWorld: () => void; position: { constructor: new (x: number, y: number, z: number) => { project: (c: unknown) => { x: number; y: number } } } }
      cam.updateMatrixWorld()
      const v = new cam.position.constructor(e.x, 1, e.z).project(cam)
      const r = document.querySelector('canvas')!.getBoundingClientRect()
      return { x: r.left + ((v.x + 1) / 2) * r.width, y: r.top + ((1 - v.y) / 2) * r.height }
    })
  const clickP1 = async () => {
    for (let i = 0; i < 6; i++) {
      const at = await screenPos()
      await page.mouse.click(at.x, at.y)
      if (await page.getByRole('complementary', { name: /Profil Orang 1/ }).isVisible()) return
      await page.waitForTimeout(150)
    }
  }
  console.log('p1 di', pos)
  const screen = { x: 8, y: 8 }

  await clickP1()
  const panel = page.getByRole('complementary', { name: /Profil Orang 1/ })
  await expect(panel).toBeVisible()
  await expect(panel).toContainText('Setuju')
  await expect(panel).toContainText('0.42')
  await expect(panel).toContainText('Warga')
  await expect(panel).toContainText('Sedang')
  await page.screenshot({ path: 'tests/.results/profile-open.png' })

  // Klik tanah kosong menutup.
  await page.mouse.click(screen.x, screen.y)
  await expect(panel).toBeHidden()

  // Buka lagi lalu tutup dengan Esc.
  await clickP1()
  await expect(panel).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(panel).toBeHidden()
})

test('riwayat ucapan dan perubahan sikap muncul di profil', async ({ page }, info) => {
  test.skip(info.project.name !== 'desktop', 'cukup satu ukuran layar')
  await openWorld(page, 4)
  await page.evaluate(() => {
    const s = window.__agora!.useSimulation.getState()
    s.setRound(2)
    s.showLine('p1', 'Saya khawatir soal biayanya.')
    s.setStance('p1', 'menolak', -0.31)
    s.select('p1')
  })
  const panel = page.getByRole('complementary', { name: /Profil Orang 1/ })
  await expect(panel).toContainText('Saya khawatir soal biayanya.')
  await expect(panel).toContainText('Sikap berubah menjadi menolak')
  await expect(panel).toContainText('Ronde 2')
  await panel.getByRole('button', { name: /Ikuti dengan kamera/ }).click()
  await expect(panel.getByRole('button', { name: /Berhenti mengikuti/ })).toBeVisible()
})
