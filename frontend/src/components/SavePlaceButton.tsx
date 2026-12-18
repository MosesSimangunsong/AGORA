import { useState } from 'react'
import { MAP_THEME, PROCEDURAL_WORLD } from '../lib/mapTheme'
import { savePlanPlace } from '../lib/places'

/** Simpan tempat map prosedural yang sedang terbuka ke pustaka tempat. Tidak tampil untuk map katalog. */
export function SavePlaceButton() {
  const [state, setState] = useState<'idle' | 'saving' | 'saved'>('idle')
  const [message, setMessage] = useState('')
  if (!MAP_THEME.procedural || !PROCEDURAL_WORLD) return null
  const planId = PROCEDURAL_WORLD

  const save = () => {
    setState('saving')
    setMessage('')
    savePlanPlace(planId)
      .then(({ place }) => {
        setState('saved')
        setMessage(`Tersimpan sebagai "${place.name}". Pilih di layar awal untuk skenario lain.`)
      })
      .catch((err: Error) => {
        setState('idle')
        setMessage(err.message)
      })
  }

  return (
    <div className="save-place">
      <button type="button" onClick={save} disabled={state !== 'idle'}>
        {state === 'saving' ? 'Menyimpan...' : state === 'saved' ? 'Tempat tersimpan' : 'Simpan tempat ini'}
      </button>
      {message && <span className={state === 'saved' ? 'note' : 'error'} role="status">{message}</span>}
    </div>
  )
}
