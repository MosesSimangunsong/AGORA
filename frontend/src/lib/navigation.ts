import { useEffect, useState } from 'react'
import { MAP_THEME } from './mapTheme.ts'

// Navigasi di map: grid dari map.json (rintangan rumah, pagar, sungai, pohon), pencarian jalur A*,
// lalu jalur diluruskan supaya karakter berjalan wajar, bukan zig-zag mengikuti kotak grid.

type Point = [number, number] // [x, z]
type Obstacle = { type: 'poly'; pts: Point[] } | { type: 'circle'; x: number; z: number; r: number }

interface MapData {
  walk: { halfWidth: number; halfDepth: number }
  zones: Record<string, { center: Point; radius: number }>
  plaza?: { center: Point; radius: number }
  obstacles: Obstacle[]
  // Opsional, ditulis build.py (map tema). Map desa lama tidak punya, jadi semua jalur punya cadangan.
  spawns?: { zone: string; position: [number, number, number] }[]
  waypoints?: { zone: string; points: Point[]; width: number }[]
  bounds?: Record<string, { min: [number, number, number]; max: [number, number, number] }>
  clearance?: { spawnSpacing?: number }
}

const CELL = 0.5 // ukuran sel grid (satuan dunia)
export const AGENT_RADIUS = 0.55 // radius badan agen (acuan QA: jarak ke rintangan >= r, antar agen >= 2r)
// Margin di atas radius: gerak dicek tiap langkah kecil, sedangkan pengukuran QA menyampel tiap 250 ms dan
// menarik garis lurus di antaranya; menyusuri sudut rintangan bisa memotong sedikit ke dalam garis itu.
const CLEAR_MARGIN = 0.05
/** Jarak bebas minimum pusat agen ke tepi rintangan (dipakai grid A* dan uji titik kontinu). */
export const NAV_CLEARANCE = AGENT_RADIUS + CLEAR_MARGIN
const HALF_DIAG = CELL * Math.SQRT1_2 // jarak terjauh titik di dalam sel ke pusat sel
const BUCKET = 2 // sel indeks rintangan (satuan dunia) untuk uji jarak kontinu
const QUERY_RANGE = 1.5 // jarak terjauh yang dihitung clearance(); lebih jauh dari ini dianggap QUERY_RANGE
/**
 * Ruang (room) minimum supaya dua orang bisa berpapasan: pusat agen NAV_CLEARANCE dari tepi, ditambah separuh
 * jarak antar agen (2r + margin = 1,25 m). Lorong yang lebih sempit hanya muat satu baris; di sana orang yang
 * berpapasan tidak bisa saling melewati tanpa menembus, jadi A* menghindarinya bila ada jalan lain dan tujuan
 * jalan santai tidak dipilih di sana.
 */
export const PASS_ROOM = NAV_CLEARANCE + 0.625

function distToSegment(px: number, pz: number, a: Point, b: Point): number {
  const abx = b[0] - a[0]
  const abz = b[1] - a[1]
  const len2 = abx * abx + abz * abz
  const t = len2 > 0 ? Math.max(0, Math.min(1, ((px - a[0]) * abx + (pz - a[1]) * abz) / len2)) : 0
  return Math.hypot(px - (a[0] + t * abx), pz - (a[1] + t * abz))
}

function insidePoly(px: number, pz: number, pts: Point[]): boolean {
  let inside = false
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, zi] = pts[i]
    const [xj, zj] = pts[j]
    if (zi > pz !== zj > pz && px < ((xj - xi) * (pz - zi)) / (zj - zi) + xi) inside = !inside
  }
  return inside
}

/** Kotak pembatas rintangan [minX, maxX, minZ, maxZ], diperlebar `pad`. */
function obstacleBox(o: Obstacle, pad: number): [number, number, number, number] {
  if (o.type === 'circle') return [o.x - o.r - pad, o.x + o.r + pad, o.z - o.r - pad, o.z + o.r + pad]
  const xs = o.pts.map((p) => p[0])
  const zs = o.pts.map((p) => p[1])
  return [Math.min(...xs) - pad, Math.max(...xs) + pad, Math.min(...zs) - pad, Math.max(...zs) + pad]
}

