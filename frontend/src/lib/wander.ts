import { crowd } from './crowd'
import { PASS_ROOM, type NavGrid } from './navigation'

// Jalan santai (dekoratif) di seluruh map. Setiap orang memilih tujuan dari dua sumber:
//  1. titik menarik (depan rumah, kios, sumur, alun-alun, kaki bukit kincir, pusat zona), dan
//  2. titik acak di seluruh pulau.
// Pilihan dinilai dengan "peta liputan" bersama: area yang jarang dikunjungi lebih diminati, area yang ramai
// dihindari. Hasilnya orang menyebar ke seluruh map, tidak menumpuk di sekitar zona asal.
// Tidak ada hubungannya dengan event engine: tidak pernah memunculkan gelembung bicara atau mengubah sikap.

type Point = [number, number]

const COVER_CELL = 4 // ukuran sel peta liputan (satuan dunia)
const COVER_HALF_LIFE = 90 // detik; kunjungan lama memudar supaya orang tetap berkeliling
const CROWD_RADIUS = 3.5 // tujuan yang sudah ramai dalam radius ini dihindari

interface PlaceSet {
  places: Point[]
}

const placeCache = new WeakMap<NavGrid, PlaceSet>()

/** Titik menarik, dihitung dari data map (tanpa daftar tulisan tangan, jadi ikut berubah jika map dibangun ulang). */
function placesOf(nav: NavGrid): Point[] {
  const cached = placeCache.get(nav)
  if (cached) return cached.places
  const places: Point[] = []
  const [px, pz] = nav.plaza.center
  // titik di dekat (cx, cz), digeser ke arah alun-alun sejauh `offset`, lalu dicari yang bebas rintangan
  const near = (cx: number, cz: number, offset: number): Point => {
    const dx = px - cx
    const dz = pz - cz
    const len = Math.hypot(dx, dz) || 1
    return nav.nearestFree(cx + (dx / len) * offset, cz + (dz / len) * offset)
  }
  for (const o of nav.obstacles) {
    if (o.type === 'poly') {
      let a = 0
      let cx = 0
      let cz = 0
      for (let i = 0; i < o.pts.length; i++) {
        const [x1, z1] = o.pts[i]
        const [x2, z2] = o.pts[(i + 1) % o.pts.length]
        a += x1 * z2 - x2 * z1
        cx += x1
        cz += z1
      }
      const area = Math.abs(a) / 2
      cx /= o.pts.length
      cz /= o.pts.length
      if (area >= 60) places.push(near(cx, cz, Math.sqrt(area) / 2 + 2.2)) // rumah: berdiri di depannya
      else if (area >= 8 && area <= 14) places.push(near(cx, cz, 3.2)) // kios
    } else if (o.r >= 1.5 && o.r < 3) {
      places.push(near(o.x, o.z, o.r + 2)) // sumur
    } else if (o.r >= 8) {
      places.push(near(o.x, o.z, o.r + 1.5)) // kaki bukit kincir
    }
  }
  for (const zone of Object.values(nav.zones)) places.push(nav.nearestFree(zone.center[0], zone.center[1]))
  const pr = nav.plaza.radius * 0.85
  for (let i = 0; i < 6; i++) {
    const ang = (i / 6) * Math.PI * 2
    places.push(nav.nearestFree(px + Math.cos(ang) * pr, pz + Math.sin(ang) * pr))
  }
  placeCache.set(nav, { places })
  return places
}

class Coverage {
  private readonly cells: Float32Array
  private readonly nx: number
  private readonly nz: number
  private readonly nav: NavGrid
  private lastDecay = 0

  constructor(nav: NavGrid) {
    this.nav = nav
    this.nx = Math.ceil((nav.halfWidth * 2) / COVER_CELL)
    this.nz = Math.ceil((nav.halfDepth * 2) / COVER_CELL)
    this.cells = new Float32Array(this.nx * this.nz)
  }

