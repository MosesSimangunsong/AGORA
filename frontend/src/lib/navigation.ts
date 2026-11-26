import { useEffect, useState } from 'react'

// Navigasi di map: grid dari map.json (rintangan rumah, pagar, sungai, pohon), pencarian jalur A*,
// lalu jalur diluruskan supaya karakter berjalan wajar, bukan zig-zag mengikuti kotak grid.

type Point = [number, number] // [x, z]
type Obstacle = { type: 'poly'; pts: Point[] } | { type: 'circle'; x: number; z: number; r: number }

interface MapData {
  walk: { halfWidth: number; halfDepth: number }
  zones: Record<string, { center: Point; radius: number }>
  plaza?: { center: Point; radius: number }
  obstacles: Obstacle[]
}

const CELL = 0.5 // ukuran sel grid (satuan dunia)
const AGENT_RADIUS = 0.55 // jarak aman dari rintangan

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

export class NavGrid {
  readonly zones: MapData['zones']
  readonly plaza: NonNullable<MapData['plaza']>
  readonly obstacles: Obstacle[]
  readonly halfWidth: number
  readonly halfDepth: number
  private readonly x0: number
  private readonly z0: number
  private readonly nx: number
  private readonly nz: number
  private readonly blocked: Uint8Array

  constructor(data: MapData) {
    this.zones = data.zones
    this.plaza = data.plaza ?? { center: [0, 0], radius: 7 }
    this.obstacles = data.obstacles
    this.halfWidth = data.walk.halfWidth
    this.halfDepth = data.walk.halfDepth
    this.x0 = -data.walk.halfWidth
    this.z0 = -data.walk.halfDepth
    this.nx = Math.ceil((data.walk.halfWidth * 2) / CELL)
    this.nz = Math.ceil((data.walk.halfDepth * 2) / CELL)
    this.blocked = new Uint8Array(this.nx * this.nz)

    for (const o of data.obstacles) {
      // Kotak pembatas rintangan (sudah ditambah jarak aman) supaya tidak memeriksa seluruh grid.
      let minX: number, maxX: number, minZ: number, maxZ: number
      if (o.type === 'circle') {
        const reach = o.r + AGENT_RADIUS
        ;[minX, maxX, minZ, maxZ] = [o.x - reach, o.x + reach, o.z - reach, o.z + reach]
      } else {
        minX = Math.min(...o.pts.map((p) => p[0])) - AGENT_RADIUS
        maxX = Math.max(...o.pts.map((p) => p[0])) + AGENT_RADIUS
        minZ = Math.min(...o.pts.map((p) => p[1])) - AGENT_RADIUS
        maxZ = Math.max(...o.pts.map((p) => p[1])) + AGENT_RADIUS
      }
      const [ix0, iz0] = this.cellOf(minX, minZ)
      const [ix1, iz1] = this.cellOf(maxX, maxZ)
      for (let iz = Math.max(0, iz0); iz <= Math.min(this.nz - 1, iz1); iz++) {
        for (let ix = Math.max(0, ix0); ix <= Math.min(this.nx - 1, ix1); ix++) {
          const px = this.x0 + (ix + 0.5) * CELL
          const pz = this.z0 + (iz + 0.5) * CELL
          let hit = false
          if (o.type === 'circle') {
            hit = Math.hypot(px - o.x, pz - o.z) < o.r + AGENT_RADIUS
          } else {
            hit = insidePoly(px, pz, o.pts)
            for (let k = 0; !hit && k < o.pts.length; k++) {
              hit = distToSegment(px, pz, o.pts[k], o.pts[(k + 1) % o.pts.length]) < AGENT_RADIUS
            }
          }
          if (hit) this.blocked[iz * this.nx + ix] = 1
        }
      }
    }
  }

  private cellOf(x: number, z: number): [number, number] {
    return [Math.floor((x - this.x0) / CELL), Math.floor((z - this.z0) / CELL)]
  }

  isBlocked(x: number, z: number): boolean {
    const [ix, iz] = this.cellOf(x, z)
    if (ix < 0 || iz < 0 || ix >= this.nx || iz >= this.nz) return true
    return this.blocked[iz * this.nx + ix] === 1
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
    for (let i = 0; i < 20; i++) {
      const ang = rng() * Math.PI * 2
      const r = radius * (0.3 + 0.7 * rng())
      const px = x + Math.cos(ang) * r
      const pz = z + Math.sin(ang) * r
      if (!this.isBlocked(px, pz) && this.segmentClear(x, z, px, pz)) return [px, pz]
    }
    return this.randomFreePoint(rng)
  }

  zonePoint(zoneId: string, rng: () => number = Math.random): Point {
    const zone = this.zones[zoneId]
    if (!zone) return this.randomFreePoint(rng)
    return this.randomPointNear(zone.center[0], zone.center[1], zone.radius, rng)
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
          if (this.blocked[ni] || closed[ni]) continue
          // Hindari memotong sudut rintangan.
          if (dx !== 0 && dz !== 0 && (this.blocked[cz * this.nx + nxi] || this.blocked[nzi * this.nx + cx])) continue
          const cost = g[cur] + (dx !== 0 && dz !== 0 ? 1.414 : 1) * CELL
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
    loading = fetch('/models/map.json')
      .then((res) => (res.ok ? (res.json() as Promise<MapData>) : Promise.reject(new Error(String(res.status)))))
      .then((data) => (cached = new NavGrid(data)))
      .catch(() => null) // tanpa map.json, karakter tetap berdiri di tempat
  }
  return loading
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
