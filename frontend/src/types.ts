export type Stance = 'setuju' | 'menolak' | 'netral'

export interface Persona {
  id: string
  name: string
  role: string
  position: [number, number] // posisi x, z di map
}

export interface ChatLine {
  speakerId: string
  text: string
  stance: Stance
  at: number
}

// Pesan yang dikirim backend lewat WebSocket
export type ServerMessage =
  | { type: 'status'; text: string }
  | { type: 'personas'; personas: Persona[] }
  | { type: 'chat'; speakerId: string; text: string; stance: Stance }
  | { type: 'round'; round: number; maxRounds: number }
  | { type: 'done'; summary: string }
  | { type: 'error'; text: string }