export class NavGrid {
  readonly zones: MapData['zones']
  readonly plaza: NonNullable<MapData['plaza']>
  readonly obstacles: Obstacle[]
  readonly halfWidth: number
  readonly halfDepth: number
  readonly waypoints: NonNullable<MapData['waypoints']>
  readonly bounds: NonNullable<MapData['bounds']>
  /** Titik spawn bawaan map per zona (kosong untuk map lama). */
  readonly spawnSlots: Record<string, Point[]>
  readonly spawnSpacing: number
  private assignment: { key: string; slots: Map<string, Point> } | null = null
  private readonly x0: number
  private readonly z0: number
  private readonly nx: number
  private readonly nz: number
  /** Untuk A*: 1 bila pusat sel kurang dari NAV_CLEARANCE dari rintangan. */
  private readonly blocked: Uint8Array
  /**
   * Untuk uji titik: 0 = seluruh sel pasti bebas, 1 = seluruh sel pasti terblokir, 2 = tepi (hitung jarak tepat).
   * Dulu isBlocked() hanya membaca `blocked` per sel 0,5 m, sehingga titik di dalam sel "bebas" bisa sampai
   * ~0,35 m lebih dekat ke rintangan daripada radius agen (teramati 0,22 m di QA kantor/sekolah).
   */
  private readonly cellState: Uint8Array
  /** room() di pusat tiap sel, untuk biaya A*. */
  private readonly cellRoom: Float32Array
  private readonly bucketNx: number
  private readonly bucketNz: number
  private readonly buckets: number[][]
  /** Orang yang sedang berdiri, dihindari sementara selama planAround() (null di luar itu). */
  private avoid: { pts: Point[]; r: number; cells: Uint8Array } | null = null

  constructor(data: MapData) {
    this.zones = data.zones
    this.plaza = data.plaza ?? { center: [0, 0], radius: 7 }
    this.obstacles = data.obstacles
    this.halfWidth = data.walk.halfWidth
    this.halfDepth = data.walk.halfDepth
    this.waypoints = data.waypoints ?? []
    this.bounds = data.bounds ?? {}
    this.spawnSpacing = data.clearance?.spawnSpacing ?? 1.5
    this.spawnSlots = {}
    for (const s of data.spawns ?? []) (this.spawnSlots[s.zone] ??= []).push([s.position[0], s.position[2]])
    this.x0 = -data.walk.halfWidth
    this.z0 = -data.walk.halfDepth
    this.nx = Math.ceil((data.walk.halfWidth * 2) / CELL)
    this.nz = Math.ceil((data.walk.halfDepth * 2) / CELL)
    this.blocked = new Uint8Array(this.nx * this.nz)
    this.cellState = new Uint8Array(this.nx * this.nz)
    this.cellRoom = new Float32Array(this.nx * this.nz)

    // Indeks rintangan per ember 2 m (kotak rintangan diperlebar QUERY_RANGE), supaya clearance() hanya
    // memeriksa rintangan di sekitar titik.
    this.bucketNx = Math.ceil((data.walk.halfWidth * 2) / BUCKET)
    this.bucketNz = Math.ceil((data.walk.halfDepth * 2) / BUCKET)
    this.buckets = Array.from({ length: this.bucketNx * this.bucketNz }, () => [])
    data.obstacles.forEach((o, idx) => {
      const [minX, maxX, minZ, maxZ] = obstacleBox(o, QUERY_RANGE)
      const bx0 = Math.max(0, Math.floor((minX - this.x0) / BUCKET))
      const bx1 = Math.min(this.bucketNx - 1, Math.floor((maxX - this.x0) / BUCKET))
      const bz0 = Math.max(0, Math.floor((minZ - this.z0) / BUCKET))
      const bz1 = Math.min(this.bucketNz - 1, Math.floor((maxZ - this.z0) / BUCKET))
      for (let bz = bz0; bz <= bz1; bz++) for (let bx = bx0; bx <= bx1; bx++) this.buckets[bz * this.bucketNx + bx].push(idx)
    })

    for (let iz = 0; iz < this.nz; iz++) {
      for (let ix = 0; ix < this.nx; ix++) {
        const c = this.clearance(this.x0 + (ix + 0.5) * CELL, this.z0 + (iz + 0.5) * CELL)
        const i = iz * this.nx + ix
        if (c < NAV_CLEARANCE) this.blocked[i] = 1
        this.cellState[i] = c >= NAV_CLEARANCE + HALF_DIAG ? 0 : c < NAV_CLEARANCE - HALF_DIAG ? 1 : 2
        this.cellRoom[i] = this.room(this.x0 + (ix + 0.5) * CELL, this.z0 + (iz + 0.5) * CELL)
      }
    }
  }

