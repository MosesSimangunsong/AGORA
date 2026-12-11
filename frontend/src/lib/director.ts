import { STANCE_FROM_ENGINE, useSimulation } from '../store'
import type { EngineEvent } from '../types'
import { crowd } from './crowd'
import { expressionForEmotion, hashUnit, PRIORITY, react, stanceReaction, type Gesture } from './expressions'
import { getNavSync, PASS_ROOM } from './navigation'
import { simClock } from './simClock'

// Sutradara: memutar event dari engine (ANNOUNCEMENT, DISCUSSION, AGENT_ACTION, STANCE_CHANGE) menjadi gerak di dunia 3D.
// Aturan produk: bicara, mendengarkan, dan perubahan sikap HANYA muncul dari event asli engine.
// Gerak jalan santai saat tidak ada event adalah dekoratif (lihat Persona.tsx).
//
// Engine mengirim seluruh run dalam hitungan detik; sutradara yang mengatur tempo tontonan:
// event diputar berurutan, sampai MAX_PARALLEL percakapan sekaligus (asal agennya tidak bentrok),
// ronde baru dimulai setelah ronde sebelumnya selesai.
// Tombol kecepatan (simClock.speed) mempercepat semua penantian ini; durasi percakapan dihitung di jam simulasi.

const MAX_PARALLEL = 8
const MEET_DISTANCE = 1.3 // jarak berdiri dua orang yang bercakap (satuan dunia)
const ANNOUNCE_SECONDS = 4
const GIVE_UP_SECONDS = 80 // percakapan yang macet lebih lama dari ini dipaksa selesai

/** Lama gestur bicara, mengikuti panjang kalimat (2 sampai 6 detik). */
export function dialogueDuration(text: string): number {
  return Math.min(6, Math.max(2, 1.5 + text.length * 0.045))
}

const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

let nextInteractionId = 1

type Point = [number, number]
const STAND_TRIES = 12
const STAND_ROOM = 2.2 // titik berdiri yang dipilih sebaiknya sejauh ini dari orang lain dan titik berdiri lain

// Titik berdiri percakapan yang sedang berjalan (per agen), supaya percakapan paralel di zona yang sama
// tidak memilih tempat yang saling bertumpuk.
const activeStands = new Map<string, Point>()

/**
 * Memilih titik berdiri di zona: semua titik harus bebas rintangan (persis titik yang dituju Persona, jadi
 * kedatangan bisa terdeteksi) dan sejauh mungkin dari orang lain serta titik berdiri percakapan lain.
 * Orang yang sudah berdiri di titik temu tidak bisa diterobos (batas jarak antar agen), jadi titik yang
 * longgar membuat percakapan cepat dimulai.
 */
function pickStands(zone: string, ids: string[], layout: (x: number, z: number) => Point[]): Point[] {
  const nav = getNavSync()!
  let best: Point[] | null = null
  let bestCost = Infinity
  for (let i = 0; i < STAND_TRIES; i++) {
    const [mx, mz] = nav.zonePoint(zone)
    const pts = layout(mx, mz)
    if (pts.some(([x, z]) => nav.isBlocked(x, z))) continue
    // lorong sempit: orang yang bercakap di sana menutup jalan orang lain
    let room = pts.some(([x, z]) => nav.room(x, z) < PASS_ROOM) ? 0 : Infinity
    let walk = 0 // jarak lurus terjauh yang harus ditempuh salah satu peserta
    for (const [x, z] of pts) {
      for (const [id, e] of crowd) {
        if (!ids.includes(id)) room = Math.min(room, Math.hypot(e.x - x, e.z - z))
        else walk = Math.max(walk, Math.hypot(e.x - x, e.z - z))
      }
      for (const [id, s] of activeStands) if (!ids.includes(id)) room = Math.min(room, Math.hypot(s[0] - x, s[1] - z))
    }
    // Utamakan titik yang longgar; di antara yang longgar, yang lebih dekat ke peserta terjauh.
    const cost = Math.max(0, STAND_ROOM - room) * 20 + walk * 0.1
    if (cost < bestCost) [best, bestCost] = [pts, cost]
  }
  if (best) return best
  // Zona sangat padat rintangan: geser tiap titik ke titik bebas terdekat.
  const [mx, mz] = nav.zonePoint(zone)
  return layout(mx, mz).map(([x, z]) => nav.nearestFree(x, z))
}

export class Director {
  private queue: EngineEvent[] = []
  private stanceByCause = new Map<string, EngineEvent[]>()
  private lastSequence = 0
  private busy = new Set<string>()
  private active = 0
  private playingRound = 0
  private barrier = false // pengumuman sedang tampil: tidak ada percakapan baru
  private streamDone = false
  private onFinish: (() => void) | null = null
  private stopped = false
  private pumping = false

