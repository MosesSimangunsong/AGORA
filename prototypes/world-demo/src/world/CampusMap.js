import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { WALK, WORLD, ZONES } from '../vocab.js';
import { clamp, mulberry32, randRange } from '../utils/random.js';
import { MapKit } from './MapKit.js';

// Komponen peta: lapangan kosong dengan jalan bersilang dan 5 zona.
// Tombol perintah yang dipakai sutradara/ambient:
//   getZonePoint(zoneId)      titik acak di dalam zona
//   randomPoint()             titik acak di lapangan
//   randomPointNear(pos, r)   titik acak di sekitar posisi
//   clamp(vec)                menahan posisi tetap di dalam lapangan
//   highlightZone(zoneId, ms) menyorot zona (misalnya saat pengumuman)

const ROAD_WIDTH = 3.2;
const materialCache = new Map();

function flatMaterial(color) {
  if (!materialCache.has(color)) {
    materialCache.set(color, new THREE.MeshStandardMaterial({ color, flatShading: true, roughness: 0.9 }));
  }
  return materialCache.get(color);
}

export class CampusMap {
  // `template` opsional (lihat MapTemplates.js). Tanpa template = map generik "tanah kosong".
  constructor(template = null) {
    this.template = template;
    // Rintangan: kotak {x, z, hx, hz} dan lingkaran {x, z, r}. Diisi saat membangun scenery.
    this.obstacles = [];
    this.group = new THREE.Group();
    this.group.name = 'CampusMap';
    this.zonePads = new Map();
    this._pulses = new Map();
    this._time = 0;
    this._build();
  }

  _build() {
    const { halfWidth: hw, halfDepth: hd } = WORLD;
    const colors = this.template?.colors ?? {};

    // Rumput luar (di luar area jalan kaki).
    const outer = new THREE.Mesh(new THREE.PlaneGeometry(hw * 2 + 60, hd * 2 + 60), flatMaterial(colors.outer ?? 0x7fb069));
    outer.rotation.x = -Math.PI / 2;
    outer.receiveShadow = true;
    this.group.add(outer);

    // Lapangan utama (area yang boleh dilalui agent).
    const field = new THREE.Mesh(new THREE.PlaneGeometry(hw * 2, hd * 2), flatMaterial(colors.field ?? 0x9ccc7a));
    field.rotation.x = -Math.PI / 2;
    field.position.y = 0.005;
    field.receiveShadow = true;
    this.group.add(field);

    this._buildRoads(hw, hd, colors.road ?? 0x5b6168);
    this._buildZones();
    this._buildScenery(hw, hd);
  }

  _buildRoads(hw, hd, roadColor) {
    const roadMaterial = flatMaterial(roadColor);
    const horizontal = new THREE.Mesh(new THREE.BoxGeometry(hw * 2 + 60, 0.04, ROAD_WIDTH), roadMaterial);
    horizontal.position.y = 0.02;
    horizontal.receiveShadow = true;
    const vertical = new THREE.Mesh(new THREE.BoxGeometry(ROAD_WIDTH, 0.04, hd * 2 + 60), roadMaterial);
    vertical.position.y = 0.021;
    vertical.receiveShadow = true;
    this.group.add(horizontal, vertical);

    // Marka putus-putus, dilewati di sekitar zona Pusat.
    const dashMaterial = flatMaterial(0xf5f1e6);
    const dashAlongX = new THREE.BoxGeometry(1.2, 0.01, 0.14);
    const dashAlongZ = new THREE.BoxGeometry(0.14, 0.01, 1.2);
    const skip = ZONES.center.radius + 1;
    for (let x = -hw - 28; x <= hw + 28; x += 3) {
      if (Math.abs(x) < skip) continue;
      const dash = new THREE.Mesh(dashAlongX, dashMaterial);
      dash.position.set(x, 0.045, 0);
      this.group.add(dash);
    }
    for (let z = -hd - 28; z <= hd + 28; z += 3) {
      if (Math.abs(z) < skip) continue;
      const dash = new THREE.Mesh(dashAlongZ, dashMaterial);
      dash.position.set(0, 0.046, z);
      this.group.add(dash);
    }
  }

