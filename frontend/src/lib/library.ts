import type { AgentPersona, AgentPlan, LibraryCharacter } from '../types'
import { call, json } from './api'

// Pustaka karakter (backend/app/library.py): watak yang disimpan untuk dipakai ulang di skenario lain.

export function fetchCharacters(): Promise<LibraryCharacter[]> {
  return call('/api/characters')
}

export function saveCharacter(persona: AgentPersona, sourceRole: string) {
  return call<{ character: LibraryCharacter; corrections: string[] }>('/api/characters', json({ character: persona, source_role: sourceRole }))
}

export function importMarkdown(markdown: string) {
  return call<{ character: LibraryCharacter; corrections: string[] }>('/api/characters/import', json({ markdown }))
}

export function deleteCharacter(id: number) {
  return call<{ deleted: number }>(`/api/characters/${id}`, { method: 'DELETE' })
}

/** Ganti persona urutan `slot` di plan dengan karakter pustaka; mengembalikan plan yang sudah diperbarui. */
export function castCharacter(planId: string, slot: number, characterId: number) {
  return call<{ plan: AgentPlan; notes: string[] }>(`/api/agents/plan/${encodeURIComponent(planId)}/cast`, json({ slot, character_id: characterId }))
}
