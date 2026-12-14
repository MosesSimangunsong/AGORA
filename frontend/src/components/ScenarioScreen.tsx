import { useEffect, useState, type FormEvent } from 'react'
import { useSimulation } from '../store'
import { fetchProfiles, startAgents, startEngine } from '../lib/engine'
import type { DemoProfile } from '../types'

// Layar awal. Prompt -> engine agen (LLM menyusun skenario dan memilih tempat dari katalog map, agen memutuskan sendiri).
// Profil siap pakai (backend/examples/*.json) tetap bisa dijalankan dengan engine aturan.
const DEFAULT_PROMPT = 'Bagaimana jika sepeda motor dilarang masuk area kampus mulai semester depan?'

export function ScenarioScreen() {
  const [prompt, setPrompt] = useState(DEFAULT_PROMPT)
  const [promptError, setPromptError] = useState('')
  const [profiles, setProfiles] = useState<DemoProfile[]>([])
  const [selected, setSelected] = useState('')
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    fetchProfiles()
      .then((list) => {
        setProfiles(list)
        setSelected(list[0]?.id ?? '')
      })
      .catch((e: Error) => setLoadError(`${e.message}. Pastikan backend berjalan (npm run dev).`))
  }, [])

  const submitPrompt = (e: FormEvent) => {
    e.preventDefault()
    const text = prompt.trim()
    if (text.length < 5 || text.length > 500) {
      setPromptError('Tulis skenario antara 5 dan 500 karakter.')
      return
    }
    useSimulation.getState().begin(text)
    void startAgents(text)
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const profile = profiles.find((p) => p.id === selected)
    if (!profile) return
    useSimulation.getState().begin(profile.main_question)
    startEngine(profile.id)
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
        {promptError || 'Tulis kebijakan atau kejadian apa saja. AI memakai map desa, kantor, sekolah, atau pusat kota bila cocok; kalau tidak, AI menulis denah dan map dibangun otomatis.'}
      </p>
      <p className="note">Atau jalankan skenario siap pakai dengan engine aturan:</p>
      <form onSubmit={submit} className="chat-form">
        <select aria-label="Skenario" value={selected} onChange={(e) => setSelected(e.target.value)} disabled={profiles.length === 0}>
          {profiles.map((p) => (
            <option key={p.id} value={p.id}>
              {p.main_question}
            </option>
          ))}
        </select>
        <button type="submit" disabled={!selected}>
          Jalankan
        </button>
      </form>
      {loadError && <p className="error">{loadError}</p>}
      <p className="note">Hasil adalah eksplorasi masyarakat sintetis, bukan prediksi perilaku nyata.</p>
    </div>
  )
}
