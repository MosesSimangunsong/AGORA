import { Box3, Vector3, type BufferAttribute, type Mesh, type Object3D } from 'three'

// Peta kisi tanah dari mesh map: sel mana yang berupa tanah berumput, mana yang jalan setapak / alun-alun / lingkaran zona,
// dan berapa tingginya. Dipakai untuk menebar rumput hanya di tempat yang benar. Dihitung sekali saat map dimuat dengan
// merasterisasi segitiga mesh ke kisi (tanpa raycast), jadi cepat.

export interface GroundMask {
  x0: number
  z0: number
  cell: number
  nx: number
  nz: number
  inside: Uint8Array // 1 = ada tanah berumput
  excl: Uint8Array // 1 = jalan setapak, batu, atau lingkaran zona (tanpa rumput tinggi)
  height: Float32Array
}

const CELL = 0.5
const EXCLUDE = /^(path|cobble|zone_|plaza|rocks|stone|timber|plank)/

function rasterize(mesh: Mesh, mask: GroundMask, onCell: (index: number, y: number) => void) {
  const pos = mesh.geometry.getAttribute('position') as BufferAttribute
  const index = mesh.geometry.index
  const count = index ? index.count : pos.count
  const v = [new Vector3(), new Vector3(), new Vector3()]
  const { x0, z0, cell, nx, nz } = mask
  for (let t = 0; t < count; t += 3) {
    for (let k = 0; k < 3; k++) {
      const i = index ? index.getX(t + k) : t + k
      v[k].fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld)
    }
    const [a, b, c] = v
    const minX = Math.max(0, Math.floor((Math.min(a.x, b.x, c.x) - x0) / cell))
    const maxX = Math.min(nx - 1, Math.floor((Math.max(a.x, b.x, c.x) - x0) / cell))
    const minZ = Math.max(0, Math.floor((Math.min(a.z, b.z, c.z) - z0) / cell))
    const maxZ = Math.min(nz - 1, Math.floor((Math.max(a.z, b.z, c.z) - z0) / cell))
    const det = (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z)
    if (Math.abs(det) < 1e-9) continue
    for (let iz = minZ; iz <= maxZ; iz++) {
      for (let ix = minX; ix <= maxX; ix++) {
        const px = x0 + (ix + 0.5) * cell
        const pz = z0 + (iz + 0.5) * cell
        const l1 = ((b.z - c.z) * (px - c.x) + (c.x - b.x) * (pz - c.z)) / det
        const l2 = ((c.z - a.z) * (px - c.x) + (a.x - c.x) * (pz - c.z)) / det
        const l3 = 1 - l1 - l2
        if (l1 < -0.02 || l2 < -0.02 || l3 < -0.02) continue
        onCell(iz * nx + ix, l1 * a.y + l2 * b.y + l3 * c.y)
      }
    }
  }
}

// Model tambahan di atas map: bedeng kebun (garden.glb) dan alas rumah (houses/*.glb) tidak ditumbuhi rumput.
const EXTRA_EXCLUDE = /^(beds|foundation)/

/** `extra`: model lain di atas map (kebun, rumah); mesh `Beds*` dan `Foundation*` di dalamnya dikosongkan dari rumput. */
export function buildGroundMask(scene: Object3D, extra: (Object3D | null)[] = []): GroundMask | null {
  let ground: Mesh | null = null
  const excluders: Mesh[] = []
  scene.traverse((obj) => {
    const mesh = obj as Mesh
    if (!mesh.isMesh) return
    const name = mesh.name.toLowerCase()
    if (name.startsWith('ground')) ground = mesh
    else if (EXCLUDE.test(name)) excluders.push(mesh)
  })
  // Mesh dengan banyak material dipecah GLTFLoader jadi grup bernama node + mesh anak, jadi nama induk ikut dicek.
  for (const model of extra) {
    model?.traverse((obj) => {
      const mesh = obj as Mesh
      if (!mesh.isMesh) return
      const names = [mesh.name, mesh.parent?.name ?? ''].map((n) => n.toLowerCase())
      if (names.some((n) => EXTRA_EXCLUDE.test(n))) excluders.push(mesh)
    })
  }
  if (!ground) return null
  const box = new Box3().setFromObject(ground)
  const x0 = box.min.x - 1
  const z0 = box.min.z - 1
  const nx = Math.ceil((box.max.x - box.min.x + 2) / CELL)
  const nz = Math.ceil((box.max.z - box.min.z + 2) / CELL)
  const mask: GroundMask = { x0, z0, cell: CELL, nx, nz, inside: new Uint8Array(nx * nz), excl: new Uint8Array(nx * nz), height: new Float32Array(nx * nz) }
  rasterize(ground, mask, (i, y) => {
    mask.inside[i] = 1
    mask.height[i] = y
  })
  for (const mesh of excluders) rasterize(mesh, mask, (i) => (mask.excl[i] = 1))
  // Lebarkan area jalan setapak satu sel supaya rumput tidak menutupi tepinya.
  const copy = mask.excl.slice()
  for (let iz = 1; iz < nz - 1; iz++) {
    for (let ix = 1; ix < nx - 1; ix++) {
      const i = iz * nx + ix
      if (copy[i - 1] || copy[i + 1] || copy[i - nx] || copy[i + nx]) mask.excl[i] = 1
    }
  }
  return mask
}

/** Tinggi tanah di (x, z) jika di sana ada tanah berumput yang boleh ditumbuhi rumput; selain itu null. */
export function grassHeightAt(mask: GroundMask, x: number, z: number): number | null {
  const ix = Math.floor((x - mask.x0) / mask.cell)
  const iz = Math.floor((z - mask.z0) / mask.cell)
  if (ix < 2 || iz < 2 || ix >= mask.nx - 2 || iz >= mask.nz - 2) return null
  const i = iz * mask.nx + ix
  // Semua tetangga harus tanah (menjauhkan rumput dari tepi tebing) dan bukan area jalan.
  for (const o of [0, 1, -1, mask.nx, -mask.nx, 2, -2, 2 * mask.nx, -2 * mask.nx]) {
    if (!mask.inside[i + o] || mask.excl[i + o]) return null
  }
  return mask.height[i]
}
