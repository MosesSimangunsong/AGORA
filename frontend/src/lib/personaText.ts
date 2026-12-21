import type { AgentPersona } from '../types'

// Label dan rumus persona. Angkanya berasal dari backend (backend/app/personas.py); di sini hanya dijelaskan.
export const LEVEL_LABEL: Record<string, string> = { low: 'rendah', medium: 'sedang', high: 'tinggi' }
export const LEANING_LABEL: Record<string, string> = {
  much_more_oppose: 'jauh lebih menolak',
  more_oppose: 'lebih menolak',
  role: 'sesuai peran',
  more_support: 'lebih mendukung',
  much_more_support: 'jauh lebih mendukung',
}
const OPINION_SCALE = 60

export const num = (n: number) => n.toLocaleString('id-ID', { maximumFractionDigits: 2 })
export const signed = (n: number) => (n > 0 ? '+' : '') + num(n)

/** Sama dengan stance_label di backend: di bawah -20 menolak, di atas 20 mendukung. */
export function stanceText(score: number): string {
  return score > 20 ? 'mendukung' : score < -20 ? 'menolak' : 'netral'
}

export interface EngineLine {
  label: string
  value: string
  detail: string
}

export function engineLines(p: AgentPersona): EngineLine[] {
  const e = p.engine
  const raw = e.role_impact + e.leaning
  const capped = Math.abs(raw) > 1 ? ` (dibatasi ke ${signed(Math.sign(raw))})` : ''
  return [
    {
      label: 'Keteguhan',
      value: `${LEVEL_LABEL[p.stubbornness]} → ${num(e.stubbornness)}`,
      detail: `Tiap ronde: opini baru = ${num(e.stubbornness)} × opini awal + ${num(1 - e.stubbornness)} × rata-rata opini yang ia dengar.`,
    },
    {
      label: 'Pengaruh',
      value: `${LEVEL_LABEL[p.influence]} → ×${num(e.trust_factor)}`,
      detail: `Kepercayaan orang lain kepadanya dikali ${num(e.trust_factor)} (paling tinggi 1).`,
    },
    {
      label: 'Keaktifan',
      value: `${LEVEL_LABEL[p.activity]} → bobot ${num(e.talk_weight)}`,
      detail: `Antrean giliran = (giliran yang sudah didapat + 1) ÷ ${num(e.talk_weight)}; angka kecil dapat giliran lebih dulu.`,
    },
    {
      label: 'Opini awal',
      value: `${signed(e.initial_score)} (${stanceText(e.initial_score)})`,
      detail: `(dampak peran ${signed(e.role_impact)} + condong ${LEANING_LABEL[p.leaning]} ${signed(e.leaning)})${capped} × ${OPINION_SCALE} = ${signed(e.initial_score)}. Skala -100 sampai 100.`,
    },
  ]
}

export function personaMarkdown(p: AgentPersona, roleLabel: string): string {
  const lines = [
    `# ${p.name}, ${roleLabel}`,
    '',
    `Umur ${p.age}` + (p.from_prompt ? ` · dari prompt: "${p.prompt_note}"` : ''),
    '',
    '## Latar',
    p.background,
    '',
    '## Sifat',
    p.traits.join(', '),
    '',
    '## Cara bicara',
    p.speech,
    '',
    '## Yang dipedulikan',
    p.worry,
    '',
    '## Condong',
    LEANING_LABEL[p.leaning] ?? p.leaning,
    '',
    '## Angka engine',
    ...engineLines(p).map((l) => `- ${l.label}: ${l.value}. ${l.detail}`),
    '',
  ]
  return lines.join('\n')
}

export function downloadText(filename: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function fileName(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'persona'
}