  private cellOf(x: number, z: number): [number, number] {
    return [Math.floor((x - this.x0) / CELL), Math.floor((z - this.z0) / CELL)]
  }

  /**
   * Jarak bertanda dari (x, z) ke tepi rintangan terdekat: negatif di dalam rintangan, dibatasi QUERY_RANGE.
   * Tidak memperhitungkan batas area jalan (lihat isBlocked).
   */
  clearance(x: number, z: number): number {
    const bx = Math.floor((x - this.x0) / BUCKET)
    const bz = Math.floor((z - this.z0) / BUCKET)
    if (bx < 0 || bz < 0 || bx >= this.bucketNx || bz >= this.bucketNz) return QUERY_RANGE
    let best = QUERY_RANGE
    for (const idx of this.buckets[bz * this.bucketNx + bx]) {
      const o = this.obstacles[idx]
      let d: number
      if (o.type === 'circle') d = Math.hypot(x - o.x, z - o.z) - o.r
      else {
        d = Infinity
        for (let k = 0; k < o.pts.length; k++) d = Math.min(d, distToSegment(x, z, o.pts[k], o.pts[(k + 1) % o.pts.length]))
        if (insidePoly(x, z, o.pts)) d = -d
      }
      if (d < best) best = d
    }
    return best
  }

  /**
   * Keleluasaan di (x, z): jarak ke rintangan, dengan batas area jalan dihitung seperti dinding yang bisa
   * didekati pusat agen sampai tepat di garisnya. Bandingkan dengan PASS_ROOM.
   */
  room(x: number, z: number): number {
    const edge = Math.min(x - this.x0, this.x0 + this.nx * CELL - x, z - this.z0, this.z0 + this.nz * CELL - z)
    return Math.min(this.clearance(x, z), edge + NAV_CLEARANCE)
  }

  /** Titik tidak boleh ditempati pusat agen: di luar area jalan atau kurang dari NAV_CLEARANCE dari rintangan. */
  isBlocked(x: number, z: number): boolean {
    const [ix, iz] = this.cellOf(x, z)
    if (ix < 0 || iz < 0 || ix >= this.nx || iz >= this.nz) return true
    const i = iz * this.nx + ix
    const s = this.cellState[i]
    if (s === 1 || (s === 2 && this.clearance(x, z) < NAV_CLEARANCE)) return true
    return this.avoid !== null && this.avoid.cells[i] === 1 && this.nearAvoid(x, z)
  }

  private nearAvoid(x: number, z: number): boolean {
    const a = this.avoid!
    return a.pts.some((p) => Math.hypot(p[0] - x, p[1] - z) < a.r)
  }

  /** Sel tertutup untuk A*: rintangan statis, atau (selama planAround) terlalu dekat ke orang yang berdiri. */
  private cellBlocked(i: number): boolean {
    if (this.blocked[i]) return true
    if (this.avoid === null || this.avoid.cells[i] === 0) return false
    return this.nearAvoid(this.x0 + ((i % this.nx) + 0.5) * CELL, this.z0 + (Math.floor(i / this.nx) + 0.5) * CELL)
  }

