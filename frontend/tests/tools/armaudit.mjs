// Audit lengan: ukur sudut angkat lengan ke samping (abduksi) tiap orang selama beberapa detik, dalam kerangka badan.
// Lengan menggantung = ~5-15 derajat; A-pose (lengan tanpa animasi) = ~45 derajat ke atas.
// Pakai: node tests/tools/armaudit.mjs [detik=20] [jumlahOrang=50]
import { chromium } from '@playwright/test'

const [seconds = '20', count = '50'] = process.argv.slice(2)
const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] })
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
await page.goto('http://localhost:5173/')
await page.locator('canvas').first().waitFor()
await page.evaluate((n) => {
  const zones = ['center', 'north', 'south', 'east', 'west']
  const personas = Array.from({ length: Number(n) }, (_, i) => ({ id: `p${i + 1}`, name: `Orang ${i + 1}`, role: 'Warga', zone: zones[i % 5], appearance: 'casual', model: i + 1 }))
  window.__agora.useSimulation.setState({ phase: 'world', scenario: 'audit lengan', personas })
}, count)
// Tunggu sampai semua model termuat (jumlah rangka = jumlah orang); di komputer yang sibuk ini bisa lama.
await page.waitForFunction(
  (n) => {
    let c = 0
    window.__agora.three?.scene.traverse((o) => {
      if (o.isBone && o.name === 'UpperArmL') c++
    })
    return c >= Number(n)
  },
  count,
  { timeout: 120000, polling: 500 },
)
await page.waitForTimeout(2000)

