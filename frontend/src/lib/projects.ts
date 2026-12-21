// Proyek: satu percakapan berisi beberapa skenario (lihat backend/app/projects.py).
import { call, json } from './api'
import type { Distribution, EngineReport } from '../types'

export interface ProjectBase {
  place: string | null
  population: number
  from_run: number
  place_id?: number | null // tempat tersimpan yang sama persis dengan tempat terakhir proyek ini
  roles: { label: string; count: number }[]
}

export interface Project {
  id: number | null // null: run lama yang tidak masuk proyek mana pun
  name: string
  runs?: number
  base: ProjectBase | null
  updated_at?: number
}

export interface ProjectRun {
  id: number
  created_at: number
  prompt: string
  status: string
  main_question: string | null
  place: string | null
  population: number
  initial_distribution?: Distribution
  final_distribution?: Distribution
  narrative?: string
}

export interface ProjectDetail {
  project: Project
  runs: ProjectRun[]
}

/** Hasil satu run untuk dibuka lagi dari riwayat (backend: history.run_result). */
export interface RunResult {
  id: number
  created_at: number
  prompt: string
  seed: number
  llm: string
  status: string
  project_id: number | null
  setting: string | null
  place: string | null
  main_question: string | null
  names: Record<string, string>
  people: { name: string; role: string }[] // urutan agen; wataknya bisa disimpan ke pustaka karakter
  report: EngineReport | null
}

export const fetchResult = (runId: number) => call<RunResult>(`/api/agents/runs/${runId}/result`)

/** Waktu relatif seperti daftar chat: "baru saja", "12 menit lalu", "kemarin", lalu tanggal. */
export function timeAgo(seconds: number, now = Date.now()): string {
  const minutes = Math.floor((now - seconds * 1000) / 60_000)
  if (minutes < 1) return 'baru saja'
  if (minutes < 60) return `${minutes} menit lalu`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} jam lalu`
  if (hours < 48) return 'kemarin'
  return new Date(seconds * 1000).toLocaleDateString('id-ID', { day: 'numeric', month: 'short', year: 'numeric' })
}

export const fetchProjects = () => call<Project[]>('/api/projects')

export const fetchProject = (id: number | null) => call<ProjectDetail>(`/api/projects/${id ?? 'none'}`)

export const createProject = (name: string) => call<Project>('/api/projects', json({ name }))

export const renameProject = (id: number, name: string) => call<Project>(`/api/projects/${id}`, { ...json({ name }), method: 'PATCH' })

export const deleteProject = (id: number) => call<{ deleted: number }>(`/api/projects/${id}`, { method: 'DELETE' })

/** Nama proyek baru dari prompt pertamanya, seperti judul chat. */
export function nameFromPrompt(prompt: string): string {
  const words = prompt.replace(/^(bagaimana jika|gimana kalau|apa jadinya jika)\s+/i, '').trim()
  const name = words.length > 48 ? `${words.slice(0, 48).replace(/\s+\S*$/, '')}...` : words
  return name.charAt(0).toUpperCase() + name.slice(1)
}

// Proyek yang sedang dibuka bertahan saat halaman dimuat ulang (map prosedural) dan setelah laporan ditutup.
const CURRENT = 'agora.project'
export type ProjectView = number | 'none' | null // null: proyek baru yang belum punya skenario

export function savedView(): ProjectView {
  const raw = localStorage.getItem(CURRENT)
  if (raw === 'none') return 'none'
  const id = Number(raw)
  return raw && Number.isInteger(id) ? id : null
}

export function rememberView(view: ProjectView) {
  if (view === null) localStorage.removeItem(CURRENT)
  else localStorage.setItem(CURRENT, String(view))
}
