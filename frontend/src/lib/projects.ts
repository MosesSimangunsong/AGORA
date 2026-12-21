// Proyek: satu percakapan berisi beberapa skenario (lihat backend/app/projects.py).
import { call, json } from './api'
import type { Distribution } from '../types'

export interface ProjectBase {
  place: string | null
  population: number
  from_run: number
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

export const fetchProjects = () => call<Project[]>('/api/projects')

export const fetchProject = (id: number | null) => call<ProjectDetail>(`/api/projects/${id ?? 'none'}`)

export const createProject = (name: string) => call<Project>('/api/projects', json({ name }))

export const renameProject = (id: number, name: string) =>
  call<Project>(`/api/projects/${id}`, { ...json({ name }), method: 'PATCH' })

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
