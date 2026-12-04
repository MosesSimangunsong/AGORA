import { HOUSE_ROOFS, HOUSE_WALLS } from './MapKit.js';

// Template map bertema. Semuanya memakai 5 zona yang sama (center, north, south, east, west),
// jadi backend tetap hanya mengirim `zone_id`. Template hanya mengganti:
//   - label tiap zona (supaya terbaca sesuai tema)
//   - warna tanah dan jalan
//   - bangunan dan benda di LUAR lapangan
//
// Tata letak penanda tiap zona (sisi jauh dari kamera = tinggi, sisi dekat = rendah):
//   north  -> bangunan di (-11, -21)      east  -> bangunan di (13, -21)
//   west   -> bangunan di (-27, 9)        south -> bangunan rendah di (11, 21)
//   center -> penanda kecil di (0, 0)

const zones = (center, north, south, east, west) => ({
  center: { label: center },
  north: { label: north },
  south: { label: south },
  east: { label: east },
  west: { label: west },
});

/** Barisan rumah di satu baris, melewati jalan (|x| < 3). */
function houseRow(k, { z, from, to, step = 4, seed = 0, rot = 0 }) {
  let n = seed;
  for (let x = from; x <= to; x += step) {
    if (Math.abs(x) < 3) continue;
    k.house({
      x, z, rot,
      color: HOUSE_WALLS[n % HOUSE_WALLS.length],
      roofColor: HOUSE_ROOFS[(n * 2 + 1) % HOUSE_ROOFS.length],
    });
    n++;
  }
}

