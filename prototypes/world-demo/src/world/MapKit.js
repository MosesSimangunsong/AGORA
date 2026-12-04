import * as THREE from 'three';
import { WORLD, WALK, ZONES } from '../vocab.js';
import { mulberry32, randRange } from '../utils/random.js';

// Perkakas untuk merakit template map: bangunan, rumah, mobil, pohon, dsb.
// Semua geometri dipakai bersama dan material di-cache, supaya ringan.
//
// Aturan penempatan (supaya agent tetap bebas berjalan):
//   - Bangunan besar hanya di LUAR lapangan (|x| > 22 atau |z| > 16).
//   - Sisi dekat kamera (z positif, x positif) dibuat rendah agar tidak menutupi lapangan.
//   - Jangan menaruh apa pun di jalur jalan (|x| < 3 untuk jalan utara-selatan, |z| < 3 untuk timur-barat).

const BOX = new THREE.BoxGeometry(1, 1, 1);
const PYRAMID = new THREE.ConeGeometry(1, 1, 4, 1).rotateY(Math.PI / 4);
const CYLINDER = new THREE.CylinderGeometry(1, 1, 1, 10);
const TRUNK = new THREE.CylinderGeometry(0.15, 0.2, 0.8, 5);
const FOLIAGE = new THREE.ConeGeometry(0.9, 1.8, 6);

const materials = new Map();
function mat(color) {
  if (!materials.has(color)) {
    materials.set(color, new THREE.MeshStandardMaterial({ color, flatShading: true, roughness: 0.9 }));
  }
  return materials.get(color);
}

export const TREE_GREENS = [0x4f8a4b, 0x5e9c55, 0x467a42];
export const HOUSE_WALLS = [0xf4e1c1, 0xe9c9a0, 0xd9e4ec, 0xf2d0d0, 0xdfe8c8, 0xf7ecd2];
export const HOUSE_ROOFS = [0xb5523b, 0x8d3b2e, 0x6c7a89, 0x9c5a3c, 0x7d8f69];

export class MapKit {
  // `obstacles` dipakai bersama CampusMap: daftar kotak {x, z, hx, hz} dan lingkaran {x, z, r}
  // yang tidak boleh ditembus agent.
  constructor(group, obstacles = []) {
    this.group = group;
    this.obstacles = obstacles;
  }

  // --- dasar -------------------------------------------------------------

  _mesh(geometry, color, [sx, sy, sz], [x, y, z], parent = this.group, shadow = true) {
    const mesh = new THREE.Mesh(geometry, mat(color));
    mesh.scale.set(sx, sy, sz);
    mesh.position.set(x, y, z);
    mesh.castShadow = shadow;
    mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }

  /** Titik di tepi luar zona (menjauhi pusat peta), untuk menaruh bangku atau papan kecil. */
  rim(zoneId, push = 0.6) {
    const zone = ZONES[zoneId];
    const [cx, cz] = zone.center;
    const len = Math.hypot(cx, cz) || 1;
    const r = zone.radius + push;
    return [cx + (cx / len) * r, cz + (cz / len) * r];
  }

  // --- bangunan ----------------------------------------------------------

  /**
   * Gedung kotak berlantai banyak dengan pita jendela.
   * roof: 'flat' | 'pyramid' | 'none'
   */
  building({
    x, z, w, d, floors = 2, floorH = 1.3, color = 0xe5e0d5, glass = 0x8fc1e3,
    roof = 'flat', roofColor = 0x6b7280, roofH = 1.2, rot = 0, bands = true,
  }) {
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.rotation.y = rot;
    const h = floors * floorH;
    this._mesh(BOX, color, [w, h, d], [0, h / 2, 0], g);
    if (bands) {
      for (let i = 0; i < floors; i++) {
        this._mesh(BOX, glass, [w + 0.04, floorH * 0.38, d + 0.04], [0, i * floorH + floorH * 0.58, 0], g, false);
      }
    }
    if (roof === 'flat') {
      this._mesh(BOX, roofColor, [w + 0.3, 0.2, d + 0.3], [0, h + 0.1, 0], g);
    } else if (roof === 'pyramid') {
      this._mesh(PYRAMID, roofColor, [(w + 0.4) * 0.7071, roofH, (d + 0.4) * 0.7071], [0, h + roofH / 2, 0], g);
    }
    this.group.add(g);
    this.obstacles.push({ x, z, hx: w / 2, hz: d / 2 });
    return g;
  }

