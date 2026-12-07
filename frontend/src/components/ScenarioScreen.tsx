import { useState, type FormEvent } from 'react'
import { useSimulation } from '../store'
import { startAgents } from '../lib/engine'

// Layar awal. Prompt -> engine agen (LLM menyusun skenario, agen memutuskan sendiri); saat ini terbatas larangan motor.
const DEFAULT_PROMPT = 'Bagaimana jika sepeda motor dilarang masuk area kampus mulai semester depan?'

export function ScenarioScreen() {
  const [prompt, setPrompt] = useState(DEFAULT_PROMPT)
  const [promptError, setPromptError] = useState('')

  const submitPrompt = (e: FormEvent) => {
    e.preventDefault()
    const text = prompt.trim()
    if (text.length < 5 || text.length > 500) {
      setPromptError('Tulis skenario antara 5 dan 500 karakter.')
      return
    }
    useSimulation.getState().begin(text)
    startAgents(text)
  }

  return (
    <div className="chat-screen">
      <h1>AGORA</h1>
      <p className="subtitle">Tulis skenario, lalu tonton 50 agen sintetis memutuskan sendiri, berdiskusi, dan berubah sikap selama 5 ronde.</p>
      <form onSubmit={submitPrompt} className="chat-form">
        <input
          aria-label="Skenario dalam bahasa biasa"
          aria-invalid={!!promptError}
          aria-describedby="prompt-help"
          value={prompt}
          maxLength={500}
          onChange={(e) => {
            setPrompt(e.target.value)
            setPromptError('')
          }}
        />
        <button type="submit">Buat skenario</button>
      </form>
      <p id="prompt-help" className={promptError ? 'error' : 'note'}>
        {promptError || 'Saat ini hanya skenario larangan atau pembatasan motor di kampus.'}
      </p>
      <p className="note">Hasil adalah eksplorasi masyarakat sintetis, bukan prediksi perilaku nyata.</p>
    </div>
  )
}
