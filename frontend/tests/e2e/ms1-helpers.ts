import { mkdirSync } from 'node:fs'
import { expect, test, type Page } from '@playwright/test'

// Alat bersama tes MS-1 (expressions.spec.ts dan expressions-video.spec.ts).

export const OUT = '../docs/tiket/ms-1-bukti/app'
mkdirSync(OUT, { recursive: true })

export function watchErrors(page: Page) {
  const errors: string[] = []
  page.on('pageerror', (e) => errors.push(e.message))
  page.on('console', (m) => {
    // 502 = backend FastAPI (/api) tidak dijalankan; tidak berkaitan dengan karakter
    if (m.type() === 'error' && !m.text().includes('502')) errors.push(m.text())
  })
  return errors
}

/** Membuka map dengan n orang (model person1..n) dan menunggu semuanya berdiri di dunia. */
export async function setupWorld(page: Page, map: string, n: number) {
  await page.goto(map ? `/?map=${map}` : '/')
  await expect.poll(() => page.evaluate(() => !!window.__agora?.getNavSync()), { timeout: 30_000 }).toBe(true)
  await page.evaluate((count) => {
    const zones = ['center', 'north', 'south', 'east', 'west']
    const personas = Array.from({ length: count }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Uji', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
    window.__agora!.useSimulation.setState({ phase: 'world', scenario: 'uji MS-1', personas })
  }, n)
  await expect.poll(() => page.evaluate(() => window.__agora!.crowd.size), { timeout: 30_000 }).toBe(n)
  await expect.poll(() => page.evaluate((c) => modelsLoaded(c), n), { timeout: 60_000 }).toBe(true)
}

declare global {
  function modelsLoaded(n: number): boolean
}

/** Menahan orang di tempat (interaksi "mendengar" tanpa lawan) supaya tidak berjalan santai selama uji. */
export async function pin(page: Page, id: string) {
  await page.evaluate((agent) => {
    const s = window.__agora!.useSimulation.getState()
    s.setInteractions({ [agent]: { id: 900000 + Number(agent.slice(1)), role: 'listen', partnerId: null, stand: null, duration: 9999 } })
  }, id)
  await expect.poll(() => page.evaluate((a) => window.__agora!.crowd.get(a)?.speed ?? 1, id), { timeout: 10_000 }).toBeLessThan(0.02)
}

/** Kamera menghadap wajah dan badan orang ini dari depan (agak menyamping). */
export async function frame(page: Page, id: string, dist = 2.6, side = 0.35) {
  await page.evaluate(
    ([agent, d, sd]) => {
      const a = window.__agora!
      const e = a.crowd.get(agent as string)!
      const cam = a.three!.camera as { position: { set(x: number, y: number, z: number): void } }
      const c = a.three!.controls as {
        target: { set(x: number, y: number, z: number): void }
        minDistance: number
        minPolarAngle: number
        maxPolarAngle: number
        update(): void
      }
      const yaw = e.yaw + (sd as number)
      c.minDistance = 0.5
      c.minPolarAngle = 0
      c.maxPolarAngle = Math.PI
      c.target.set(e.x, 1.25, e.z)
      cam.position.set(e.x + Math.sin(yaw) * (d as number), 1.55, e.z + Math.cos(yaw) * (d as number))
      c.update()
    },
    [id, dist, side] as const,
  )
}

/** Klip yang sedang diputar dan nilai otot wajah orang ini. */
export async function stateOf(page: Page, id: string) {
  return page.evaluate((agent) => {
    let out: { clip: string; face: Record<string, number> } | null = null
    ;(window.__agora!.three!.scene as { traverse(f: (o: { userData: Record<string, unknown> }) => void): void }).traverse((o) => {
      if (o.userData.agoraAgent === agent) {
        const f = o.userData.agoraFace as { keys: string[]; values: Float32Array }
        out = { clip: String(o.userData.agoraClip ?? ''), face: Object.fromEntries(f.keys.map((k, i) => [k, Math.round(f.values[i] * 100) / 100])) }
      }
    })
    return out
  }, id) as Promise<{ clip: string; face: Record<string, number> } | null>
}

export function installHelpers() {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      // model sudah dimuat bila root-nya (userData.agoraAgent) ada untuk semua orang
      globalThis.modelsLoaded = (n: number) => {
        const scene = window.__agora?.three?.scene as { traverse(f: (o: { userData: Record<string, unknown> }) => void): void } | undefined
        if (!scene) return false
        let k = 0
        scene.traverse((o) => {
          if (o.userData.agoraAgent && o.userData.agoraClip) k++
        })
        return k >= n
      }
    })
  })
}
