import { call } from './api'

// Log lengkap satu run (backend/app/runlog.py): semua event dengan nama orang, peran, zona, dan teks argumen.

export interface LogPerson {
  id: string
  name: string
  role: string
}

export type LogKind = 'announcement' | 'discussion' | 'action' | 'stance' | 'rejected' | 'error' | 'other'
type Label = 'support' | 'neutral' | 'oppose'

interface Base {
  seq: number
  round: number
  type: string
  zone: string | null
  actor?: LogPerson | null
  target?: LogPerson | null
  text?: string
}

export type LogEntry =
  | (Base & { kind: 'announcement'; text: string; reached: LogPerson[] })
  | (Base & {
      kind: 'discussion'
      actor: LogPerson
      target: LogPerson
      text: string
      emotion: string | null
      reason: string | null
      argument: string | null
      internal_stance: Label | null
      expressed_stance: Label | null
      mismatch: boolean
      overheard_by: LogPerson[]
      trust: number | null
    })
  | (Base & { kind: 'action'; actor: LogPerson; action: string; text: string; emotion: string | null; reason: string | null })
  | (Base & {
      kind: 'stance'
      actor: LogPerson
      changes: { agent: LogPerson; before: number; after: number; label_before: Label; label_after: Label }[]
      influences: { agent: LogPerson; opinion: number; trust: number; factor: number; channel: 'direct' | 'overheard' }[]
      stubbornness: number | null
      initial_opinion: number | null
      calculation: { self_weight: number; current: number; social: number; result: number } | null
      switched: boolean
    })
  | (Base & { kind: 'rejected'; actor: LogPerson; text: string; attempt: { action: string | null; speech: string | null; target: LogPerson | null } })
  | (Base & { kind: 'error'; actor: LogPerson; text: string })
  | (Base & { kind: 'other'; text: string })

export interface RunLog {
  run: {
    id: number
    created_at: number
    prompt: string
    seed: number
    llm: string
    status: string
    main_question: string | null
    announcement: string | null
    place: string | null
  }
  people: LogPerson[]
  counts: Record<LogKind, number>
  rounds: { round: number; entries: LogEntry[] }[]
}

export interface RunSummary {
  id: number
  created_at: number
  prompt: string
  seed: number
  llm: string
  status: string
}

export function fetchRunLog(id: number): Promise<RunLog> {
  return call(`/api/agents/runs/${id}/log`)
}

export function fetchRuns(): Promise<RunSummary[]> {
  return call('/api/agents/runs')
}

/** Id run dari `?log=<id>`; halaman log tampil sendiri tanpa dunia 3D. */
export function logRunFromUrl(): number | null {
  const raw = new URLSearchParams(window.location.search).get('log')
  return raw && /^\d+$/.test(raw) ? Number(raw) : null
}

export function logUrl(id: number): string {
  return `${window.location.pathname}?log=${id}`
}

export function statusText(status: string): string {
  if (status === 'completed') return 'Selesai'
  if (status === 'running') return 'Masih berjalan'
  return 'Terputus sebelum selesai'
}
