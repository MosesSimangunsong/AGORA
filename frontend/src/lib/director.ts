import { STANCE_FROM_ENGINE, useSimulation } from '../store'
import type { EngineEvent } from '../types'
import { crowd } from './crowd'
import { getNavSync } from './navigation'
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
      if (emotion) store.showLine(speaker, '', emotion)
    }
    if (!listener) {
      const nav = getNavSync()
      if (event.payload.action === 'leave' && nav) {
        // Pergi: berjalan sendiri ke zona baru yang dipilih engine.
        const id = nextInteractionId++
        store.setInteractions({ [speaker]: { id, role: 'listen', partnerId: null, stand: nav.zonePoint(event.zone_id ?? 'center'), duration: 1 } })
        await this.untilDone([speaker], id, 1)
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
      const [mx, mz] = nav.zonePoint(event.zone_id ?? 'center')
      let ux = a.x - b.x
      let uz = a.z - b.z
      const len = Math.hypot(ux, uz)
      if (len < 0.01) [ux, uz] = [1, 0]
      else [ux, uz] = [ux / len, uz / len]
      const half = MEET_DISTANCE / 2
      speakerStand = [mx + ux * half, mz + uz * half]
      listenerStand = [mx - ux * half, mz - uz * half]
    }
    store.setInteractions({
      [speaker]: { id, role: text ? 'speak' : 'listen', partnerId: listener, stand: speakerStand, duration, text, emotion },
      [listener]: { id, role: 'listen', partnerId: speaker, stand: listenerStand, duration },
    })

    await this.untilDone([speaker, listener], id, duration)

    if (!this.stopped) {
      // Perubahan sikap akibat percakapan ini baru terlihat setelah percakapannya selesai.
      for (const change of this.stanceByCause.get(event.event_id) ?? []) {
        for (const [agentId, patch] of Object.entries(change.state_patch)) {
          useSimulation.getState().setStance(agentId, STANCE_FROM_ENGINE[patch.label_after] ?? 'netral', patch.stance_after)
        }
      }
    }
    this.stanceByCause.delete(event.event_id)
    ;[speaker, listener].forEach((agentId) => this.busy.delete(agentId))
    this.active--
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
