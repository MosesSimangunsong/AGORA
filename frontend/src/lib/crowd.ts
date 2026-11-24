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
export type AnimName = 'idle' | 'walk' | 'talk' | 'listen' | 'think'

export interface AnimState {
  name: AnimName
  speed: number // kecepatan jalan saat ini (satuan dunia per detik)
  turning: boolean // berputar di tempat: kaki melangkah pelan
}