  _buildZones() {
    const postGeometry = new THREE.CylinderGeometry(0.06, 0.06, 1.4, 6);
    const boardGeometry = new THREE.BoxGeometry(1.1, 0.5, 0.08);

    for (const [zoneId, zone] of Object.entries(ZONES)) {
      const [cx, cz] = zone.center;
      // Material sendiri per zona supaya bisa disorot tanpa memengaruhi zona lain.
      const padMaterial = new THREE.MeshStandardMaterial({
        color: zone.color,
        flatShading: true,
        roughness: 0.9,
        emissive: 0x000000,
      });
      const pad = new THREE.Mesh(new THREE.CylinderGeometry(zone.radius, zone.radius, 0.04, 6), padMaterial);
      pad.position.set(cx, 0.03, cz);
      pad.receiveShadow = true;
      this.group.add(pad);
      this.zonePads.set(zoneId, pad);

      // Papan nama zona.
      const signX = cx + zone.radius * 0.8;
      const signZ = cz - zone.radius * 0.8;
      const post = new THREE.Mesh(postGeometry, flatMaterial(0x6b4f3a));
      post.position.set(signX, 0.7, signZ);
      post.castShadow = true;
      const board = new THREE.Mesh(boardGeometry, flatMaterial(0xf4efe3));
      board.position.set(signX, 1.35, signZ);
      board.castShadow = true;
      this.group.add(post, board);

      const labelElement = document.createElement('div');
      labelElement.className = 'zone-label';
      labelElement.textContent = this.template?.zones?.[zoneId]?.label ?? zone.label;
      const label = new CSS2DObject(labelElement);
      label.position.set(signX, 1.9, signZ);
      label.center.set(0.5, 1);
      this.group.add(label);
    }
  }

  _buildScenery(hw, hd) {
    // Template bertema merakit bangunan dan pohonnya sendiri (di luar lapangan).
    if (this.template) {
      this.template.build(new MapKit(this.group, this.obstacles));
      return;
    }

    // Pohon dan lampu hanya di luar lapangan, jadi lapangan tetap kosong untuk agent.
    const rng = mulberry32(7);
    const trunkGeometry = new THREE.CylinderGeometry(0.15, 0.2, 0.8, 5);
    const foliageGeometry = new THREE.ConeGeometry(0.9, 1.8, 6);
    const foliageColors = [0x4f8a4b, 0x5e9c55, 0x467a42];

    let placed = 0;
    let attempts = 0;
    while (placed < 70 && attempts < 1000) {
      attempts++;
      const x = randRange(rng, -hw - 16, hw + 16);
      const z = randRange(rng, -hd - 16, hd + 16);
      const insideField = Math.abs(x) < hw + 1.5 && Math.abs(z) < hd + 1.5;
      const onRoad = Math.abs(z) < ROAD_WIDTH / 2 + 1 || Math.abs(x) < ROAD_WIDTH / 2 + 1;
      if (insideField || onRoad) continue;

      const scale = randRange(rng, 0.8, 1.4);
      const tree = new THREE.Group();
      const trunk = new THREE.Mesh(trunkGeometry, flatMaterial(0x7a5232));
      trunk.position.y = 0.4;
      const foliage = new THREE.Mesh(foliageGeometry, flatMaterial(foliageColors[placed % foliageColors.length]));
      foliage.position.y = 1.6;
      trunk.castShadow = true;
      foliage.castShadow = true;
      tree.add(trunk, foliage);
      tree.scale.setScalar(scale);
      tree.position.set(x, 0, z);
      tree.rotation.y = rng() * Math.PI;
      this.group.add(tree);
      if (Math.abs(x) < WALK.halfWidth && Math.abs(z) < WALK.halfDepth) this.obstacles.push({ x, z, r: 0.5 * scale });
      placed++;
    }

    const poleGeometry = new THREE.CylinderGeometry(0.07, 0.09, 2.6, 6);
    const lampGeometry = new THREE.BoxGeometry(0.35, 0.18, 0.35);
    const offset = ROAD_WIDTH / 2 + 0.5;
    const addLamp = (x, z) => {
      const pole = new THREE.Mesh(poleGeometry, flatMaterial(0x3f444a));
      pole.position.set(x, 1.3, z);
      pole.castShadow = true;
      const lamp = new THREE.Mesh(lampGeometry, flatMaterial(0xfff3c4));
      lamp.position.set(x, 2.65, z);
      this.group.add(pole, lamp);
    };
    for (const sign of [-1, 1]) {
      for (let d = hw + 4; d <= hw + 24; d += 7) addLamp(sign * d, offset * (sign > 0 ? 1 : -1));
      for (let d = hd + 4; d <= hd + 24; d += 7) addLamp(offset * (sign > 0 ? -1 : 1), sign * d);
    }
  }

  getZonePoint(zoneId, rng = Math.random) {
    const zone = ZONES[zoneId] ?? ZONES.center;
    const angle = rng() * Math.PI * 2;
    const radius = Math.sqrt(rng()) * zone.radius * 0.75;
    return new THREE.Vector3(zone.center[0] + Math.cos(angle) * radius, 0, zone.center[1] + Math.sin(angle) * radius);
  }

  // Titik acak di seluruh area jalan (bukan hanya lapangan), di luar rintangan.
  randomPoint(rng = Math.random) {
    const { halfWidth: hw, halfDepth: hd } = WALK;
    for (let i = 0; i < 20; i++) {
      const x = randRange(rng, -hw + 1, hw - 1);
      const z = randRange(rng, -hd + 1, hd - 1);
      if (!this.isBlocked(x, z)) return new THREE.Vector3(x, 0, z);
    }
    return new THREE.Vector3(0, 0, 0);
  }

