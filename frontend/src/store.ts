import { create } from 'zustand'
import { castModels } from './lib/casting'
import { simClock } from './lib/simClock'
import type { AgentPlan, ChatLine, EngineAgent, EngineReport, EngineRun, Persona, Stance } from './types'

type Phase = 'chat' | 'personas' | 'world' | 'report'

/** Skenario yang sudah disusun, menunggu persona dicek sebelum simulasi dijalankan. */
export interface PlanReview {
  plan: AgentPlan
  prompt: string
  seed: number
}

// Perintah interaksi untuk satu orang, dibuat sutradara (lib/director.ts) dari event DISCUSSION asli.
export interface Interaction {
  id: number
  role: 'speak' | 'listen'
  partnerId: string | null
  stand: [number, number] | null // tempat berdiri saat bercakap
  duration: number // detik gestur bicara/dengar setelah tiba
  text?: string // kalimat yang diucapkan (hanya untuk role 'speak')
  emotion?: string // engine agen: emosi pembicara, diperagakan wajah dan gestur (MS-1), tidak ditulis sebagai teks
  expressedStance?: string // engine agen: sikap yang diungkapkan (support/neutral/oppose), memilih gestur pembicara
}

// Catatan perilaku per orang yang ditampilkan di panel profil. Semuanya berasal dari event engine.
export interface HistoryEntry {
  round: number
  kind: 'ucap' | 'sikap' | 'aksi'
  text: string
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
  history: Record<string, HistoryEntry[]> // riwayat ucapan dan perubahan sikap per agen
  selectedId: string | null // orang yang profilnya sedang dibuka
  following: boolean // kamera mengikuti orang terpilih
  interaction: Record<string, Interaction>
  thinkTick: Record<string, number> // bertambah tiap STANCE_CHANGE: pemicu gestur berpikir
  round: number
  maxRounds: number
  announcement: Announcement | null
  report: EngineReport | null
  llm: string | null // engine agen: 'gemini', 'openai', atau 'mock'
  setting: string | null // tempat pilihan scene plan (id map), null untuk profil tanpa setting
  placeName: string | null // nama tempat dari denah map prosedural (null untuk map katalog)
  issues: number // keputusan LLM yang gagal atau ditolak engine
  planReview: PlanReview | null
  openReview: (review: PlanReview) => void
  closeReview: () => void
  updatePlan: (plan: AgentPlan) => void
  setStatus: (status: string) => void
  note: (agentId: string, text: string) => void
  addIssue: () => void
  speed: number // kecepatan tontonan (1, 2, 5, 10); tetap dipakai saat simulasi baru dimulai
  setSpeed: (speed: number) => void
  loadRun: (run: EngineRun) => void
  setStance: (agentId: string, stance: Stance, score: number) => void
  showLine: (agentId: string, text: string, emotion?: string) => void
  select: (agentId: string | null) => void
  setFollowing: (following: boolean) => void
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
  history: {} as Record<string, HistoryEntry[]>,
  selectedId: null as string | null,
  following: false,
  interaction: {} as Record<string, Interaction>,
  thinkTick: {} as Record<string, number>,
  round: 0,
  maxRounds: 5,
  announcement: null as Announcement | null,
  report: null as EngineReport | null,
  llm: null as string | null,
  setting: null as string | null,
  placeName: null as string | null,
  issues: 0,
  planReview: null as PlanReview | null,
}

const HISTORY_LIMIT = 30

function addHistory(all: Record<string, HistoryEntry[]>, agentId: string, entry: HistoryEntry) {
  return { ...all, [agentId]: [...(all[agentId] ?? []), entry].slice(-HISTORY_LIMIT) }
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
    character: a.persona,
  }))
}

export const useSimulation = create<SimulationState>((set) => ({
  ...initial,
  speed: 1,
  setSpeed: (speed) => {
    simClock.speed = speed
    set({ speed })
  },
  begin: (scenario) => set({ ...initial, scenario, phase: 'world', status: 'Menjalankan engine...' }),
  loadRun: (run) =>
    set({
      scenario: run.profile.main_question,
      seed: run.seed,
      llm: run.llm ?? null,
      setting: run.profile.setting ?? null,
      placeName: run.profile.layout?.name ?? null,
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
      history: addHistory(s.history, agentId, { round: s.round, kind: 'sikap', text: `Sikap berubah menjadi ${stance} (skor ${score.toFixed(2)})` }),
    })),
  showLine: (agentId, text, emotion) =>
    set((s) => ({
      lastLine: { ...s.lastLine, [agentId]: { speakerId: agentId, text, emotion, at: Date.now() } },
      // Gelembung emosi saja (tanpa ucapan) sudah tercatat sebagai 'aksi' oleh sutradara.
      history: text ? addHistory(s.history, agentId, { round: s.round, kind: 'ucap', text }) : s.history,
    })),
  select: (selectedId) => set((s) => ({ selectedId, following: selectedId === s.selectedId ? s.following : false })),
  setFollowing: (following) => set({ following }),
  setInteractions: (patch) => set((s) => ({ interaction: { ...s.interaction, ...patch } })),
  clearInteraction: (personaId, id) =>
    set((s) => {
      if (s.interaction[personaId]?.id !== id) return s
      const next = { ...s.interaction }
      delete next[personaId]
      return { interaction: next }
    }),
  setRound: (round) => set({ round }),
  setStatus: (status) => set({ status }),
  note: (agentId, text) => set((s) => ({ history: addHistory(s.history, agentId, { round: s.round, kind: 'aksi', text }) })),
  addIssue: () => set((s) => ({ issues: s.issues + 1 })),
  setAnnouncement: (announcement) => set({ announcement }),
  finish: (report) => set({ report, phase: 'report' }),
  openReview: (planReview) => set({ planReview, phase: 'personas', error: '' }),
  closeReview: () => set({ planReview: null, phase: 'chat' }),
  updatePlan: (plan) => set((s) => (s.planReview ? { planReview: { ...s.planReview, plan } } : s)),
  setError: (error) => set({ error }),
  reset: () => set(initial),
}))
