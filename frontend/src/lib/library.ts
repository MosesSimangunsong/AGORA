import type { AgentPersona, AgentPlan, LibraryCharacter } from '../types'
import { call, json } from './api'

// Pustaka karakter (backend/app/library.py): watak yang disimpan untuk dipakai ulang di skenario lain.

export function fetchCharacters(): Promise<LibraryCharacter[]> {
  return call('/api/characters')
}

export function saveCharacter(persona: AgentPersona, sourceRole: string) {
  return call<{ character: LibraryCharacter; corrections: string[] }>('/api/characters', json({ character: persona, source_role: sourceRole }))
}

/** Simpan watak satu orang dari skenario yang sudah dijalankan (riwayat atau perbandingan). */
export function saveRunCharacter(runId: number, name: string) {
  return call<{ character: LibraryCharacter; corrections: string[] }>(`/api/agents/runs/${runId}/characters`, json({ name }))
}

export function importMarkdown(markdown: string) {
  return call<{ character: LibraryCharacter; corrections: string[] }>('/api/characters/import', json({ markdown }))
}

export function deleteCharacter(id: number) {
  return call<{ deleted: number }>(`/api/characters/${id}`, { method: 'DELETE' })
}

/** Isian persona yang bisa disunting di layar Cek persona; angka engine dihitung ulang backend. */
export type PersonaFields = Pick<
  AgentPersona,
  'name' | 'age' | 'background' | 'traits' | 'speech' | 'worry' | 'stubbornness' | 'influence' | 'activity' | 'leaning'
>

const peopleUrl = (planId: string) => `/api/agents/plan/${encodeURIComponent(planId)}/people`

/** Sunting watak orang urutan `slot` di plan yang belum dijalankan. */
export function editPerson(planId: string, slot: number, persona: Partial<PersonaFields>) {
  return call<{ plan: AgentPlan; notes: string[] }>(`${peopleUrl(planId)}/${slot}`, { ...json({ persona }), method: 'PUT' })
}

/** Tambah satu orang ke kelompok `roleId`: watak baru ditulis AI, atau karakter pustaka bila `characterId` diisi. */
export function addPerson(planId: string, roleId: string, characterId: number | null = null) {
  return call<{ plan: AgentPlan; notes: string[]; slot: number }>(peopleUrl(planId), json({ role_id: roleId, character_id: characterId }))
}

const rolesUrl = (planId: string) => `/api/agents/plan/${encodeURIComponent(planId)}/roles`

/** Kelompok baru (misalnya Senior developer) yang mirip kelompok `likeRoleId`; watak anggotanya ditulis AI. */
export function addRole(planId: string, group: { label: string; count: number; impact: number; likeRoleId: string }) {
  return call<{ plan: AgentPlan; notes: string[]; role_id: string }>(
    rolesUrl(planId),
    json({ label: group.label, count: group.count, impact: group.impact, like_role_id: group.likeRoleId }),
  )
}

/** Ganti nama atau sikap sebuah kelompok. */
export function editRole(planId: string, roleId: string, changes: { label?: string; impact?: number }) {
  return call<{ plan: AgentPlan; notes: string[] }>(`${rolesUrl(planId)}/${encodeURIComponent(roleId)}`, { ...json(changes), method: 'PATCH' })
}

/** Hapus sebuah kelompok beserta anggotanya. */
export function removeRole(planId: string, roleId: string) {
  return call<{ plan: AgentPlan; notes: string[] }>(`${rolesUrl(planId)}/${encodeURIComponent(roleId)}`, { method: 'DELETE' })
}

/** Keluarkan orang urutan `slot` dari plan (setiap kelompok tetap minimal satu orang). */
export function removePerson(planId: string, slot: number) {
  return call<{ plan: AgentPlan; notes: string[] }>(`${peopleUrl(planId)}/${slot}`, { method: 'DELETE' })
}

/** Ganti persona urutan `slot` di plan dengan karakter pustaka; mengembalikan plan yang sudah diperbarui. */
export function castCharacter(planId: string, slot: number, characterId: number) {
  return call<{ plan: AgentPlan; notes: string[] }>(`/api/agents/plan/${encodeURIComponent(planId)}/cast`, json({ slot, character_id: characterId }))
}