  /**
   * Jalur (sudah dihaluskan) yang juga memutari orang-orang yang sedang berdiri di `people` (jarak pusat >= r).
   * Dipakai bila jalur biasa buntu karena orang yang tidak boleh diterobos. Kosong jika tidak ada jalan.
   */
  planAround(sx: number, sz: number, gx: number, gz: number, people: Point[], r: number): Point[] {
    const cells = new Uint8Array(this.nx * this.nz)
    const reach = r + HALF_DIAG
    for (const [px, pz] of people) {
      const [ix0, iz0] = this.cellOf(px - reach, pz - reach)
      const [ix1, iz1] = this.cellOf(px + reach, pz + reach)
      for (let iz = Math.max(0, iz0); iz <= Math.min(this.nz - 1, iz1); iz++)
        for (let ix = Math.max(0, ix0); ix <= Math.min(this.nx - 1, ix1); ix++) cells[iz * this.nx + ix] = 1
    }
    this.avoid = { pts: people, r, cells }
    try {
      return this.smoothPath([sx, sz], this.findPath(sx, sz, gx, gz))
    } finally {
      this.avoid = null
    }
  }

  /**
   * Boleh melangkah dari (px, pz) ke (x, z)? Titik tujuan harus bebas; agen yang terlanjur terlalu dekat ke
   * rintangan (mis. titik spawn lama) tetap boleh bergerak asal menjauh, supaya tidak terkunci di tempat.
   */
  canStep(px: number, pz: number, x: number, z: number): boolean {
    if (!this.isBlocked(x, z)) return true
    const [ix, iz] = this.cellOf(x, z)
    if (ix < 0 || iz < 0 || ix >= this.nx || iz >= this.nz) return false
    return this.clearance(x, z) > this.clearance(px, pz) + 1e-4
  }

  /** Arah menjauhi rintangan terdekat di (x, z) (vektor satuan), atau null bila tidak ada rintangan dekat. */
  obstacleNormal(x: number, z: number): Point | null {
    const e = 0.02
    const gx = this.clearance(x + e, z) - this.clearance(x - e, z)
    const gz = this.clearance(x, z + e) - this.clearance(x, z - e)
    const len = Math.hypot(gx, gz)
    return len > 1e-6 ? [gx / len, gz / len] : null
  }

  /** Titik bebas terdekat (pencarian melingkar). */
  nearestFree(x: number, z: number): Point {
    if (!this.isBlocked(x, z)) return [x, z]
    for (let r = CELL; r < 14; r += CELL) {
      for (let a = 0; a < 16; a++) {
        const ang = (a / 16) * Math.PI * 2
        const px = x + Math.cos(ang) * r
        const pz = z + Math.sin(ang) * r
        if (!this.isBlocked(px, pz)) return [px, pz]
      }
    }
    return [0, 0]
  }

  /** Apakah garis lurus antara dua titik bebas rintangan. */
  segmentClear(ax: number, az: number, bx: number, bz: number): boolean {
    const dist = Math.hypot(bx - ax, bz - az)
    const steps = Math.max(1, Math.ceil(dist / (CELL * 0.5)))
    for (let i = 1; i <= steps; i++) {
      const t = i / steps
      if (this.isBlocked(ax + (bx - ax) * t, az + (bz - az) * t)) return false
    }
    return true
  }

  randomFreePoint(rng: () => number = Math.random): Point {
    for (let i = 0; i < 30; i++) {
      const x = this.x0 + rng() * this.nx * CELL
      const z = this.z0 + rng() * this.nz * CELL
      if (!this.isBlocked(x, z)) return [x, z]
    }
    return [0, 0]
  }

