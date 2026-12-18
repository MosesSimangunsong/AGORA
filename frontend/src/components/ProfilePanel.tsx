import { useEffect, useState } from 'react'
import { engineLines } from '../lib/personaText'
import { useSimulation } from '../store'
import { crowd, type AnimName } from '../lib/crowd'
import { getNavSync } from '../lib/navigation'
import type { Stance } from '../types'

const STANCE_LABEL: Record<Stance, string> = { setuju: 'Setuju', netral: 'Netral', menolak: 'Menolak' }
const STANCE_COLOR: Record<Stance, string> = { setuju: '#2e9e5b', netral: '#8a8f98', menolak: '#d64545' }

const APPEARANCE_LABEL: Record<string, string> = { casual: 'Kasual' }

function activityText(anim: AnimName | undefined, partner: string | null): string {
  switch (anim) {
    case 'walk':
      return partner ? `Berjalan menemui ${partner}` : 'Berjalan menuju suatu tempat'
    case 'stroll':
      return 'Berjalan santai'
    case 'turn':
      return 'Berbalik arah'
    case 'talk':
      return partner ? `Berbicara dengan ${partner}` : 'Berbicara'
    case 'listen':
      return partner ? `Mendengarkan ${partner}` : 'Mendengarkan'
    case 'think':
      return 'Merenung (sikapnya baru berubah)'
    default:
      return 'Berdiri santai'
  }
}

/** Zona terdekat dari posisi (x, z), untuk keterangan "sedang berada di". */
function nearestZone(x: number, z: number): string {
  const nav = getNavSync()
  if (!nav) return '-'
  let best = '-'
  let bestD = Infinity
  for (const [id, zone] of Object.entries(nav.zones)) {
    const d = Math.hypot(zone.center[0] - x, zone.center[1] - z) - zone.radius
    if (d < bestD) {
      bestD = d
      best = id
    }
  }
  return bestD <= 0 ? `zona ${best}` : `dekat zona ${best}`
}

// Panel profil orang yang diklik. Semua isinya dari data engine dan event yang benar-benar terjadi:
// nama, peran, penampilan, zona asal, sikap + skor, riwayat ucapan dan perubahan sikap.
// Aktivitas saat ini bersifat dekoratif (jalan, berdiri) kecuali bicara/mendengar/merenung yang berasal dari event.
export function ProfilePanel() {
  const selectedId = useSimulation((s) => s.selectedId)
  const persona = useSimulation((s) => s.personas.find((p) => p.id === s.selectedId))
  const stance = useSimulation((s) => (s.selectedId ? s.stances[s.selectedId] : undefined)) ?? 'netral'
  const score = useSimulation((s) => (s.selectedId ? s.scores[s.selectedId] : undefined))
  const history = useSimulation((s) => (s.selectedId ? s.history[s.selectedId] : undefined))
  const partnerId = useSimulation((s) => (s.selectedId ? (s.interaction[s.selectedId]?.partnerId ?? null) : null))
  const partner = useSimulation((s) => s.personas.find((p) => p.id === partnerId)?.name ?? null)
  const following = useSimulation((s) => s.following)
  const [live, setLive] = useState<{ anim: AnimName | undefined; where: string }>({ anim: undefined, where: '-' })

  // Posisi dan animasi berubah tiap frame; cukup dibaca beberapa kali per detik.
  useEffect(() => {
    if (!selectedId) return
    const read = () => {
      const e = crowd.get(selectedId)
      const next = { anim: e?.anim, where: e ? nearestZone(e.x, e.z) : '-' }
      setLive((old) => (old.anim === next.anim && old.where === next.where ? old : next))
    }
    read()
    const t = setInterval(read, 400)
    return () => clearInterval(t)
  }, [selectedId])

  // Esc menutup panel.
  useEffect(() => {
    if (!selectedId) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && useSimulation.getState().select(null)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [selectedId])

  if (!selectedId || !persona) return null
  const recent = [...(history ?? [])].reverse().slice(0, 8)

  return (
    <aside className="profile" aria-label={`Profil ${persona.name}`}>
      <div className="profile-head">
        <div>
          <h2>{persona.name}</h2>
          <div className="profile-role">{persona.role}</div>
        </div>
        <button className="profile-close" onClick={() => useSimulation.getState().select(null)} aria-label="Tutup profil">
          ×
        </button>
      </div>

      <div className="profile-stance" style={{ borderColor: STANCE_COLOR[stance] }}>
        <i style={{ background: STANCE_COLOR[stance] }} />
        <strong>{STANCE_LABEL[stance]}</strong>
        {score !== undefined && <span>skor {score.toFixed(2)}</span>}
      </div>

      {persona.character && (
        <div className="profile-persona">
          <p className="profile-traits">
            {persona.character.traits.join(', ')} · umur {persona.character.age}
            {persona.character.from_prompt && <span className="badge">dari prompt</span>}
          </p>
          <p>{persona.character.background}</p>
          <details>
            <summary>Angka engine</summary>
            <ul>
              {engineLines(persona.character).map((l) => (
                <li key={l.label}>
                  {l.label}: <strong>{l.value}</strong>
                </li>
              ))}
            </ul>
          </details>
        </div>
      )}

      <dl className="profile-facts">
        <dt>Sedang</dt>
        <dd>{activityText(live.anim, partner)}</dd>
        <dt>Posisi</dt>
        <dd>{live.where}</dd>
        <dt>Zona asal</dt>
        <dd>{persona.zone}</dd>
        <dt>Penampilan</dt>
        <dd>{APPEARANCE_LABEL[persona.appearance] ?? persona.appearance}</dd>
      </dl>

      <h3>Riwayat perilaku</h3>
      {recent.length === 0 ? (
        <p className="profile-empty">Belum ada percakapan atau perubahan sikap.</p>
      ) : (
        <ul className="profile-history">
          {recent.map((h, i) => (
            <li key={`${h.round}-${i}-${h.text}`} className={h.kind}>
              <span className="when">Ronde {h.round}</span>
              {h.kind === 'ucap' ? <q>{h.text}</q> : h.text}
            </li>
          ))}
        </ul>
      )}

      <button className="profile-follow" onClick={() => useSimulation.getState().setFollowing(!following)}>
        {following ? 'Berhenti mengikuti' : 'Ikuti dengan kamera'}
      </button>
    </aside>
  )
}