  /** Rumah kecil beratap limas. */
  house({ x, z, color = HOUSE_WALLS[0], roofColor = HOUSE_ROOFS[0], rot = 0, w = 2.6, d = 2.4 }) {
    return this.building({
      x, z, w, d, floors: 1, floorH: 1.6, color, roof: 'pyramid', roofColor, roofH: 1.1, rot, bands: false,
    });
  }

  /** Lantai datar (lapangan parkir, lapangan olahraga). */
  slab({ x, z, w, d, color = 0x4a4f55 }) {
    return this._mesh(BOX, color, [w, 0.06, d], [x, 0.035, z], this.group, false);
  }

  /** Lapangan parkir bergaris dengan mobil. */
  parking({ x, z, w, d, cars = 6, seed = 3 }) {
    this.slab({ x, z, w, d });
    for (let i = -w / 2 + 1; i < w / 2; i += 1.8) {
      this._mesh(BOX, 0xf5f1e6, [0.08, 0.02, d * 0.8], [x + i, 0.07, z], this.group, false);
    }
    const rng = mulberry32(seed);
    const colors = [0xe63946, 0x457b9d, 0xf1faee, 0x2a2a2a, 0xffb703, 0x8d99ae];
    const slots = Math.floor((w - 1) / 1.8);
    for (let n = 0; n < Math.min(cars, slots * 2); n++) {
      const col = n % slots;
      const row = Math.floor(n / slots);
      this.car({
        x: x - w / 2 + 1.9 + col * 1.8,
        z: z + (row === 0 ? -d * 0.25 : d * 0.25),
        color: colors[Math.floor(rng() * colors.length)],
        rot: Math.PI / 2,
      });
    }
  }

  /** Lapangan olahraga bergaris. */
  court({ x, z, w, d, color = 0xd98c5f }) {
    this.slab({ x, z, w, d, color });
    const line = 0xffffff;
    this._mesh(BOX, line, [w * 0.92, 0.02, 0.1], [x, 0.07, z - d * 0.46], this.group, false);
    this._mesh(BOX, line, [w * 0.92, 0.02, 0.1], [x, 0.07, z + d * 0.46], this.group, false);
    this._mesh(BOX, line, [0.1, 0.02, d * 0.92], [x - w * 0.46, 0.07, z], this.group, false);
    this._mesh(BOX, line, [0.1, 0.02, d * 0.92], [x + w * 0.46, 0.07, z], this.group, false);
    this._mesh(BOX, line, [w * 0.92, 0.02, 0.1], [x, 0.07, z], this.group, false);
  }

  /** Palang salib merah di dinding depan (menghadap +z). */
  cross({ x, y, z, s = 1.6 }) {
    this._mesh(BOX, 0xd62828, [s, s * 0.32, 0.12], [x, y, z], this.group, false);
    this._mesh(BOX, 0xd62828, [s * 0.32, s, 0.12], [x, y, z], this.group, false);
  }

  /** Deretan tiang di depan gedung pemerintahan. */
  columns({ x, z, count = 6, spacing = 2, h = 3.6, color = 0xf5f0e6 }) {
    for (let i = 0; i < count; i++) {
      this._mesh(CYLINDER, color, [0.25, h, 0.25], [x + (i - (count - 1) / 2) * spacing, h / 2, z]);
    }
  }

  // --- benda kecil -------------------------------------------------------

  car({ x, z, color = 0xe63946, rot = 0, white = false }) {
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.rotation.y = rot;
    this._mesh(BOX, white ? 0xffffff : color, [1.6, 0.5, 0.8], [0, 0.35, 0], g);
    this._mesh(BOX, 0xdfe8ee, [0.8, 0.4, 0.7], [-0.1, 0.8, 0], g);
    this.group.add(g);
    return g;
  }

  stall({ x, z, color = 0xe76f51, rot = 0 }) {
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.rotation.y = rot;
    this._mesh(BOX, 0x8a6d4b, [1.6, 0.7, 0.8], [0, 0.35, 0], g);
    this._mesh(BOX, color, [1.9, 0.12, 1.2], [0, 1.6, 0], g);
    this._mesh(CYLINDER, 0x6b4f3a, [0.05, 1.6, 0.05], [-0.8, 0.8, 0.5], g);
    this._mesh(CYLINDER, 0x6b4f3a, [0.05, 1.6, 0.05], [0.8, 0.8, 0.5], g);
    this.group.add(g);
    return g;
  }