  /** Event dari stream. Duplikat atau urutan mundur (sambung ulang SSE) dilewati. */
  enqueue(event: EngineEvent) {
    if (event.sequence_no <= this.lastSequence) return
    this.lastSequence = event.sequence_no
    if (event.type === 'STANCE_CHANGE') {
      // Ditahan sampai percakapan penyebab terakhirnya selesai diputar (engine agen bisa punya beberapa penyebab).
      const cause = event.cause_event_ids[event.cause_event_ids.length - 1]
      this.stanceByCause.set(cause, [...(this.stanceByCause.get(cause) ?? []), event])
      return
    }
    if (event.type === 'LLM_ERROR' || event.type === 'ACTION_REJECTED') {
      const store = useSimulation.getState()
      store.addIssue()
      const label = event.type === 'LLM_ERROR' ? 'Keputusan AI gagal' : 'Tindakan ditolak engine'
      store.note(event.actor_ids[0], `${label}: ${String(event.payload.reason ?? '')}`)
      return
    }
    if (event.type === 'DISCUSSION' || event.type === 'ANNOUNCEMENT' || event.type === 'AGENT_ACTION') this.queue.push(event)
    void this.pump()
  }

  /** Stream selesai; `callback` dipanggil setelah semua event habis diputar. */
  finish(callback: () => void) {
    this.streamDone = true
    this.onFinish = callback
    void this.pump()
  }

  stop() {
    this.stopped = true
    this.queue = []
  }

  private async pump() {
    if (this.pumping) return
    this.pumping = true
    try {
      while (!this.stopped) {
        this.startReady()
        if (this.queue.length === 0 && this.active === 0) {
          if (this.streamDone) {
            this.onFinish?.()
            this.onFinish = null
          }
          break // diam; dibangunkan lagi oleh enqueue atau finish
        }
        await sleep(Math.max(20, 100 / simClock.speed))
      }
    } finally {
      this.pumping = false
    }
  }

  private startReady() {
    if (this.barrier) return
    const store = useSimulation.getState()
    const reserved = new Set<string>() // agen dari event yang menunggu: event setelahnya yang memakai agen sama ikut menunggu
    for (let i = 0; i < this.queue.length && this.active < MAX_PARALLEL; ) {
      const event = this.queue[i]
      if (event.round > this.playingRound) {
        if (this.active > 0) break // ronde baru menunggu ronde ini selesai
        this.playingRound = event.round
        store.setRound(event.round)
      }
      if (event.type === 'ANNOUNCEMENT') {
        if (this.active > 0) break
        this.queue.splice(i, 1)
        this.active++
        this.barrier = true
        void this.runAnnouncement(event)
        return
      }
      const ids = [...event.actor_ids, ...event.target_ids]
      if (ids.some((id) => this.busy.has(id) || reserved.has(id))) {
        ids.forEach((id) => reserved.add(id))
        i++
        continue
      }
      this.queue.splice(i, 1)
      ids.forEach((id) => this.busy.add(id))
      this.active++
      void this.runDiscussion(event)
    }
  }

  private async runAnnouncement(event: EngineEvent) {
    const store = useSimulation.getState()
    store.setAnnouncement({ text: String(event.payload.text ?? ''), zone: event.zone_id, at: Date.now() })
    this.reactToAnnouncement(event)
    await sleep((ANNOUNCE_SECONDS * 1000) / simClock.speed)
    if (!this.stopped) useSimulation.getState().setAnnouncement(null)
    this.active--
    this.barrier = false
  }

