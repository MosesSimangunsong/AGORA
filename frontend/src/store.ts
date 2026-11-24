import { create } from 'zustand'
import type { ChatLine, Persona } from './types'

type Phase = 'chat' | 'world' | 'report'

// Perintah interaksi untuk satu orang, dibuat sutradara (lib/director.ts) dari event 'chat' asli.
export interface Interaction {
  id: number
  role: 'speak' | 'listen'
  partnerId: string | null
  stand: [number, number] | null // tempat berdiri saat bercakap
  duration: number // detik gestur bicara/dengar setelah tiba
}

interface SimulationState {
  phase: Phase
  scenario: string
  status: string
  personas: Persona[]
  lastLine: Record<string, ChatLine> // gelembung terakhir per persona
  interaction: Record<string, Interaction>
  lastSpeakerId: string | null
  round: number
  maxRounds: number
  summary: string
  error: string
  setInteractions: (patch: Record<string, Interaction>) => void
  clearInteraction: (personaId: string, id: number) => void
  start: (scenario: string) => void
  reset: () => void
}

const initial = {
  phase: 'chat' as Phase,
  scenario: '',
  status: '',
  personas: [],
  lastLine: {},
  interaction: {} as Record<string, Interaction>,
  lastSpeakerId: null as string | null,
  round: 0,
  maxRounds: 5,
  summary: '',
  error: '',
}

export const useSimulation = create<SimulationState>((set) => ({
  ...initial,
  setInteractions: (patch) => set((s) => ({ interaction: { ...s.interaction, ...patch } })),
  clearInteraction: (personaId, id) =>
    set((s) => {
      if (s.interaction[personaId]?.id !== id) return s
      const next = { ...s.interaction }
      delete next[personaId]
      return { interaction: next }
    }),
  start: (scenario) => set({ ...initial, scenario, phase: 'world' }),
  reset: () => set(initial),
}))