  randomPointNear(origin, radius, rng = Math.random) {
    const angle = rng() * Math.PI * 2;
    const distance = Math.sqrt(rng()) * radius;
    const point = new THREE.Vector3(origin.x + Math.cos(angle) * distance, 0, origin.z + Math.sin(angle) * distance);
    return this.clamp(point);
  }

  // Menahan posisi di dalam area jalan dan mendorong keluar dari bangunan/pohon.
  clamp(vector) {
    const margin = 0.5;
    const body = 0.45; // jari-jari badan agent
    const limit = (v, half) => clamp(v, -half + margin, half - margin);
    vector.x = limit(vector.x, WALK.halfWidth);
    vector.z = limit(vector.z, WALK.halfDepth);

    for (const o of this.obstacles) {
      const dx = vector.x - o.x;
      const dz = vector.z - o.z;
      if (o.r !== undefined) {
        const min = o.r + body;
        const dist = Math.hypot(dx, dz);
        if (dist < min) {
          const nx = dist > 1e-4 ? dx / dist : 1;
          const nz = dist > 1e-4 ? dz / dist : 0;
          vector.x = o.x + nx * min;
          vector.z = o.z + nz * min;
        }
      } else {
        const px = o.hx + body - Math.abs(dx);
        const pz = o.hz + body - Math.abs(dz);
        if (px > 0 && pz > 0) {
          if (px < pz) vector.x += (dx >= 0 ? 1 : -1) * px;
          else vector.z += (dz >= 0 ? 1 : -1) * pz;
        }
      }
    }
    vector.x = limit(vector.x, WALK.halfWidth);
    vector.z = limit(vector.z, WALK.halfDepth);
    return vector;
  }

  /** Apakah titik berada di dalam bangunan/pohon (dengan ruang ekstra `pad`). */
  isBlocked(x, z, pad = 0.6) {
    for (const o of this.obstacles) {
      if (o.r !== undefined) {
        if (Math.hypot(x - o.x, z - o.z) < o.r + pad) return true;
      } else if (Math.abs(x - o.x) < o.hx + pad && Math.abs(z - o.z) < o.hz + pad) {
        return true;
      }
    }
    return false;
  }

  /** Apakah garis lurus dari `a` ke `b` bebas dari rintangan? Dipakai agar agent tidak menabrak dinding. */
  segmentClear(a, b, pad = 0.6) {
    const dx = b.x - a.x;
    const dz = b.z - a.z;
    for (const o of this.obstacles) {
      if (o.r !== undefined) {
        const len2 = dx * dx + dz * dz || 1;
        const t = clamp(((o.x - a.x) * dx + (o.z - a.z) * dz) / len2, 0, 1);
        if (Math.hypot(a.x + dx * t - o.x, a.z + dz * t - o.z) < o.r + pad) return false;
      } else {
        // Garis vs kotak (metode slab).
        const hx = o.hx + pad;
        const hz = o.hz + pad;
        let t0 = 0;
        let t1 = 1;
        let hit = true;
        for (const [d, start, lo, hi] of [
          [dx, a.x, o.x - hx, o.x + hx],
          [dz, a.z, o.z - hz, o.z + hz],
        ]) {
          if (Math.abs(d) < 1e-9) {
            if (start < lo || start > hi) hit = false;
          } else {
            let ta = (lo - start) / d;
            let tb = (hi - start) / d;
            if (ta > tb) [ta, tb] = [tb, ta];
            t0 = Math.max(t0, ta);
            t1 = Math.min(t1, tb);
            if (t0 > t1) hit = false;
          }
        }
        if (hit) return false;
      }
    }
    return true;
  }

  highlightZone(zoneId, durationMs = 2500) {
    if (this.zonePads.has(zoneId)) this._pulses.set(zoneId, durationMs / 1000);
  }

  // Dipanggil saat map diganti: buang label HTML (CSS2D tidak membersihkannya sendiri).
  dispose() {
    this.group.traverse((object) => {
      if (object.element?.parentNode) object.element.parentNode.removeChild(object.element);
    });
    for (const pad of this.zonePads.values()) pad.material.dispose();
    this.zonePads.clear();
    this._pulses.clear();
  }

  update(dt) {
    this._time += dt;
    for (const [zoneId, remaining] of this._pulses) {
      const material = this.zonePads.get(zoneId).material;
      const left = remaining - dt;
      if (left <= 0) {
        material.emissive.setHex(0x000000);
        this._pulses.delete(zoneId);
      } else {
        material.emissive.setHex(0xffffff);
        material.emissiveIntensity = 0.2 + 0.2 * Math.sin(this._time * 8);
        this._pulses.set(zoneId, left);
      }
    }
  }
}
