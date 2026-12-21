import { useState } from 'react'
import { MAP_THEME, PROCEDURAL_WORLD } from '../lib/mapTheme'
import { savePlanPlace } from '../lib/places'

/**
 * Simpan tempat map prosedural ke pustaka tempat: yang sedang terbuka, atau `planId` lain (misalnya "riwayat-<id>" untuk
 * skenario di riwayat, tanpa perlu diputar ulang). Tidak tampil untuk map bawaan, yang sudah selalu ada di pilihan tempat.
 */
export function SavePlaceButton({ planId: given }: { planId?: string } = {}) {
  const [state, setState] = useState<'idle' | 'saving' | 'saved'>('idle')
  const [message, setMessage] = useState('')
  const planId = given ?? (MAP_THEME.procedural ? PROCEDURAL_WORLD : null)
  if (!planId) return null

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
      {message && (
        <span className={state === 'saved' ? 'note' : 'error'} role="status">
          {message}
        </span>
      )}
    </div>
  )
}
