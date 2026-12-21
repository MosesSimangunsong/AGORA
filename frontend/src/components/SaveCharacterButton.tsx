import { useState } from 'react'
import { saveRunCharacter } from '../lib/library'

/** Simpan watak satu orang dari skenario yang sudah dijalankan ke pustaka karakter (tanpa membuat persona baru). */
export function SaveCharacterButton({ runId, name }: { runId: number; name: string }) {
  const [state, setState] = useState<'idle' | 'saving' | 'saved'>('idle')
  const [error, setError] = useState('')

  const save = () => {
    setState('saving')
    setError('')
    saveRunCharacter(runId, name)
      .then(() => setState('saved'))
      .catch((err: Error) => {
        setState('idle')
        setError(err.message)
      })
  }

  return (
    <span className="save-character">
      <button type="button" onClick={save} disabled={state !== 'idle'} aria-label={`Simpan ${name} ke pustaka karakter`}>
        {state === 'saving' ? 'Menyimpan...' : state === 'saved' ? 'Tersimpan' : 'Simpan ke pustaka'}
      </button>
      {error && (
        <span className="error" role="status">
          {error}
        </span>
      )}
    </span>
  )
}
