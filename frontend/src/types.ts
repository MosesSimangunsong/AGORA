export type Stance = 'setuju' | 'menolak' | 'netral'

export interface Persona {
  id: string
  name: string
  role: string
  zone: string // zona awal dari engine; posisi tepatnya ditentukan oleh map
  appearance: string
  model: number | null // nomor model karakter (/models/person<N>.glb), hasil casting
}

export interface ChatLine {
  speakerId: string
  text: string
  at: number
}

// ---- Kontrak event dari engine (docs/AGORA-3D-MVP/docs/09-API-EVENT-CONTRACTS.md)

export interface EngineAgent {
  agent_id: string
  display_name: string
  role_label: string
  appearance: string
  zone_id: string
  stance_score: number
  stance_label: 'support' | 'neutral' | 'oppose'
}

export interface StancePatch {
  stance_before: number
  stance_after: number
  label_before: string
  label_after: string
}

export interface EngineEvent {
  event_id: string
  sequence_no: number
  round: number
  type: 'ANNOUNCEMENT' | 'DISCUSSION' | 'STANCE_CHANGE' | 'LLM_FALLBACK' | string
  actor_ids: string[]
  target_ids: string[]
  zone_id: string | null
  cause_event_ids: string[]
  payload: { text?: string; dialogue?: string; [key: string]: unknown }
  state_patch: Record<string, StancePatch>
}

export interface EngineRun {
  mode: string
  llm?: string // engine agen: 'gemini' atau 'mock' (jawaban tiruan)
  seed: number
  profile: { main_question: string; announcement?: string }
  agents: EngineAgent[]
}

export interface Distribution {
  support: number
  neutral: number
  oppose: number
}

export interface EngineReport {
  main_question: string
  seed: number
  initial_distribution: Distribution
  final_distribution: Distribution
  final_percentages: Distribution
  turning_points: { dialogue?: string; round: number }[]
  final_variance?: number // engine agen
  llm_error_count?: number
  narrative?: string // penjelasan LLM dari angka engine
  narrative_error?: string
}

export interface DemoProfile {
  id: string
  main_question: string
}
