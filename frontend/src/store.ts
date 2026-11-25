import { create } from 'zustand'
import { castModels } from './lib/casting'
import type { ChatLine, EngineAgent, EngineReport, EngineRun, Persona, Stance } from './types'

type Phase = 'chat' | 'world' | 'report'

// Perintah interaksi untuk satu orang, dibuat sutradara (lib/director.ts) dari event DISCUSSION asli.
export interface Interaction {
  id: number
  role: 'speak' | 'listen'
  partnerId: string | null
  stand: [number, number] | null // tempat berdiri saat bercakap
  duration: number // detik gestur bicara/dengar setelah tiba
  text?: string // kalimat yang diucapkan (hanya untuk role 'speak')
}

export interface Announcement {
  text: string
  zone: string | null
  at: number
}

export const STANCE_FROM_ENGINE: Record<string, Stance> = { support: 'setuju', neutral: 'netral', oppose: 'menolak' }

interface SimulationState {
  phase: Phase
  scenario: string // pertanyaan utama profil
  status: string
  error: string
  seed: number | null
  personas: Persona[]
  stances: Record<string, Stance>
  scores: Record<string, number>
  lastLine: Record<string, ChatLine> // gelembung terakhir per agen
  interaction: Record<string, Interaction>
  thinkTick: Record<string, number> // bertambah tiap STANCE_CHANGE: pemicu gestur berpikir
  round: number
  maxRounds: number
  announcement: Announcement | null
  report: EngineReport | null
  loadRun: (run: EngineRun) => void
  setStance: (agentId: string, stance: Stance, score: number) => void
  showLine: (agentId: string, text: string) => void
  setInteractions: (patch: Record<string, Interaction>) => void
  clearInteraction: (personaId: string, id: number) => void
  setRound: (round: number) => void
  setAnnouncement: (announcement: Announcement | null) => void
  finish: (report: EngineReport) => void
  setError: (error: string) => void
  begin: (scenario: string) => void
  reset: () => void
}

const initial = {
  phase: 'chat' as Phase,
  scenario: '',
  status: '',
  error: '',
  seed: null as number | null,
  personas: [] as Persona[],
  stances: {} as Record<string, Stance>,
  scores: {} as Record<string, number>,
  lastLine: {} as Record<string, ChatLine>,
  interaction: {} as Record<string, Interaction>,
  thinkTick: {} as Record<string, number>,
  round: 0,
  maxRounds: 5,
  announcement: null as Announcement | null,
  report: null as EngineReport | null,
}

function toPersonas(agents: EngineAgent[]): Persona[] {
  const models = castModels(agents.map((a) => ({ id: a.agent_id, name: a.display_name, appearance: a.appearance })))
  return agents.map((a) => ({
    id: a.agent_id,
    name: a.display_name,
    role: a.role_label,
    zone: a.zone_id,
    appearance: a.appearance,
    model: models[a.agent_id] ?? null,
  }))
}

export const useSimulation = create<SimulationState>((set) => ({
  ...initial,
  begin: (scenario) => set({ ...initial, scenario, phase: 'world', status: 'Menjalankan engine...' }),
  loadRun: (run) =>
    set({
      scenario: run.profile.main_question,
      seed: run.seed,
      status: '',
      personas: toPersonas(run.agents),
      stances: Object.fromEntries(run.agents.map((a) => [a.agent_id, STANCE_FROM_ENGINE[a.stance_label] ?? 'netral'])),
      scores: Object.fromEntries(run.agents.map((a) => [a.agent_id, a.stance_score])),
    }),
  setStance: (agentId, stance, score) =>
    set((s) => ({
      stances: { ...s.stances, [agentId]: stance },
      scores: { ...s.scores, [agentId]: score },
      thinkTick: { ...s.thinkTick, [agentId]: (s.thinkTick[agentId] ?? 0) + 1 },
    })),
  showLine: (agentId, text) =>
    set((s) => ({ lastLine: { ...s.lastLine, [agentId]: { speakerId: agentId, text, at: Date.now() } } })),
  setInteractions: (patch) => set((s) => ({ interaction: { ...s.interaction, ...patch } })),
  clearInteraction: (personaId, id) =>
    set((s) => {
      if (s.interaction[personaId]?.id !== id) return s
      const next = { ...s.interaction }
      delete next[personaId]
      return { interaction: next }
    }),
  setRound: (round) => set({ round }),
  setAnnouncement: (announcement) => set({ announcement }),
  finish: (report) => set({ report, phase: 'report' }),
  setError: (error) => set({ error }),
  reset: () => set(initial),
}))