  private async runDiscussion(event: EngineEvent) {
    const store = useSimulation.getState()
    const speaker = event.actor_ids[0]
    const listener = event.target_ids[0]
    const text = String(event.payload.dialogue ?? '')
    const emotion = event.payload.emotion ? String(event.payload.emotion) : undefined
    if (event.type === 'AGENT_ACTION') {
      const p = event.payload as { action?: string; reason_summary?: string }
      const who = store.personas.find((x) => x.id === listener)?.name
      const what = { idle: 'Diam', leave: 'Pergi dari percakapan', approach: `Mendekati ${who}` }[p.action ?? ''] ?? p.action
      store.note(speaker, `${what} (${emotion ?? '-'})${p.reason_summary ? `: ${p.reason_summary}` : ''}`)
      // MS-1: emosi tindakan diperagakan di wajah (bukan teks di gelembung).
      if (emotion) react(speaker, { expression: expressionForEmotion(emotion), hold: 3, priority: PRIORITY.conversation, source: `action:${p.action ?? '?'}` })
    }
    if (!listener) {
      const nav = getNavSync()
      if (event.payload.action === 'leave' && nav) {
        // Pergi: berjalan sendiri ke zona baru yang dipilih engine.
        const id = nextInteractionId++
        const [stand] = pickStands(event.zone_id ?? 'center', [speaker], (mx, mz) => [[mx, mz]])
        activeStands.set(speaker, stand)
        store.setInteractions({ [speaker]: { id, role: 'listen', partnerId: null, stand, duration: 1 } })
        await this.untilDone([speaker], id, 1)
        activeStands.delete(speaker)
      }
      // Diam: tidak ada yang perlu diperagakan; jalan santai tetap berjalan.
      this.busy.delete(speaker)
      this.active--
      return
    }
    const bystanders = (event.payload.overheard_by as string[] | undefined) ?? []
    const speakerName = store.personas.find((x) => x.id === speaker)?.name ?? speaker
    for (const id of bystanders) store.note(id, `Ikut mendengar ${speakerName}: ${text}`)
    const duration = text ? dialogueDuration(text) : 2
    const id = nextInteractionId++

    // Titik temu di zona kejadian; keduanya berjalan ke sana dan berdiri berhadapan.
    let speakerStand: [number, number] | null = null
    let listenerStand: [number, number] | null = null
    const nav = getNavSync()
    const a = crowd.get(speaker)
    const b = crowd.get(listener)
    if (nav && a && b) {
      let ux = a.x - b.x
      let uz = a.z - b.z
      const len = Math.hypot(ux, uz)
      if (len < 0.01) [ux, uz] = [1, 0]
      else [ux, uz] = [ux / len, uz / len]
      const half = MEET_DISTANCE / 2
      const pair = pickStands(event.zone_id ?? 'center', [speaker, listener], (mx, mz) => [
        [mx + ux * half, mz + uz * half],
        [mx - ux * half, mz - uz * half],
      ])
      ;[speakerStand, listenerStand] = pair
    }
    if (speakerStand && listenerStand) {
      activeStands.set(speaker, speakerStand)
      activeStands.set(listener, listenerStand)
    }
    store.setInteractions({
      [speaker]: {
        id,
        role: text ? 'speak' : 'listen',
        partnerId: listener,
        stand: speakerStand,
        duration,
        text,
        emotion,
        expressedStance: event.payload.expressed_stance ? String(event.payload.expressed_stance) : undefined,
      },
      [listener]: { id, role: 'listen', partnerId: speaker, stand: listenerStand, duration },
    })

    await this.untilDone([speaker, listener], id, duration)
    activeStands.delete(speaker)
    activeStands.delete(listener)

    if (!this.stopped) {
      // Perubahan sikap akibat percakapan ini baru terlihat setelah percakapannya selesai.
      for (const change of this.stanceByCause.get(event.event_id) ?? []) {
        for (const [agentId, patch] of Object.entries(change.state_patch)) {
          useSimulation.getState().setStance(agentId, STANCE_FROM_ENGINE[patch.label_after] ?? 'netral', patch.stance_after)
          // MS-1: tubuh dan wajah memperlihatkan perubahan sikap (jempol, ragu, berpikir, mengangguk).
          const reaction = stanceReaction(patch)
          if (reaction) react(agentId, reaction)
        }
      }
    }
    this.stanceByCause.delete(event.event_id)
    ;[speaker, listener].forEach((agentId) => this.busy.delete(agentId))
    this.active--
  }

  /**
   * MS-1: orang yang sedang berdiri (tidak bercakap) bereaksi pada pengumuman: kaget, berpikir, atau mengangguk.
   * Siapa melakukan apa ditentukan stabil per orang dan per pengumuman; mulainya berselang 0-0,9 detik supaya
   * kerumunan tidak bergerak serempak.
   */
  private reactToAnnouncement(event: EngineEvent) {
    const store = useSimulation.getState()
    for (const [id, entry] of crowd) {
      if (this.busy.has(id) || entry.speed > 0.3 || store.interaction[id]) continue
      if (event.zone_id && store.personas.find((p) => p.id === id)?.zone !== event.zone_id && hashUnit(id + 'zona') < 0.5) continue
      const u = hashUnit(id + event.event_id)
      const gesture: Gesture = u < 0.3 ? 'surprised' : u < 0.65 ? 'think' : 'nod'
      const expression = gesture === 'surprised' ? 'surprised' : gesture === 'think' ? 'thinking' : 'engaged'
      setTimeout(
        () => react(id, { gesture, expression, priority: PRIORITY.reaction, source: 'announcement' }),
        (hashUnit(id + 'jeda' + event.event_id) * 900) / simClock.speed,
      )
    }
  }

  /** Menunggu sampai kedua orang selesai bercakap (Persona menghapus interaksinya), dengan batas waktu. */
  private untilDone(agentIds: string[], id: number, duration: number): Promise<void> {
    const gone = () => agentIds.every((a) => useSimulation.getState().interaction[a]?.id !== id)
    return new Promise((resolve) => {
      if (gone()) return resolve()
      const timeout = setTimeout(() => {
        // Macet (misalnya tak bisa mencapai titik temu): paksa selesai agar tontonan tidak berhenti.
        agentIds.forEach((a) => useSimulation.getState().clearInteraction(a, id))
        done()
      }, ((GIVE_UP_SECONDS + duration) * 1000) / simClock.speed)
      const unsubscribe = useSimulation.subscribe(() => {
        if (gone() || this.stopped) done()
      })
      function done() {
        clearTimeout(timeout)
        unsubscribe()
        resolve()
      }
    })
  }
}