  private index(x: number, z: number): number {
    const ix = Math.min(this.nx - 1, Math.max(0, Math.floor((x + this.nav.halfWidth) / COVER_CELL)))
    const iz = Math.min(this.nz - 1, Math.max(0, Math.floor((z + this.nav.halfDepth) / COVER_CELL)))
    return iz * this.nx + ix
  }

  visit(x: number, z: number, dt: number) {
    this.cells[this.index(x, z)] += dt
  }

  at(x: number, z: number): number {
    return this.cells[this.index(x, z)]
  }

  decay(now: number) {
    if (now - this.lastDecay < 2) return
    const f = Math.pow(0.5, (now - this.lastDecay) / COVER_HALF_LIFE)
    for (let i = 0; i < this.cells.length; i++) this.cells[i] *= f
    this.lastDecay = now
  }
}

const coverageCache = new WeakMap<NavGrid, Coverage>()
function coverageOf(nav: NavGrid): Coverage {
  let c = coverageCache.get(nav)
  if (!c) {
    c = new Coverage(nav)
    coverageCache.set(nav, c)
  }
  return c
}

// Tujuan yang sedang dituju tiap orang, supaya dua orang tidak memilih titik yang sama.
const reserved = new Map<string, Point>()

export function releaseGoal(agentId: string) {
  reserved.delete(agentId)
}

/** Dicatat tiap frame oleh tiap orang: area yang dilewati bertambah nilai liputannya. */
export function visit(nav: NavGrid, x: number, z: number, dt: number, now: number) {
  const c = coverageOf(nav)
  c.visit(x, z, dt)
  c.decay(now)
}

/** Peta liputan sebagai daftar kunjungan per sel (untuk tes dan debugging). */
export function coverageAt(nav: NavGrid, x: number, z: number): number {
  return coverageOf(nav).at(x, z)
}

function crowdAround(agentId: string, x: number, z: number): number {
  let n = 0
  for (const [id, e] of crowd) {
    if (id !== agentId && Math.hypot(e.x - x, e.z - z) < CROWD_RADIUS) n++
  }
  for (const [id, g] of reserved) {
    if (id !== agentId && Math.hypot(g[0] - x, g[1] - z) < CROWD_RADIUS) n++
  }
  return n
}

/**
 * Memilih tujuan jalan santai berikutnya untuk satu orang. Mengembalikan titik bebas rintangan.
 * `rng` dipakai untuk semua keacakan supaya bisa dibuat deterministik di tes.
 */
export function pickGoal(nav: NavGrid, agentId: string, from: Point, rng: () => number = Math.random): Point {
  const cover = coverageOf(nav)
  const places = placesOf(nav)
  const candidates: { p: Point; place: boolean }[] = []
  for (let i = 0; i < 4 && places.length > 0; i++) {
    const base = places[Math.floor(rng() * places.length)]
    candidates.push({ p: nav.randomPointNear(base[0], base[1], 2.2, rng), place: true })
  }
  for (let i = 0; i < 8; i++) candidates.push({ p: nav.randomFreePoint(rng), place: false })

  let best = candidates[0].p
  let bestCost = Infinity
  for (const { p, place } of candidates) {
    const dist = Math.hypot(p[0] - from[0], p[1] - from[1])
    const cost =
      cover.at(p[0], p[1]) * 0.8 +
      crowdAround(agentId, p[0], p[1]) * 1.2 +
      (dist < 7 ? 3 : 0) + // terlalu dekat: bukan "pergi ke suatu tempat"
      (nav.room(p[0], p[1]) < PASS_ROOM ? 4 : 0) + // lorong sempit: orang yang berdiri di sana menutup jalan
      rng() * 0.8 -
      (place ? 0.5 : 0)
    if (cost < bestCost) {
      bestCost = cost
      best = p
    }
  }
  reserved.set(agentId, best)
  return best
}
