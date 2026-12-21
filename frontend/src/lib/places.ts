import type { Layout, SavedPlace } from '../types'
import { call, json } from './api'

// Pustaka tempat (backend/app/places.py): denah yang disimpan untuk dipakai ulang tanpa dirancang AI lagi.

/** Map Blender bawaan (backend/app/scene.py SETTINGS): tempat siap pakai yang tidak perlu dirancang AI. */
export interface BuiltinMap {
  id: string
  label: string
  description: string
  zones: Record<string, string>
}

export const fetchBuiltinMaps = () => call<BuiltinMap[]>('/api/places/maps')

export function fetchPlaces(): Promise<SavedPlace[]> {
  return call('/api/places')
}

/** Simpan tempat skenario yang sedang terbuka, dengan seed dunianya: susunannya sama persis saat dipakai lagi. */
export function savePlanPlace(planId: string) {
  return call<{ place: SavedPlace; corrections: string[] }>('/api/places', json({ plan_id: planId }))
}

/** Simpan denah hasil scan foto (belum pernah dijalankan, jadi belum punya susunan tetap). */
export function saveScannedPlace(layout: Layout) {
  return call<{ place: SavedPlace; corrections: string[] }>('/api/places', json({ layout }))
}

export function deletePlace(id: number) {
  return call<{ deleted: number }>(`/api/places/${id}`, { method: 'DELETE' })
}

/** Ringkasan satu baris: jenis tempat, label zona, dan apakah susunannya tetap. */
export function describePlace(place: SavedPlace): string {
  const { layout } = place
  const kind = layout.environment === 'indoor' ? 'Dalam ruangan' : 'Luar ruangan'
  const zones = Object.values(layout.zones)
    .map((zone) => zone.label)
    .join(', ')
  const objects = layout.objects?.length ? ` · ${layout.objects.length} benda dari foto` : ''
  const arrangement =
    place.world_seed === null ? 'susunan dibuat saat dipakai' : place.population ? `susunan tetap untuk ${place.population} agen` : 'susunan tetap'
  return `${kind} · ${zones}${objects} · ${arrangement}`
}
