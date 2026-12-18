import type { AgentPersona, AgentPlan, LibraryCharacter } from '../types'

// Pustaka karakter (backend/app/library.py): watak yang disimpan untuk dipakai ulang di skenario lain.

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new Error('Tidak bisa terhubung ke backend. Pastikan backend sudah berjalan (npm run dev).')
  }
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new Error(typeof body?.detail === 'string' ? body.detail : `Permintaan gagal (${res.status}).`)
  return body as T
}

const json = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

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
