import { useEffect, useState } from 'react'
import { MAP_THEME } from '../lib/mapTheme'

// Lokasi file model 3D (folder frontend/public/models). Panduan membuatnya ada di
// frontend/public/models/README.md.
export const MODEL_URLS = {
  character: '/models/character.glb',
  // Map aktif sesuai ?map=<tema> (lib/mapTheme.ts); bawaan /models/map.glb.
  map: MAP_THEME.glb,
  // Kebun sayur berpagar di barat laut map, sudah di koordinat map (assets/blender/farm-diorama, mode garden).
  garden: '/models/garden.glb',
}

// 50 karakter berbeda: /models/person1.glb sampai person50.glb (dibuat assets/blender/character-rig/).
// Persona p1 memakai person1, p2 person2, dst. Id lain dipilih dari hash agar konsisten.
export const CHARACTER_COUNT = 50

/** Model karakter ke-N (hasil casting engine ke model, lihat lib/casting.ts). */
export function characterUrl(number: number): string {
  return `/models/person${number}.glb`
}

export function characterUrlFor(agentId: string): string {
  const m = /^p(\d+)$/.exec(agentId)
  const n = m ? (Number(m[1]) - 1) % CHARACTER_COUNT : hashString(agentId) % CHARACTER_COUNT
  return `/models/person${(n + CHARACTER_COUNT) % CHARACTER_COUNT + 1}.glb`
}

// Tinggi rata-rata karakter di dunia (satuan Three.js). Semua model memakai skala yang sama (lihat
// CharacterModel.tsx), jadi orang tinggi dan pendek tetap berbeda tingginya.
export const CHARACTER_HEIGHT = 1.8

const probeCache = new Map<string, Promise<boolean>>()

// Cek apakah file model benar-benar ada. Server dev Vite membalas index.html (status 200)
// untuk file yang tidak ada, jadi tipe isinya juga diperiksa.
function probeModel(url: string): Promise<boolean> {
  let result = probeCache.get(url)
  if (!result) {
    result = fetch(url, { method: 'HEAD' })
      .then((res) => res.ok && !(res.headers.get('content-type') ?? '').includes('text/html'))
      .catch(() => false)
    probeCache.set(url, result)
  }
  return result
}

/** null = sedang dicek, true = file ada, false = tidak ada (pakai bentuk cadangan). */
export function useModelAvailable(url: string): boolean | null {
  const [available, setAvailable] = useState<boolean | null>(null)
  useEffect(() => {
    let active = true
    probeModel(url).then((ok) => {
      if (active) setAvailable(ok)
    })
    return () => {
      active = false
    }
  }, [url])
  return available
}

// Variasi warna baju per orang, ditentukan dari ID supaya konsisten setiap kali dimuat.
const SHIRT_COLORS = ['#4f9dde', '#f2b84b', '#7cc47f', '#e2766b', '#a58fd6', '#34495e', '#f39c12', '#16a085']

export function hashString(text: string): number {
  let h = 2166136261
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

export function shirtColorFor(id: string): string {
  return SHIRT_COLORS[hashString(id) % SHIRT_COLORS.length]
}

/** Angka stabil 0..1 dari ID + garam, untuk variasi kecil per orang (tinggi, kecepatan, fase animasi). */
export function unitFor(id: string, salt: string): number {
  return hashString(id + salt) / 4294967295
}
