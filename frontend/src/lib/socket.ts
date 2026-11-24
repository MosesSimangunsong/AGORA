import { useSimulation } from '../store'
import type { ServerMessage } from '../types'
import { handleChat } from './director'

// Membuka koneksi ke backend dan meneruskan setiap pesan ke store.
export function runSimulation(scenario: string) {
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
  const ws = new WebSocket(`${protocol}://${location.host}/ws/simulation`)

  ws.onopen = () => ws.send(JSON.stringify({ type: 'start', scenario }))

  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data) as ServerMessage
    const set = useSimulation.setState
    switch (msg.type) {
      case 'status':
        set({ status: msg.text })
        break
      case 'personas':
        set({ personas: msg.personas })
        break
      case 'round':
        set({ round: msg.round, maxRounds: msg.maxRounds })
        break
      case 'chat':
        set((s) => ({
          lastLine: {
            ...s.lastLine,
            [msg.speakerId]: { speakerId: msg.speakerId, text: msg.text, stance: msg.stance, at: Date.now() },
          },
        }))
        handleChat(msg.speakerId, msg.text)
        break
      case 'done':
        set({ summary: msg.summary, phase: 'report' })
        ws.close()
        break
      case 'error':
        set({ error: msg.text })
        break
    }
  }

  ws.onerror = () =>
    useSimulation.setState({ error: 'Tidak bisa terhubung ke backend. Pastikan backend sudah berjalan.' })
}