  randomPointNear(x: number, z: number, radius: number, rng: () => number = Math.random): Point {
    // Pusat yang tertutup benda (landmark di tengah lapangan map prosedural) tidak bisa jadi acuan garis lurus;
    // cukup titik bebas di cincin sekitarnya, yang tetap terhubung karena cincinnya terbuka.
    const centerOpen = !this.isBlocked(x, z)
    for (let i = 0; i < 20; i++) {
      const ang = rng() * Math.PI * 2
      const r = radius * (0.3 + 0.7 * rng())
      const px = x + Math.cos(ang) * r
      const pz = z + Math.sin(ang) * r
      if (!this.isBlocked(px, pz) && (!centerOpen || this.segmentClear(x, z, px, pz))) return [px, pz]
    }
    return this.randomFreePoint(rng)
  }

  zonePoint(zoneId: string, rng: () => number = Math.random): Point {
    const zone = this.zones[zoneId]
    if (!zone) return this.randomFreePoint(rng)
    return this.randomPointNear(zone.center[0], zone.center[1], zone.radius, rng)
  }

  /**
   * Membagi titik spawn untuk satu run: tiap agen dapat slot unik di zonanya, ditentukan dari urutan ID
   * (bukan urutan render), jadi hasilnya sama setiap kali run yang sama dimuat. Daftar agen baru (reset/run
   * baru) membuang pembagian lama. Jika zona kehabisan slot, dicari titik bebas tambahan di sekitar zona yang
   * berjarak >= spawnSpacing dari semua slot terpakai dan punya jalan ke pusat zona. Zona agen tidak diubah.
   */
  assignSpawns(agents: { id: string; zone: string }[]): Map<string, Point> {
    const key = agents.map((a) => `${a.id}@${a.zone}`).join('|')
    if (this.assignment?.key === key) return this.assignment.slots
    const slots = new Map<string, Point>()
    const used: Point[] = []
    const byZone = new Map<string, string[]>()
    for (const a of agents) {
      const list = byZone.get(a.zone) ?? []
      list.push(a.id)
      byZone.set(a.zone, list)
    }
    const naturalOrder = (a: string, b: string) => a.localeCompare(b, 'en', { numeric: true })
    const overflow: [string, string][] = []
    for (const zone of [...byZone.keys()].sort()) {
      const free = [...(this.spawnSlots[zone] ?? [])]
      for (const id of byZone.get(zone)!.sort(naturalOrder)) {
        const p = free.shift()
        if (p) {
          slots.set(id, p)
          used.push(p)
        } else overflow.push([id, zone])
      }
    }
    let shortfall = 0
    for (const [id, zone] of overflow) {
      const p = this.extraSlot(zone, used)
      if (p) {
        slots.set(id, p)
        used.push(p)
      } else shortfall++
    }
    if (shortfall > 0) console.warn(`Kapasitas spawn kurang: ${shortfall} agen memakai titik acak zona. Perluas area zona di map.`)
    this.assignment = { key, slots }
    return slots
  }

  private extraSlot(zoneId: string, used: Point[]): Point | null {
    const zone = this.zones[zoneId]
    if (!zone) return null
    const [cx, cz] = zone.center
    const gap = this.spawnSpacing
    for (let r = gap; r <= zone.radius + 6; r += gap * 0.5) {
      const steps = Math.max(8, Math.floor((2 * Math.PI * r) / gap))
      for (let i = 0; i < steps; i++) {
        const ang = (i / steps) * Math.PI * 2
        const p: Point = [cx + Math.cos(ang) * r, cz + Math.sin(ang) * r]
        if (this.isBlocked(p[0], p[1])) continue
        if (used.some((q) => Math.hypot(q[0] - p[0], q[1] - p[1]) < gap)) continue
        if (!this.segmentClear(p[0], p[1], cx, cz) && this.findPath(p[0], p[1], cx, cz).length === 0) continue
        return p
      }
    }
    return null
  }

