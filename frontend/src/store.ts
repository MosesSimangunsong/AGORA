import { create } from 'zustand'
import type { ChatLine, Persona } from './types'

type Phase = 'chat' | 'world' | 'report'

interface SimulationState {
  phase: Phase
  scenario: string
  status: string
  personas: Persona[]
  lastLine: Record<string, ChatLine> // gelembung terakhir per persona
  round: number
  maxRounds: number
  summary: string
  error: string
  start: (scenario: string) => void
  reset: () => void
}

const initial = {
  phase: 'chat' as Phase,
  scenario: '',
  status: '',
  personas: [],
  lastLine: {},
  round: 0,
  maxRounds: 5,
  summary: '',
  error: '',
}

export const useSimulation = create<SimulationState>((set) => ({
  ...initial,
  start: (scenario) => set({ ...initial, scenario, phase: 'world' }),
  reset: () => set(initial),
}))
