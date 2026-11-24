import { useSimulation } from '../store'
import { crowd } from './crowd'
import { getNavSync } from './navigation'

// Sutradara: menerjemahkan kejadian dari backend menjadi perintah gerak.
// Aturan produk: bicara dan mendengarkan HANYA muncul dari event asli (pesan 'chat').
// Gerak jalan santai saat tidak ada event adalah dekoratif dan tidak pernah memunculkan gelembung.

const MEET_DISTANCE = 1.3 // jarak berdiri dua orang yang bercakap (satuan dunia)

/** Lama gestur bicara, mengikuti panjang kalimat (2 sampai 6 detik). */
export function dialogueDuration(text: string): number {
  return Math.min(6, Math.max(2, 1.5 + text.length * 0.045))
}

let nextInteractionId = 1

/**
 * Satu kalimat dari `speakerId`. Lawan bicara = orang yang bicara tepat sebelumnya (urutan asli
 * di log). Keduanya berjalan ke titik tengah, saling berhadapan, lalu yang satu bicara dan
 * yang lain mendengarkan.
 */
export function handleChat(speakerId: string, text: string) {
  const state = useSimulation.getState()
  const duration = dialogueDuration(text)
  const partnerId = state.lastSpeakerId && state.lastSpeakerId !== speakerId ? state.lastSpeakerId : null
  const me = crowd.get(speakerId)
  const other = partnerId ? crowd.get(partnerId) : undefined
  const id = nextInteractionId++

  if (!me || !partnerId || !other) {
    // Tanpa lawan bicara (kalimat pertama): bicara di tempat.
    state.setInteractions({ [speakerId]: { id, role: 'speak', partnerId: null, stand: null, duration } })
    useSimulation.setState({ lastSpeakerId: speakerId })
    return
  }

  const nav = getNavSync()
  let mx = (me.x + other.x) / 2
  let mz = (me.z + other.z) / 2
  if (nav) [mx, mz] = nav.nearestFree(mx, mz)
  let ux = me.x - other.x
  let uz = me.z - other.z
  const len = Math.hypot(ux, uz)
  if (len < 0.01) [ux, uz] = [1, 0]
  else [ux, uz] = [ux / len, uz / len]
  const half = MEET_DISTANCE / 2
  const speakerStand: [number, number] = [mx + ux * half, mz + uz * half]
  const listenerStand: [number, number] = [mx - ux * half, mz - uz * half]

  state.setInteractions({
    [speakerId]: { id, role: 'speak', partnerId, stand: speakerStand, duration },
    [partnerId]: { id, role: 'listen', partnerId: speakerId, stand: listenerStand, duration },
  })
  useSimulation.setState({ lastSpeakerId: speakerId })
}