  /** Titik awal agen: slot spawn map bila ada, kalau tidak titik acak di zonanya (map lama). */
  spawnPoint(agentId: string, zoneId: string, agents: { id: string; zone: string }[]): Point {
    if (Object.keys(this.spawnSlots).length > 0) {
      const p = this.assignSpawns(agents).get(agentId)
      if (p) return p
    }
    return this.zonePoint(zoneId)
  }

  /**
   * Menghaluskan jalur: sudut tajam dipotong jadi lengkung (Chaikin) selama garis hasilnya tetap bebas rintangan.
   * Hasil tanpa titik awal. Orang berjalan menikung, bukan patah di tiap titik belok.
   */
  smoothPath(start: Point, path: Point[]): Point[] {
    if (path.length < 2) return path
    let pts: Point[] = [start, ...path]
    for (let iter = 0; iter < 2; iter++) {
      const next: Point[] = [pts[0]]
      for (let i = 0; i < pts.length - 1; i++) {
        const [ax, az] = pts[i]
        const [bx, bz] = pts[i + 1]
        if (i > 0) next.push([0.75 * ax + 0.25 * bx, 0.75 * az + 0.25 * bz])
        if (i < pts.length - 2) next.push([0.25 * ax + 0.75 * bx, 0.25 * az + 0.75 * bz])
      }
      next.push(pts[pts.length - 1])
      let clear = true
      for (let i = 0; clear && i < next.length - 1; i++) {
        clear = this.segmentClear(next[i][0], next[i][1], next[i + 1][0], next[i + 1][1])
      }
      if (!clear) break
      pts = next
    }
    return pts.slice(1)
  }

  /** Jalur dari (sx, sz) ke (gx, gz) tanpa titik awal. Kosong jika tidak ada jalan. */
  findPath(sx: number, sz: number, gx: number, gz: number): Point[] {
    const [startX, startZ] = this.nearestFree(sx, sz)
    const [goalX, goalZ] = this.nearestFree(gx, gz)
    if (this.segmentClear(startX, startZ, goalX, goalZ)) return [[goalX, goalZ]]

    const [sxi, szi] = this.cellOf(startX, startZ)
    const [gxi, gzi] = this.cellOf(goalX, goalZ)
    const n = this.nx * this.nz
    const g = new Float32Array(n).fill(Infinity)
    const parent = new Int32Array(n).fill(-1)
    const closed = new Uint8Array(n)
    const start = szi * this.nx + sxi
    const goal = gzi * this.nx + gxi
    g[start] = 0

    // Heap biner sederhana: [f, indeks]
    const heap: [number, number][] = [[0, start]]
    const push = (item: [number, number]) => {
      heap.push(item)
      let i = heap.length - 1
      while (i > 0) {
        const p = (i - 1) >> 1
        if (heap[p][0] <= heap[i][0]) break
        ;[heap[p], heap[i]] = [heap[i], heap[p]]
        i = p
      }
    }
    const pop = (): [number, number] => {
      const top = heap[0]
      const last = heap.pop() as [number, number]
      if (heap.length > 0) {
        heap[0] = last
        let i = 0
        for (;;) {
          const l = i * 2 + 1
          const r = l + 1
          let m = i
          if (l < heap.length && heap[l][0] < heap[m][0]) m = l
          if (r < heap.length && heap[r][0] < heap[m][0]) m = r
          if (m === i) break
          ;[heap[m], heap[i]] = [heap[i], heap[m]]
          i = m
        }
      }
      return top
    }

    const h = (idx: number) => {
      const dx = Math.abs((idx % this.nx) - gxi)
      const dz = Math.abs(Math.floor(idx / this.nx) - gzi)
      return (Math.max(dx, dz) + 0.414 * Math.min(dx, dz)) * CELL
    }

    let found = false
    while (heap.length > 0) {
      const [, cur] = pop()
      if (closed[cur]) continue
      closed[cur] = 1
      if (cur === goal) {
        found = true
        break
      }
      const cx = cur % this.nx
      const cz = Math.floor(cur / this.nx)
      for (let dz = -1; dz <= 1; dz++) {
        for (let dx = -1; dx <= 1; dx++) {
          if (dx === 0 && dz === 0) continue
          const nxi = cx + dx
          const nzi = cz + dz
          if (nxi < 0 || nzi < 0 || nxi >= this.nx || nzi >= this.nz) continue
          const ni = nzi * this.nx + nxi
          if (closed[ni] || this.cellBlocked(ni)) continue
          // Hindari memotong sudut rintangan.
          if (dx !== 0 && dz !== 0 && (this.cellBlocked(cz * this.nx + nxi) || this.cellBlocked(nzi * this.nx + cx))) continue
          // Sel sempit (lorong satu baris, tepat di sisi dinding) lebih mahal: jalur lebih suka area yang
          // cukup lebar untuk berpapasan.
          const narrow = 1 + 2 * Math.min(1, Math.max(0, (PASS_ROOM - this.cellRoom[ni]) / (PASS_ROOM - NAV_CLEARANCE)))
          const cost = g[cur] + (dx !== 0 && dz !== 0 ? 1.414 : 1) * CELL * narrow
          if (cost < g[ni]) {
            g[ni] = cost
            parent[ni] = cur
            push([cost + h(ni), ni])
          }
        }
      }
    }
    if (!found) return []

    const cells: Point[] = []
    for (let c = goal; c !== -1; c = parent[c]) {
      cells.push([this.x0 + ((c % this.nx) + 0.5) * CELL, this.z0 + (Math.floor(c / this.nx) + 0.5) * CELL])
    }
    cells.reverse()
    cells[0] = [startX, startZ]
    cells[cells.length - 1] = [goalX, goalZ]

    // Luruskan: dari tiap titik, lompat ke titik terjauh yang masih terlihat langsung.
    const out: Point[] = []
    let i = 0
    while (i < cells.length - 1) {
      let j = cells.length - 1
      while (j > i + 1 && !this.segmentClear(cells[i][0], cells[i][1], cells[j][0], cells[j][1])) j--
      out.push(cells[j])
      i = j
    }
    return out
  }
}

