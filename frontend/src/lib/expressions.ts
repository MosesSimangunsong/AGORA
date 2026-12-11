// MS-1: ekspresi wajah dan gestur tubuh karakter 3D.
//
// Ekspresi dimainkan oleh shape key wajah di model (BrowUp, Smile, JawOpen, dst.) dan gestur oleh klip G_* di GLB,
// keduanya dibuat di Blender (assets/blender/character-rig/expressive.py dan gestures.py). TIDAK ADA emoji, ikon,
// atau teks emosi: perasaan karakter hanya terbaca dari wajah dan tubuhnya.
//
// Alur: pemicu yang bermakna (event engine, pertemuan, pilihan pengguna) memanggil react(agentId, ...).
// CharacterModel mengambil permintaan itu tiap frame, memutar gesturnya sekali (dengan antisipasi, aksi, tahan,
// pemulihan, lalu kembali ke diam) dan menyelaraskan wajah dengan fase gestur dari metadata klip.

export type Expression =
  | 'neutral'
  | 'surprised'
  | 'happy'
  | 'sad'
  | 'confused'
  | 'approval'
  | 'thinking'
  | 'engaged'
  | 'neutral_focus'

export type Gesture =
  | 'surprised'
  | 'thumbs_up'
  | 'wave'
  | 'nod'
  | 'point'
  | 'think'
  | 'confused'
  | 'scratch'
  | 'clap'
  | 'fist_pump'
  | 'sad'
  | 'explain'

/** Nama klip di GLB untuk tiap gestur. */
export const GESTURE_CLIP: Record<Gesture, string> = {
  surprised: 'G_Surprised',
  thumbs_up: 'G_ThumbsUp',
  wave: 'G_Wave',
  nod: 'G_Nod',
  point: 'G_Point',
  think: 'G_Think',
  confused: 'G_Confused',
  scratch: 'G_Scratch',
  clap: 'G_Clap',
  fist_pump: 'G_FistPump',
  sad: 'G_Sad',
  explain: 'G_Explain',
}

export const GESTURES = Object.keys(GESTURE_CLIP) as Gesture[]
export const EXPRESSIONS: Expression[] = ['neutral', 'surprised', 'happy', 'sad', 'confused', 'approval', 'thinking', 'engaged', 'neutral_focus']

/** Prioritas bawaan: gestur baru menyela gestur yang sedang main bila prioritasnya sama atau lebih tinggi. */
export const PRIORITY = { ambient: 1, conversation: 2, reaction: 3, user: 4 } as const

export interface ReactionRequest {
  gesture?: Gesture
  /** Ekspresi wajah. Tanpa ini, wajah mengikuti ekspresi bawaan gesturnya (metadata klip). */
  expression?: Expression
  /** Lama ekspresi ditahan (detik simulasi) bila tanpa gestur, atau lebih lama dari gesturnya. */
  hold?: number
  /** Kekuatan ekspresi 0..1 (bawaan 1). */
  intensity?: number
  priority?: number
  /** Asal pemicu, untuk audit QA (mis. "discussion:speaker", "stance:setuju", "user:select"). */
  source: string
  /** Titik dunia [x, z] yang dituju (menunjuk, menyapa): badan berputar menghadapnya selama gestur. */
  target?: [number, number]
}

export interface Reaction extends ReactionRequest {
  id: number
  at: number // performance.now() saat diminta
}

const pending = new Map<string, Reaction>()
// Arah hadap yang diminta reaksi (dibaca Persona saat memutar badan), sampai waktu `until` (performance.now()).
const facing = new Map<string, { x: number; z: number; until: number }>()

/** Titik yang harus dihadapi orang ini karena reaksinya (null bila tidak ada). */
export function reactionFacing(agentId: string): [number, number] | null {
  const f = facing.get(agentId)
  if (!f) return null
  if (performance.now() > f.until) {
    facing.delete(agentId)
    return null
  }
  return [f.x, f.z]
}
let nextId = 1

/** Jejak pemicu terakhir (dibaca tes e2e dan panel lab lewat window.__agora). */
export const reactionLog: { agentId: string; gesture?: Gesture; expression?: Expression; source: string; at: number }[] = []

/** Meminta karakter bereaksi. Permintaan yang belum diambil hanya diganti oleh yang prioritasnya tidak lebih rendah. */
export function react(agentId: string, request: ReactionRequest): void {
  const next: Reaction = { priority: PRIORITY.conversation, intensity: 1, ...request, id: nextId++, at: performance.now() }
  const waiting = pending.get(agentId)
  if (waiting && (waiting.priority ?? 0) > (next.priority ?? 0)) return
  pending.set(agentId, next)
  if (next.target) facing.set(agentId, { x: next.target[0], z: next.target[1], until: next.at + 4000 })
  reactionLog.push({ agentId, gesture: next.gesture, expression: next.expression, source: next.source, at: next.at })
  if (reactionLog.length > 300) reactionLog.splice(0, reactionLog.length - 300)
}

