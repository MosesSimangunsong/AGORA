import { readFileSync } from 'node:fs'
import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

test('halaman utama termuat tanpa error konsol dan canvas 3D tampil', async ({ page }, info) => {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  await page.goto('/')
  await expect(page.locator('canvas').first()).toBeVisible({ timeout: 30_000 })
  await page.waitForTimeout(2000)
  await page.screenshot({ path: `tests/.results/home-${info.project.name}.png` })
  expect(errors).toEqual([])
})

test('pemeriksaan aksesibilitas otomatis (axe-core)', async ({ page }, info) => {
  await page.goto('/')
  await page.locator('canvas').first().waitFor({ timeout: 30_000 })
  const { violations } = await new AxeBuilder({ page }).analyze()
  // Dicatat dulu, belum menggagalkan tes; pemeriksaan manual keyboard/fokus tetap perlu.
  console.log(`[axe ${info.project.name}]`, violations.map((v) => `${v.id}(${v.impact}) x${v.nodes.length}`).join(', ') || 'tidak ada pelanggaran')
})

// Memastikan GLB hasil ekspor Blender (tests/fixtures) bisa diurai oleh GLTFLoader three.js.
// Diurai di Node (bukan di halaman) karena import "three/..." tidak bisa di-resolve dari page.evaluate.
test('GLB dari Blender bisa diurai GLTFLoader', async () => {
  const { GLTFLoader } = await import('three/examples/jsm/loaders/GLTFLoader.js')
  const buf = readFileSync('tests/fixtures/sample-cube.glb')
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) as ArrayBuffer
  const gltf = await new GLTFLoader().parseAsync(ab, '')
  let meshes = 0
  gltf.scene.traverse((o) => {
    if ((o as { isMesh?: boolean }).isMesh) meshes++
  })
  expect(meshes).toBeGreaterThan(0)
})
