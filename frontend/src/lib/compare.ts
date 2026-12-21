// Bandingkan 2-3 skenario berdampingan (backend/app/compare.py).
import { call } from './api'
import type { Distribution } from '../types'

export type StanceLabel = keyof Distribution

export interface ComparePersonRun {
  role: string
  start: number
  end: number
  label_start: StanceLabel
  label_end: StanceLabel
  worry: string | null
  influencers: { name: string; times: number }[]
}

export interface ComparePerson {
  name: string
  role: string
  runs: ComparePersonRun[]
  differs: boolean // sikap akhirnya tidak sama di semua skenario
}

export interface CompareRun {
  id: number
  created_at: number
  prompt: string
  main_question: string | null
  place: string | null
  population: number
  initial_distribution: Distribution
  final_distribution: Distribution
  average_by_round: number[]
  group_switches: number
  roles: { label: string; impact: number }[]
}

export interface Comparison {
  runs: CompareRun[]
  people: ComparePerson[]
  same_people: boolean
  differing: number
}

export const COMPARE_MIN = 2
export const COMPARE_MAX = 3

export const fetchComparison = (runIds: number[]) => call<Comparison>(`/api/agents/compare?runs=${runIds.join(',')}`)

export const explainComparison = (runIds: number[]) =>
  call<{ text: string; unsupported_numbers: string[] }>(`/api/agents/compare/explain?runs=${runIds.join(',')}`)
