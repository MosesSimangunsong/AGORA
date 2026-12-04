import { useEffect, useState, type FormEvent } from 'react'
import { useSimulation } from '../store'
import { fetchProfiles, startEngine } from '../lib/engine'
import type { DemoProfile } from '../types'

// Layar awal. Engine saat ini menerima profil skenario siap pakai (backend/examples/*.json).
// Prompt bebas "what-if" dan profil buatan AI adalah tahap berikutnya (lihat docs/HANDOFF-ENGINE.md).
export function ScenarioScreen() {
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
      <p className="subtitle">Pilih skenario, lalu tonton 50 agen sintetis berdiskusi dan berubah sikap selama 5 ronde.</p>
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