const result = await page.evaluate(async (ms) => {
  const { scene } = window.__agora.three
  const rigs = []
  scene.traverse((o) => {
    if (o.name === 'UpperArmL' && o.isBone) {
      let root = o
      while (root.parent && !root.parent.isScene && root.parent.type !== 'Scene' && !(root.userData && root.userData.isPersona)) root = root.parent
      rigs.push({ up: o, low: o.getObjectByName('LowerArmL'), upR: null, root })
    }
  })
  for (const r of rigs) {
    let p = r.up.parent
    while (p && !p.getObjectByName('UpperArmR')) p = p.parent
    r.upR = p?.getObjectByName('UpperArmR')
    r.lowR = r.upR?.getObjectByName('LowerArmR')
    let h = r.up
    while (h && h.name !== 'Hips') h = h.parent
    r.hips = h // Hips adalah leluhur lengan, bukan turunannya
  }
  const V = (o) => o.getWorldPosition(new o.position.constructor())
  const stats = new Map()
  const zeroLog = []
  let frameNo = 0
  const t0 = performance.now()
  while (performance.now() - t0 < ms) {
    for (const r of rigs) {
      // Lewati rangka yang sudah terlepas dari scene (komponen karakter dipasang ulang): tidak dianimasikan lagi.
      let top = r.up
      while (top.parent) top = top.parent
      if (!top.isScene) {
        r.detached = true
        continue
      }
      const hp = V(r.hips)
      // agen terdekat dari posisi pinggul
      let id = null, best = 1e9, entry = null
      for (const [k, e] of window.__agora.crowd) {
        const d = (e.x - hp.x) ** 2 + (e.z - hp.z) ** 2
        if (d < best) (best = d), (id = k), (entry = e)
      }
      if (!entry) continue
      // Sumbu samping badan dari tulang pinggul orang ini sendiri (sumbu X lokal Hips = sisi kiri karakter).
      const q = r.hips.getWorldQuaternion(new r.hips.quaternion.constructor())
      const ax = new r.hips.position.constructor(1, 0, 0).applyQuaternion(q)
      const right = { x: ax.x, z: ax.z }
      const rl = Math.hypot(right.x, right.z) || 1
      right.x /= rl
      right.z /= rl
      const abd = (up, low, sign) => {
        const a = V(up), b = V(low)
        const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z
        const lat = (dx * right.x + dz * right.z) * sign // + = menjauh dari badan
        return (Math.atan2(lat, -dy) * 180) / Math.PI
      }
      const l = abd(r.up, r.low, 1)
      const rr = abd(r.upR, r.lowR, -1)
      // total bobot semua klip di mixer orang ini; < 1 berarti sisa pose diam (A-pose) ikut tercampur
      let mix = r.up
      while (mix && !mix.userData?.agoraMixer) mix = mix.parent
      const acts = mix?.userData.agoraMixer?._actions ?? []
      const running = acts.filter((x) => x.isRunning())
      const wsum = running.reduce((a, x) => a + x.getEffectiveWeight(), 0)
      const s = stats.get(id) ?? { max: -99, maxAnim: '', n: 0, sum: 0, byAnim: {}, wmin: 9 }
      s.wmin = Math.min(s.wmin, wsum)
      if (wsum < 0.95) {
        zeroLog.push({ f: frameNo, id, wsum: +wsum.toFixed(2), ab: +Math.max(l, rr).toFixed(1), anim: entry.anim, acts: acts.filter((x) => x.weight > 0 && x.enabled).map((x) => `${x.getClip().name}:w${x.weight.toFixed(2)}:run${x.isRunning() ? 1 : 0}`).join(',') })
      }
      const m = Math.max(l, rr)
      if (m > s.max) {
        s.max = m
        s.maxAnim = entry.anim
        s.maxClips = running.map((x) => `${x.getClip().name}:${x.getEffectiveWeight().toFixed(2)}`).join(',') || '(tidak ada klip)'
      }
      s.n++, (s.sum += m)
      const ba = (s.byAnim[entry.anim] ??= { n: 0, max: -99, sum: 0 })
      ba.n++, (ba.sum += m), (ba.max = Math.max(ba.max, m))
      stats.set(id, s)
    }
    frameNo++
    await new Promise((res) => requestAnimationFrame(res))
  }
  const frames = [...new Set(zeroLog.map((z) => z.f))]
  return { frameNo, zeroFrames: frames.length, zeroSample: zeroLog.slice(0, 6), zeroFirstFrames: frames.slice(0, 10), rigs: rigs.length, detached: rigs.filter((r) => r.detached).length, stats: [...stats.entries()].map(([id, s]) => ({ id, max: +s.max.toFixed(1), mean: +(s.sum / s.n).toFixed(1), maxAnim: s.maxAnim, maxClips: s.maxClips, wmin: +s.wmin.toFixed(2), byAnim: Object.fromEntries(Object.entries(s.byAnim).map(([k, v]) => [k, `${(v.sum / v.n).toFixed(0)}/${v.max.toFixed(0)}`])) })) }
}, Number(seconds) * 1000)

result.stats.sort((a, b) => b.max - a.max)
console.log('frame diukur:', result.frameNo, '| frame dengan bobot < 0.95:', result.zeroFrames, result.zeroFirstFrames)
for (const z of result.zeroSample) console.log('  ', JSON.stringify(z))
console.log('rig ditemukan:', result.rigs, '| terlepas dari scene selama audit:', result.detached)
for (const s of result.stats.slice(0, 12)) console.log(s.id.padEnd(4), 'maks', s.max, 'rata', s.mean, 'saat', s.maxAnim, '[' + s.maxClips + ']', 'bobot-min', s.wmin, JSON.stringify(s.byAnim))
const low = result.stats.filter((s) => s.wmin < 0.95)
console.log(`orang dengan total bobot klip < 0.95 (pose diam ikut tercampur): ${low.length}/${result.stats.length}`, low.map((s) => `${s.id}:${s.wmin}`).join(' '))
const all = result.stats.flatMap((s) => Object.entries(s.byAnim))
const agg = {}
for (const [k, v] of all) { const [mean] = v.split('/').map(Number); (agg[k] ??= []).push(mean) }
console.log('rata-rata abduksi per keadaan:', Object.fromEntries(Object.entries(agg).map(([k, v]) => [k, (v.reduce((a, b) => a + b, 0) / v.length).toFixed(1)])))
await browser.close()