export const MAP_TEMPLATES = {
  sekolah: {
    label: 'Sekolah',
    colors: { outer: 0x86b76a, field: 0xa5d17f, road: 0x666b72 },
    zones: zones('Lapangan Upacara', 'Ruang Kelas', 'Kantin', 'Perpustakaan', 'Lapangan Olahraga'),
    build(k) {
      k.building({ x: -11, z: -21, w: 14, d: 5, floors: 2, color: 0xf2e3b3, roofColor: 0xc0504d });
      k.building({ x: 13, z: -21, w: 9, d: 5, floors: 2, color: 0xe9c9a0, roof: 'pyramid', roofColor: 0x9c5a3c });
      k.court({ x: -28, z: 9, w: 10, d: 14 });
      k.building({ x: 11, z: 21, w: 9, d: 4, floors: 1, floorH: 1.8, color: 0xf4a261, roof: 'pyramid', roofColor: 0xb5523b });
      k.stall({ x: 6, z: 18.5, color: 0x2a9d8f });
      k.stall({ x: 16, z: 18.5, color: 0xe9c46a });
      k.flag({ x: 0, z: 0, h: 5.5 });
      k.fence({ x1: -22, z1: 17.5, x2: -3, z2: 17.5 });
      k.fence({ x1: 3, z1: 17.5, x2: 22, z2: 17.5 });
      k.trees(40, { seed: 11 });
      k.streetLamps();
    },
  },

  kampus: {
    label: 'Kampus',
    colors: { outer: 0x7fb069, field: 0x9ccc7a, road: 0x5b6168 },
    zones: zones('Plaza Kampus', 'Gedung Kuliah', 'Kantin', 'Perpustakaan', 'Rektorat'),
    build(k) {
      k.building({ x: -11, z: -21, w: 15, d: 6, floors: 3, color: 0xd9d4c7, roofColor: 0x5b6b8c });
      k.building({ x: 13, z: -21, w: 10, d: 6, floors: 2, color: 0xb08968, roof: 'pyramid', roofColor: 0x7a4b2a, roofH: 1.6 });
      k.building({ x: -27, z: 9, w: 6, d: 14, floors: 2, color: 0xf3efe6, roofColor: 0x8d99ae });
      k.building({ x: 11, z: 21, w: 9, d: 4, floors: 1, floorH: 1.8, color: 0xe9c46a, roofColor: 0xb5523b });
      k.stall({ x: 6, z: 18.5, color: 0x2a9d8f });
      k.fountain({ x: 0, z: 0, r: 1.0 });
      k.flag({ x: -23, z: 14, h: 5 });
      k.trees(70, { seed: 7 });
      k.streetLamps();
    },
  },

  perkantoran: {
    label: 'Perkantoran',
    colors: { outer: 0x8fae86, field: 0xb8c2b0, road: 0x4d5359 },
    zones: zones('Plaza Kantor', 'Gedung A', 'Kafetaria', 'Gedung B', 'Area Parkir'),
    build(k) {
      k.building({ x: -11, z: -21, w: 9, d: 8, floors: 8, floorH: 1.3, color: 0x9fb7c9, glass: 0x5a7da0, roofColor: 0x4b5563 });
      k.building({ x: -21, z: -25, w: 8, d: 7, floors: 6, floorH: 1.3, color: 0xb8c4cf, glass: 0x5a7da0, roofColor: 0x4b5563 });
      k.building({ x: 13, z: -21, w: 9, d: 8, floors: 7, floorH: 1.3, color: 0xc7ced6, glass: 0x5a7da0, roofColor: 0x4b5563 });
      k.building({ x: 22, z: -26, w: 8, d: 7, floors: 5, floorH: 1.3, color: 0xa7b4c0, glass: 0x5a7da0, roofColor: 0x4b5563 });
      k.parking({ x: -28, z: 9, w: 10, d: 14, cars: 8, seed: 5 });
      k.building({ x: 11, z: 21, w: 8, d: 4, floors: 1, floorH: 1.8, color: 0xe76f51, roofColor: 0x6b7280 });
      k.bench({ x: 6.5, z: 18.3 });
      k.fountain({ x: 0, z: 0, r: 0.9 });
      k.trees(45, { seed: 21 });
      k.streetLamps();
    },
  },

  gedung_tinggi: {
    label: 'Gedung Tinggi',
    colors: { outer: 0x9aa5ad, field: 0xaeb6bc, road: 0x3f444a },
    zones: zones('Plaza Lobi', 'Menara A', 'Food Court', 'Menara B', 'Parkir Bertingkat'),
    build(k) {
      const glass = 0xdbeeff;
      k.building({ x: -11, z: -22, w: 8, d: 8, floors: 14, floorH: 1.2, color: 0x7fa6c7, glass, roofColor: 0x374151 });
      k.building({ x: -21, z: -26, w: 7, d: 7, floors: 10, floorH: 1.2, color: 0x93b4cf, glass, roofColor: 0x374151 });
      k.building({ x: 13, z: -22, w: 8, d: 8, floors: 12, floorH: 1.2, color: 0xa5b4c4, glass, roofColor: 0x374151 });
      k.building({ x: 22, z: -27, w: 7, d: 7, floors: 16, floorH: 1.2, color: 0x7f93a8, glass, roofColor: 0x374151 });
      k.building({ x: -27, z: 9, w: 7, d: 14, floors: 4, floorH: 1.1, color: 0xb0b3b8, glass: 0x4b5563, roofColor: 0x4b5563 });
      k.building({ x: 11, z: 21, w: 8, d: 4, floors: 1, floorH: 1.8, color: 0xf4a261, roofColor: 0x374151 });
      k.stall({ x: 6, z: 18.5, color: 0x457b9d });
      k.fountain({ x: 0, z: 0, r: 1.0 });
      k.trees(15, { seed: 31 });
      k.streetLamps();
    },
  },

  pusat_belanja: {
    label: 'Pusat Perbelanjaan',
    colors: { outer: 0xa8b89a, field: 0xd7cdb8, road: 0x555a60 },
    zones: zones('Atrium', 'Toko Fashion', 'Food Court', 'Supermarket', 'Area Parkir'),
    build(k) {
      k.building({ x: -11, z: -21, w: 18, d: 8, floors: 3, floorH: 1.4, color: 0xf2b5d4, glass: 0xfff3f8, roofColor: 0xb5838d });
      k.building({ x: 14, z: -21, w: 11, d: 8, floors: 2, floorH: 1.5, color: 0x90be6d, glass: 0xeaf7e1, roofColor: 0x4d908e });
      k.parking({ x: -28, z: 9, w: 10, d: 14, cars: 10, seed: 9 });
      k.building({ x: 11, z: 21, w: 9, d: 4, floors: 1, floorH: 1.8, color: 0xf9c74f, roofColor: 0xf3722c });
      k.stall({ x: 6, z: 18.5, color: 0xf94144 });
      k.stall({ x: 16, z: 18.5, color: 0x43aa8b });
      k.fountain({ x: 0, z: 0, r: 1.1 });
      k.trees(20, { seed: 41 });
      k.streetLamps();
    },
  },

  perumahan: {
    label: 'Kawasan Perumahan',
    colors: { outer: 0x8fc27a, field: 0xa8d48a, road: 0x6e747b },
    zones: zones('Taman Komplek', 'Blok A', 'Pos Satpam & Gerbang', 'Blok B', 'Lapangan Bermain'),
    build(k) {
      houseRow(k, { z: -21, from: -21, to: -5, step: 4, seed: 0 });
      houseRow(k, { z: -26, from: -21, to: -5, step: 4, seed: 2 });
      houseRow(k, { z: -21, from: 6, to: 22, step: 4, seed: 4 });
      houseRow(k, { z: -26, from: 6, to: 22, step: 4, seed: 1 });
      k.court({ x: -28, z: 9, w: 10, d: 14, color: 0x7cc576 });
      k.building({ x: 11, z: 21, w: 3.2, d: 3, floors: 1, floorH: 1.8, color: 0xe9c46a, roof: 'pyramid', roofColor: 0x9c5a3c, roofH: 0.9 });
      k.fence({ x1: 7.5, z1: 20, x2: 7.5, z2: 22.5, color: 0xd62828, h: 1 });
      k.fence({ x1: 14.5, z1: 20, x2: 14.5, z2: 22.5, color: 0xd62828, h: 1 });
      k.tree({ x: 0, z: 0, s: 1.6, color: 0x4f8a4b });
      k.bench({ x: 2.2, z: 1.2 });
      k.trees(55, { seed: 51 });
      k.streetLamps();
    },
  },

  permukiman: {
    label: 'Permukiman',
    colors: { outer: 0xa6a07a, field: 0xc7b896, road: 0x8a7f72 },
    zones: zones('Balai Warga', 'Gang Utara', 'Warung & Pasar', 'Tempat Ibadah', 'Gang Barat'),
    build(k) {
      // Rumah rapat berbagai warna atap seng.
      const roofs = [0xb5523b, 0x8d99ae, 0x9c5a3c, 0x6c7a89, 0xc1121f, 0x7d8f69];
      let n = 0;
      const dense = (x, z) => {
        k.house({
          x, z, w: 2.6, d: 2.4, rot: ((n % 3) - 1) * 0.08,
          color: HOUSE_WALLS[n % HOUSE_WALLS.length], roofColor: roofs[(n * 5 + 2) % roofs.length],
        });
        n++;
      };
      for (const z of [-20.5, -24, -27.5]) {
        for (let x = -22; x <= 22; x += 3.2) {
          if (Math.abs(x) < 3) continue;
          if (z === -20.5 && x > 10 && x < 17) continue; // ruang untuk tempat ibadah
          dense(x, z);
        }
      }
      for (const x of [-25.5, -29, -32.5]) {
        for (let z = -14; z <= 14; z += 3.2) {
          if (Math.abs(z) < 3) continue;
          dense(x, z);
        }
      }
      // Tempat ibadah (kubah hijau + menara).
      k.building({ x: 13.5, z: -20.5, w: 6, d: 5, floors: 1, floorH: 2, color: 0xf1f1e6, roof: 'pyramid', roofColor: 0x2a9d8f, roofH: 2, bands: false });
      k.building({ x: 17.2, z: -20.5, w: 0.9, d: 0.9, floors: 4, floorH: 1.3, color: 0xe8e8dc, roof: 'pyramid', roofColor: 0x2a9d8f, roofH: 1, bands: false });
      // Warung dan pasar kecil di sisi selatan.
      [7, 10, 13, 16].forEach((x, i) => k.stall({ x, z: 19, color: [0xe76f51, 0xf4a261, 0x2a9d8f, 0xe9c46a][i] }));
      k.flag({ x: 0, z: 0, h: 4.5 });
      k.bench({ x: 2.2, z: 1.3 });
      k.trees(25, { seed: 61 });
    },
  },

  rumah_sakit: {
    label: 'Rumah Sakit',
    colors: { outer: 0x9bc4a0, field: 0xcfe3d4, road: 0x5b6168 },
    zones: zones('Lobi & Taman', 'IGD', 'Apotek', 'Rawat Inap', 'Area Parkir'),
    build(k) {
      k.building({ x: -11, z: -21, w: 11, d: 7, floors: 2, floorH: 1.5, color: 0xffffff, glass: 0x8ecae6, roofColor: 0xd9534f });
      k.cross({ x: -11, y: 2.1, z: -21 + 3.6 });
      k.car({ x: -5.5, z: -18.5, white: true, rot: 0 });
      k.building({ x: 13, z: -22, w: 14, d: 7, floors: 5, floorH: 1.3, color: 0xeef2f5, glass: 0x8ecae6, roofColor: 0x8d99ae });
      k.cross({ x: 13, y: 5.2, z: -22 + 3.6, s: 2 });
      k.parking({ x: -28, z: 9, w: 10, d: 14, cars: 6, seed: 13 });
      k.building({ x: 11, z: 21, w: 6, d: 4, floors: 1, floorH: 1.8, color: 0x95d5b2, roofColor: 0x2d6a4f });
      k.cross({ x: 11, y: 1.3, z: 21 - 2.05, s: 0.9 });
      k.tree({ x: 0, z: 0, s: 1.4, color: 0x5e9c55 });
      k.bench({ x: 2.2, z: 1.2 });
      k.trees(35, { seed: 71 });
      k.streetLamps();
    },
  },

  klinik: {
    label: 'Klinik',
    colors: { outer: 0x9ccf9a, field: 0xcfe8cf, road: 0x6a7078 },
    zones: zones('Halaman Depan', 'Poli Umum', 'Apotek', 'Laboratorium', 'Area Parkir'),
    build(k) {
      k.building({ x: -11, z: -20, w: 9, d: 6, floors: 1, floorH: 2.4, color: 0xf4f1de, roofColor: 0x2a9d8f });
      k.cross({ x: -11, y: 1.5, z: -20 + 3.05, s: 1.2 });
      k.building({ x: 13, z: -20, w: 7, d: 6, floors: 1, floorH: 2.4, color: 0xe0fbfc, roofColor: 0x4cc9f0 });
      k.parking({ x: -27, z: 9, w: 7, d: 10, cars: 3, seed: 17 });
      k.building({ x: 11, z: 20, w: 6, d: 4, floors: 1, floorH: 1.8, color: 0x95d5b2, roofColor: 0x2d6a4f });
      k.cross({ x: 11, y: 1.3, z: 20 - 2.05, s: 0.9 });
      // Ruko dan rumah di sekitar klinik.
      const ruko = [0xe5989b, 0xffcdb2, 0xb5e48c, 0xa2d2ff];
      [-20, -16, 6, 10, 18].forEach((x, i) =>
        k.building({ x, z: -27, w: 3.6, d: 4, floors: 2, floorH: 1.4, color: ruko[i % ruko.length], roofColor: 0x6b7280 }));
      k.tree({ x: 0, z: 0, s: 1.3, color: 0x5e9c55 });
      k.bench({ x: 2.2, z: 1.2 });
      k.trees(40, { seed: 81 });
      k.streetLamps();
    },
  },

  pemerintahan: {
    label: 'Pusat Pemerintahan',
    colors: { outer: 0xa0b890, field: 0xcbd5c0, road: 0x555b62 },
    zones: zones('Alun-alun', 'Kantor Utama', 'Pelayanan Publik', 'Gedung Legislatif', 'Balai Pertemuan'),
    build(k) {
      k.building({ x: -11, z: -21, w: 16, d: 7, floors: 3, floorH: 1.4, color: 0xf0e8d8, glass: 0xb7c9d9, roofColor: 0x8d99ae });
      k.columns({ x: -11, z: -21 + 3.9, count: 6, spacing: 2.4, h: 4 });
      k.flag({ x: -20, z: -17.8, h: 6 });
      k.building({ x: 14, z: -21, w: 11, d: 7, floors: 2, floorH: 1.5, color: 0xe6dccb, glass: 0xb7c9d9, roof: 'pyramid', roofColor: 0x9c6644, roofH: 2.2 });
      k.columns({ x: 14, z: -21 + 3.9, count: 4, spacing: 2.4, h: 3 });
      k.building({ x: -27, z: 9, w: 7, d: 12, floors: 2, floorH: 1.4, color: 0xd8c3a5, roofColor: 0x6b705c });
      k.building({ x: 11, z: 21, w: 9, d: 4, floors: 1, floorH: 1.8, color: 0xbde0fe, roofColor: 0x5e6472 });
      k.flag({ x: 0, z: 0, h: 6.5 });
      k.fountain({ x: 3, z: -3, r: 0.8 });
      k.trees(35, { seed: 91 });
      k.streetLamps();
    },
  },
};
