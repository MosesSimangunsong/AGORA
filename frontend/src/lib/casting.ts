import { CHARACTERS, type Appearance, type Gender } from './characters'

// Jenis kelamin untuk 50 nama tetap di backend/app/population.py (NAMES). Nama tanpa jenis kelamin
// jelas (Dian, Eka, Nanda) boleh memakai model mana pun.
const MALE = new Set(['Adi', 'Aji', 'Andi', 'Arga', 'Bagas', 'Bayu', 'Bima', 'Damar', 'Dimas', 'Fauzi', 'Galih', 'Hendra', 'Indra', 'Jaya', 'Putra', 'Raka', 'Reza', 'Rizki', 'Surya', 'Tio', 'Yuda'])
const FEMALE = new Set(['Adel', 'Alya', 'Anisa', 'Ayu', 'Citra', 'Dewi', 'Farah', 'Gita', 'Hana', 'Indah', 'Intan', 'Karin', 'Laras', 'Lina', 'Maya', 'Mira', 'Nadia', 'Nisa', 'Putri', 'Rani', 'Ratna', 'Rina', 'Sari', 'Sinta', 'Tari', 'Wulan'])

export function genderOfName(name: string): Gender | null {
  const first = name.split(' ').pop() ?? name
  if (MALE.has(first)) return 'm'
  if (FEMALE.has(first)) return 'f'
  return null
}

interface Castable {
  id: string
  name: string
  appearance: string
}

/**
 * Memasangkan tiap agen dengan satu model karakter yang berbeda (satu model dipakai satu agen).
 * Prioritas: jenis kelamin cocok dan `appearance` sama, lalu jenis kelamin cocok, lalu model apa pun
 * yang masih bebas. Urutan agen tetap, jadi hasilnya sama setiap kali (replay konsisten).
 */
export function castModels(agents: Castable[]): Record<string, number> {
  const free = new Set(CHARACTERS.map((c) => c.number))
  const byNumber = new Map(CHARACTERS.map((c) => [c.number, c]))
  const result: Record<string, number> = {}

  const pick = (matches: (n: number) => boolean): number | null => {
    for (const n of [...free].sort((a, b) => a - b)) if (matches(n)) return n
    return null
  }

  for (const agent of agents) {
    const gender = genderOfName(agent.name)
    const look = agent.appearance as Appearance
    const fits = (n: number, needLook: boolean) => {
      const c = byNumber.get(n)!
      return (gender === null || c.gender === gender) && (!needLook || c.appearance === look)
    }
    const chosen = pick((n) => fits(n, true)) ?? pick((n) => fits(n, false)) ?? pick(() => true)
    if (chosen !== null) {
      free.delete(chosen)
      result[agent.id] = chosen
    }
  }
  return result
}