/** Diambil CharacterModel sekali per frame. */
export function takeReaction(agentId: string): Reaction | undefined {
  const r = pending.get(agentId)
  if (r) pending.delete(agentId)
  return r
}

/** Metadata gestur dari GLB (detik nyata pada kecepatan 1x): kapan wajah mulai, penuh, mulai lepas, dan selesai. */
export interface GestureMeta {
  face?: Expression
  attack: number
  full: number
  release: number
  end: number
  duration: number
  intensity?: number
  hand?: 'L' | 'R'
}

const smooth = (a: number, b: number, x: number) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)))
  return t * t * (3 - 2 * t)
}

/** Bobot wajah 0..1 sepanjang gestur: naik (attack->full), tahan, turun (release->end). Sama dengan gesture_lab.py. */
export function faceEnvelope(t: number, m: GestureMeta): number {
  return smooth(m.attack, m.full, t) * (1 - smooth(m.release, m.end, t))
}

// Kata emosi dari engine agen (satu kata bebas, bahasa Indonesia) -> ekspresi wajah. Urutan penting: yang lebih
// khusus di atas. Kata yang tidak dikenali menghasilkan ekspresi "menyimak" yang netral.
const EMOTION_WORDS: [RegExp, Expression][] = [
  [/kaget|terkejut|heran|takjub|kagum|syok|tak ?percaya/, 'surprised'],
  [/sedih|kecewa|putus ?asa|murung|pesimis|khawatir|cemas|takut|resah|gelisah|prihatin|lelah/, 'sad'],
  [/bingung|ragu|skeptis|curiga|tidak ?yakin|bimbang/, 'confused'],
  [/senang|gembira|bahagia|antusias|semangat|bangga|ceria|riang|optimis|lega|puas|girang/, 'happy'],
  [/setuju|yakin|mantap|percaya|hangat|ramah|terima ?kasih|simpati|empati/, 'approval'],
  [/penasaran|tertarik|ingin ?tahu|berpikir|merenung|menimbang|fokus|serius/, 'thinking'],
  [/marah|kesal|jengkel|tegas|frustrasi|tersinggung/, 'neutral_focus'],
  [/tenang|netral|santai|datar|biasa/, 'engaged'],
]

export function expressionForEmotion(word: string | undefined): Expression {
  const w = (word ?? '').toLowerCase()
  for (const [re, e] of EMOTION_WORDS) if (re.test(w)) return e
  return 'engaged'
}

/** Gestur pembicara yang cocok dengan emosinya (bukan acak: ditentukan emosi dan sikap yang diungkapkan). */
export function speakerGesture(expression: Expression, expressedStance: string | undefined, emotion: string | undefined): Gesture {
  const w = (emotion ?? '').toLowerCase()
  if (expression === 'surprised') return 'surprised'
  if (expression === 'sad') return 'sad'
  if (expression === 'confused') return 'confused'
  if (expression === 'happy') return /bangga|semangat|antusias|girang/.test(w) ? 'fist_pump' : 'explain'
  if (/marah|kesal|tegas|jengkel/.test(w) || expressedStance === 'oppose') return 'point'
  return 'explain'
}

/**
 * Reaksi pendengar setelah percakapan mengubah sikapnya (event STANCE_CHANGE). Ditentukan arah dan besar perubahan:
 * berpindah ke setuju = jempol; ke menolak = mengangkat bahu ragu; kembali ke netral = berpikir; label tetap tetapi
 * bergeser cukup jauh = mengangguk ("poin diterima"); perubahan kecil = tanpa gestur (cukup klip berpikir bawaan).
 */
export function stanceReaction(p: { stance_before: number; stance_after: number; label_before: string; label_after: string }): ReactionRequest | null {
  const delta = p.stance_after - p.stance_before
  if (p.label_after !== p.label_before) {
    if (p.label_after === 'support') return { gesture: 'thumbs_up', expression: 'approval', priority: PRIORITY.reaction, source: 'stance:support' }
    if (p.label_after === 'oppose') return { gesture: 'confused', expression: 'confused', priority: PRIORITY.reaction, source: 'stance:oppose' }
    return { gesture: 'think', expression: 'thinking', priority: PRIORITY.reaction, source: 'stance:neutral' }
  }
  if (Math.abs(delta) >= 0.12) return { gesture: 'nod', expression: delta > 0 ? 'approval' : 'thinking', priority: PRIORITY.reaction, source: 'stance:shift' }
  return null
}

/** Nilai stabil 0..1 dari teks (variasi antar karakter yang tetap sama di setiap putaran). */
export function hashUnit(text: string): number {
  let h = 2166136261
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619)
  return ((h >>> 0) % 10000) / 10000
}