  bench({ x, z, rot = 0 }) {
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.rotation.y = rot;
    this._mesh(BOX, 0x8a6d4b, [1.2, 0.1, 0.4], [0, 0.45, 0], g);
    this._mesh(BOX, 0x8a6d4b, [1.2, 0.35, 0.08], [0, 0.7, -0.2], g);
    this.group.add(g);
    return g;
  }

  flag({ x, z, h = 5, color = 0xd62828 }) {
    this._mesh(CYLINDER, 0xd9d9d9, [0.07, h, 0.07], [x, h / 2, z]);
    this._mesh(BOX, color, [1.2, 0.7, 0.04], [x + 0.65, h - 0.45, z], this.group, false);
    this._mesh(BOX, 0xffffff, [1.2, 0.35, 0.05], [x + 0.65, h - 0.62, z], this.group, false);
  }

  fountain({ x, z, r = 1.1 }) {
    this._mesh(CYLINDER, 0xc8c8c8, [r, 0.4, r], [x, 0.2, z]);
    this._mesh(CYLINDER, 0x6ec6e6, [r * 0.82, 0.42, r * 0.82], [x, 0.21, z], this.group, false);
    this._mesh(CYLINDER, 0xc8c8c8, [0.12, 0.9, 0.12], [x, 0.7, z]);
  }

  lamp({ x, z }) {
    this._mesh(CYLINDER, 0x3f444a, [0.07, 2.6, 0.07], [x, 1.3, z]);
    this._mesh(BOX, 0xfff3c4, [0.35, 0.18, 0.35], [x, 2.65, z], this.group, false);
  }

  /** Pagar lurus dari (x1,z1) ke (x2,z2). */
  fence({ x1, z1, x2, z2, color = 0xf4efe3, h = 0.6 }) {
    const len = Math.hypot(x2 - x1, z2 - z1);
    const mesh = this._mesh(BOX, color, [len, h, 0.08], [(x1 + x2) / 2, h / 2, (z1 + z2) / 2]);
    mesh.rotation.y = -Math.atan2(z2 - z1, x2 - x1);
    return mesh;
  }

  // `solid`: jadi rintangan bagi agent. Hanya pohon sebar di luar lapangan yang solid.
  tree({ x, z, s = 1, color = TREE_GREENS[0], solid = false }) {
    const g = new THREE.Group();
    g.position.set(x, 0, z);
    g.scale.setScalar(s);
    const trunk = new THREE.Mesh(TRUNK, mat(0x7a5232));
    trunk.position.y = 0.4;
    trunk.castShadow = true;
    const foliage = new THREE.Mesh(FOLIAGE, mat(color));
    foliage.position.y = 1.6;
    foliage.castShadow = true;
    g.add(trunk, foliage);
    this.group.add(g);
    if (solid) this.obstacles.push({ x, z, r: 0.5 * s });
    return g;
  }

  /** Taburkan pohon di luar lapangan, di luar jalan, dan tidak menembus bangunan. */
  trees(count, { seed = 7, spread = 18 } = {}) {
    const { halfWidth: hw, halfDepth: hd } = WORLD;
    const rng = mulberry32(seed);
    let placed = 0;
    let attempts = 0;
    while (placed < count && attempts < count * 30) {
      attempts++;
      const x = randRange(rng, -hw - spread, hw + spread);
      const z = randRange(rng, -hd - spread, hd + spread);
      const insideField = Math.abs(x) < hw + 1.5 && Math.abs(z) < hd + 1.5;
      const onRoad = Math.abs(z) < 3 || Math.abs(x) < 3;
      if (insideField || onRoad) continue;
      if (Math.abs(x) > WALK.halfWidth - 1 || Math.abs(z) > WALK.halfDepth - 1) continue;
      const hitsBuilding = this.obstacles.some(
        (o) => o.hx !== undefined && Math.abs(x - o.x) < o.hx + 1.4 && Math.abs(z - o.z) < o.hz + 1.4,
      );
      if (hitsBuilding) continue;
      this.tree({ x, z, s: randRange(rng, 0.8, 1.4), color: TREE_GREENS[placed % TREE_GREENS.length], solid: true });
      placed++;
    }
  }

  /** Lampu jalan sepanjang kedua jalan, di luar lapangan. */
  streetLamps() {
    const { halfWidth: hw, halfDepth: hd } = WORLD;
    const offset = 2.1;
    for (const sign of [-1, 1]) {
      for (let d = hw + 4; d <= hw + 24; d += 7) this.lamp({ x: sign * d, z: offset * sign });
      for (let d = hd + 4; d <= hd + 24; d += 7) this.lamp({ x: -offset * sign, z: sign * d });
    }
  }
}
