// Pilihan map dunia lewat parameter URL ?map=<tema>. Hanya tema di daftar ini yang diterima, jadi URL
// tidak bisa menunjuk file sembarang. Tema dipilih sekali saat halaman dimuat penuh, sehingga map.glb dan
// map.json selalu berasal dari tema yang sama (tidak bisa tercampur oleh cache).
// Tanpa parameter (atau tema tidak dikenal) tetap memakai map desa bawaan.

export interface MapTheme {
  id: string
  /** Nama tempat untuk HUD. Id yang sama dipakai backend (backend/app/scene.py SETTINGS) untuk scene plan. */
  label: string
  glb: string
  json: string
  /** Map desa bawaan: kebun, padang rumput, dan shader alam hanya dipakai di sini. */
  village: boolean
}

const THEMES: Record<string, MapTheme> = {
  desa: { id: 'desa', label: 'Desa', glb: '/models/map.glb', json: '/models/map.json', village: true },
  // Kantor terbuka (assets/maps/kantor, dibangun lewat /build-map kantor).
  kantor: { id: 'kantor', label: 'Kantor', glb: '/models/maps/kantor/map.glb', json: '/models/maps/kantor/map.json', village: false },
  // Sekolah (SMP Negeri, assets/maps/sekolah): semua aset prosedural Blender (bkit + bkit.arch), polish.py.
  sekolah: { id: 'sekolah', label: 'Sekolah', glb: '/models/maps/sekolah/map.glb', json: '/models/maps/sekolah/map.json', village: false },
  // Pusat kota (alun-alun, balai kota, ruko, taman; assets/maps/city): aset prosedural Blender, polish.py.
  city: { id: 'city', label: 'Pusat kota', glb: '/models/maps/city/map.glb', json: '/models/maps/city/map.json', village: false },
}

export const DEFAULT_MAP = 'desa'

export function hasMapTheme(id: string): boolean {
  return Object.hasOwn(THEMES, id)
}

export function resolveMapTheme(search: string): { theme: MapTheme; unknown: string | null } {
  const requested = new URLSearchParams(search).get('map')
  if (!requested) return { theme: THEMES[DEFAULT_MAP], unknown: null }
  const theme = Object.hasOwn(THEMES, requested) ? THEMES[requested] : undefined
  return theme ? { theme, unknown: null } : { theme: THEMES[DEFAULT_MAP], unknown: requested }
}

const resolved = resolveMapTheme(typeof window === 'undefined' ? '' : window.location.search)
if (resolved.unknown) console.warn(`Map "${resolved.unknown}" tidak dikenal; memakai map ${DEFAULT_MAP}.`)

/** Tema map aktif untuk seluruh sesi halaman. */
export const MAP_THEME: MapTheme = resolved.theme