let cached: NavGrid | null = null
let loading: Promise<NavGrid | null> | null = null

export function getNavSync(): NavGrid | null {
  return cached
}

function loadNav(): Promise<NavGrid | null> {
  if (!loading) {
    loading = fetch(MAP_THEME.json)
      .then((res) => (res.ok ? (res.json() as Promise<MapData>) : Promise.reject(new Error(String(res.status)))))
      .then((data) => (cached = new NavGrid(data)))
      .catch((err) => {
        // Map bawaan boleh tanpa map.json (karakter berdiri di tempat). Map tema yang gagal dimuat harus terlihat.
        if (!MAP_THEME.village) reportMapError(`Navigasi map "${MAP_THEME.id}" gagal dimuat (${MAP_THEME.json}: ${err instanceof Error ? err.message : err}).`)
        return null
      })
  }
  return loading
}

let mapError: string | null = null
const errorListeners = new Set<(msg: string | null) => void>()

/** Laporkan kegagalan memuat map tema (ditampilkan di HUD dan konsol). */
export function reportMapError(message: string) {
  if (mapError === message) return
  mapError = message
  console.error(message)
  for (const fn of errorListeners) fn(message)
}

export function useMapError(): string | null {
  const [msg, setMsg] = useState(mapError)
  useEffect(() => {
    errorListeners.add(setMsg)
    return () => {
      errorListeners.delete(setMsg)
    }
  }, [])
  return msg
}

/** Grid navigasi map (null selagi dimuat atau jika map.json tidak ada). */
export function useNav(): NavGrid | null {
  const [nav, setNav] = useState<NavGrid | null>(cached)
  useEffect(() => {
    let active = true
    loadNav().then((n) => {
      if (active) setNav(n)
    })
    return () => {
      active = false
    }
  }, [])
  return nav
}
