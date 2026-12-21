export type Stance = 'setuju' | 'menolak' | 'netral'

export interface Persona {
  id: string
  name: string
  role: string
  zone: string // zona awal dari engine; posisi tepatnya ditentukan oleh map
  appearance: string
  model: number | null // nomor model karakter (/models/person<N>.glb), hasil casting
  character?: AgentPersona // persona dari engine agen; kosong untuk profil tanpa persona
}

export interface ChatLine {
  speakerId: string
  text: string
  emotion?: string // engine agen: emosi yang dinyatakan agen saat bertindak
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
  persona?: AgentPersona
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
  llm?: string // engine agen: 'gemini', 'openai', atau 'mock' (jawaban tiruan)
  seed: number
  profile: { main_question: string; announcement?: string; setting?: string; layout?: { name: string } }
  agents: EngineAgent[]
}

/** Scene plan dari /api/agents/plan: profil skenario + tempat yang dipilih AI. */
// Denah map prosedural (backend/app/world.py validate_layout). Hasil scan foto bisa diedit sebelum dipakai.
export type ZoneId = 'center' | 'north' | 'south' | 'east' | 'west'
export interface LayoutZone {
  label: string
  kind: string
  amount?: 'few' | 'some' | 'many'
  seen?: string
}
/** Benda denah bebas dari foto: x 0 = kiri .. 1 = kanan, z 0 = belakang .. 1 = depan (dekat kamera). */
export interface RoomObject {
  type: string
  x: number
  z: number
  facing: 'down' | 'up' | 'left' | 'right'
}
export interface Layout {
  name: string
  environment: 'outdoor' | 'indoor'
  ground: string
  landmark: string
  palette?: { ground?: string; wall?: string; accent?: string }
  wall_items?: string[]
  walls?: string
  objects?: RoomObject[]
  size_m?: [number, number]
  zones: Record<ZoneId, LayoutZone>
}
export interface LayoutOptions {
  environments: ('outdoor' | 'indoor')[]
  kinds: Record<'outdoor' | 'indoor', Record<string, string>>
  grounds: Record<'outdoor' | 'indoor', string[]>
  landmarks: Record<string, string>
  amounts: string[]
  wall_items: Record<string, string>
  objects: Record<string, string>
  facings: RoomObject['facing'][]
  walls: Record<string, string>
}
/** Tempat di pustaka (backend/app/places.py). `world_seed` null: susunan benda dibuat baru saat dipakai. */
export interface SavedPlace {
  id: number
  created_at: number
  name: string
  layout: Layout
  world_seed: number | null
  source: 'ai' | 'scan'
  population?: number | null // jumlah agen saat disimpan: susunannya sama persis bila dipakai dengan jumlah ini
}
export interface ScanResult {
  summary: string
  population?: number // perkiraan jumlah orang yang wajar di tempat pada foto (10-50)
  layout: Layout
  corrections: string[]
  options: LayoutOptions
}

export type TraitLevel = 'low' | 'medium' | 'high'

/** Persona satu agen (backend/app/personas.py). `engine` dihitung backend dari level sifat, bukan ditulis AI. */
export interface AgentPersona {
  role_id: string
  name: string
  age: number
  background: string
  traits: string[]
  speech: string
  worry: string
  stubbornness: TraitLevel
  influence: TraitLevel
  activity: TraitLevel
  leaning: string
  from_prompt: boolean
  prompt_note: string
  from_library?: boolean
  engine: {
    stubbornness: number
    trust_factor: number
    talk_weight: number
    role_impact: number
    leaning: number
    impact: number
    initial_score: number
  }
}

/** Karakter di pustaka (backend/app/library.py): watak tanpa peran dan tanpa angka engine. */
export interface LibraryCharacter {
  id: number
  created_at: number
  source_role: string
  name: string
  age: number
  background: string
  traits: string[]
  speech: string
  worry: string
  stubbornness: TraitLevel
  influence: TraitLevel
  activity: TraitLevel
  leaning: string
}

export interface PlanRole {
  role_id: string
  label: string
  count: number
  impact: number
}

export interface AgentPlan {
  plan_id: string
  population?: number
  prompt: string
  setting: string | null
  place: string | null
  profile: { main_question: string; roles: PlanRole[]; personas?: AgentPersona[] }
  profile_corrections: string[]
  project_id?: number | null
  carried?: boolean // orang dan tempat dipakai lagi dari skenario sebelumnya di proyek ini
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
  turning_points: {
    dialogue?: string
    round: number
    speaker_id: string
    agent_id: string
    stance_before: number
    stance_after: number
    addressed_id?: string // engine agen: orang yang diajak bicara
    channel?: 'direct' | 'overheard'
  }[]
  final_variance?: number // engine agen
  llm_error_count?: number
  narrative?: string // penjelasan LLM dari angka engine
  narrative_error?: string
  average_by_round?: number[] // engine agen: rata-rata opini (-1..1) ronde 0..N
  opinion_changes?: OpinionChange[]
  group_switches?: number
  action_counts?: Record<'speak' | 'replies' | 'approach' | 'leave' | 'idle' | 'rejected' | 'errors', number>
  history_id?: number // id run di SQLite (/api/agents/runs/{id})
  audit?: RunAudit
  narrative_unsupported_numbers?: string[] // angka di penjelasan AI yang tidak ada di data engine
}

/** Pemeriksaan kewajaran run engine agen, dihitung dari event log. */
export interface RunAudit {
  decisions: number
  reach: number // bagian agen yang pernah menerima pesan (0..1)
  direct_listeners: number
  first_option_rate: number | null // seberapa sering AI memilih orang teratas di daftar
  first_option_expected: number | null // nilai wajar bila memilih acak
  top_pair_share: number
  idle_rate: number
  invalid_rate: number
  stance_mismatch_rate: number // ucapan berbeda dengan sikap internal (bukan kesalahan)
  warnings: string[]
}

export interface OpinionChange {
  agent_id: string
  name: string
  role: string
  before: number
  after: number
  label_before: string
  label_after: string
}

export interface DemoProfile {
  id: string
  main_question: string
}
