// Kosakata tetap yang dipakai bersama oleh backend dan frontend.
// Backend hanya boleh mengirim ID zona, peran, dan label sikap yang ada di file ini.
// Backend TIDAK mengirim koordinat; posisi ditentukan oleh peta (CampusMap).

// Batas area yang boleh dilalui agent (setengah lebar dan setengah panjang lapangan).
export const WORLD = {
  halfWidth: 22,
  halfDepth: 16,
};

// Batas area yang boleh dilalui agent di seluruh map (lebih luas dari lapangan di atas).
// Bangunan dan pohon di luar lapangan menjadi rintangan; agent berjalan mengitarinya.
export const WALK = {
  halfWidth: 40,
  halfDepth: 30,
};

// Lima zona netral sesuai 07-3D-VISUALIZATION.md (dipakai untuk prompt apa pun).
// `center` di tiap zona = [x, z] di lantai. Sumbu z negatif = utara (atas layar).
export const ZONES = {
  center: { label: 'Pusat', center: [0, 0], radius: 4.2, color: 0xe2d6bd },
  north: { label: 'Area Utara', center: [-11, -10], radius: 3.6, color: 0xa9bfdc },
  south: { label: 'Area Selatan', center: [11, 10], radius: 3.6, color: 0xbedab4 },
  east: { label: 'Area Timur', center: [13, -9], radius: 3.6, color: 0xeac7a0 },
  west: { label: 'Area Barat', center: [-13, 9], radius: 3.6, color: 0xd9c0dc },
};

export const ZONE_IDS = Object.keys(ZONES);

// Template map yang tersedia. `generic` adalah bawaan MVP (tanah kosong); sisanya bertema.
// Semua memakai 5 zona di atas, jadi backend tetap hanya mengirim `zone_id`.
export const MAP_IDS = [
  'generic',
  'sekolah',
  'kampus',
  'perkantoran',
  'gedung_tinggi',
  'pusat_belanja',
  'perumahan',
  'permukiman',
  'rumah_sakit',
  'klinik',
  'pemerintahan',
];

// Kosakata tampilan badan. Peran bebas (dari profil skenario), tampilan tetap.
export const APPEARANCES = ['casual', 'formal', 'uniform', 'worker', 'student'];

// Warna cincin sikap + ikon teks, supaya tidak bergantung pada warna saja.
export const STANCE = {
  support: { label: 'Setuju', icon: '+', color: 0x3b82f6 },
  neutral: { label: 'Netral', icon: '=', color: 0x9ca3af },
  oppose: { label: 'Menolak', icon: '-', color: 0xef4444 },
};

export function stanceFromScore(score) {
  if (score <= -21) return 'oppose';
  if (score >= 21) return 'support';
  return 'neutral';
}

export function toCssColor(hex) {
  return `#${hex.toString(16).padStart(6, '0')}`;
}
