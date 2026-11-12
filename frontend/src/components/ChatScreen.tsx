import { useState, type FormEvent } from 'react'
import { useSimulation } from '../store'
import { runSimulation } from '../lib/socket'

export function ChatScreen() {
  const [text, setText] = useState('')
  const start = useSimulation((s) => s.start)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const scenario = text.trim()
    if (!scenario) return // US-01: skenario kosong tidak bisa dikirim
    start(scenario)
    runSimulation(scenario)
  }

  return (
    <div className="chat-screen">
      <h1>AGORA</h1>
      <p className="subtitle">Ketik sebuah skenario "bagaimana jika", lalu lihat masyarakatnya bereaksi.</p>
      <form onSubmit={submit} className="chat-form">
        <input
          autoFocus
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Bagaimana jika kampus terbakar?"
        />
        <button type="submit" disabled={!text.trim()}>
          Kirim
        </button>
      </form>
    </div>
  )
}
