// Posisi terkini tiap karakter di dunia 3D. Dipakai untuk menghindari tabrakan antar orang
// dan oleh sutradara (director.ts) untuk menentukan titik pertemuan percakapan.
export interface CrowdEntry {
  x: number
  z: number
  yaw: number
  speed: number
  anim: AnimName // klip yang sedang diminta (dibaca tes dan sutradara)
}

export const crowd = new Map<string, CrowdEntry>()

// Keadaan animasi yang diminta pengendali gerak (Persona) dan dibaca CharacterModel tiap frame.
// walk = jalan bertujuan (cepat), stroll = jalan santai, turn = berputar di tempat (melangkah kecil).
export type AnimName = 'idle' | 'walk' | 'stroll' | 'turn' | 'talk' | 'listen' | 'think'

export interface AnimState {
  name: AnimName
  speed: number // kecepatan jalan saat ini (satuan dunia per detik)
  turnRate: number // laju putar badan (rad/s, + = ke kiri)
  lookYaw: number // arah pandang relatif terhadap badan (rad, + = ke kiri); kepala menoleh ke sini
  leanRoll: number // badan condong ke dalam tikungan (rad, + = ke kiri)
  leanPitch: number // badan condong ke depan saat berakselerasi (rad)
}

/** Kecepatan rancangan tiap klip jalan dalam satuan dunia (diisi saat model dimuat). */
export interface DesignSpeeds {
  walk: number
  stroll: number
}
