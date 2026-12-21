import { COMPARE_MAX, COMPARE_MIN } from '../lib/compare'
import { statusText } from '../lib/runLog'
import { timeAgo, type ProjectRun } from '../lib/projects'

interface Props {
  runs: ProjectRun[]
  onOpen: (run: ProjectRun) => void
  selected: number[] // skenario yang dicentang untuk dibandingkan
  onToggle: (runId: number) => void
  onCompare: () => void
}

// Riwayat proyek seperti daftar "Recents": skenario terbaru di atas, satu baris per skenario, dibuka untuk melihat hasilnya.
// Skenario yang selesai bisa dicentang (2-3) lalu dibandingkan berdampingan.
export function ProjectHistory({ runs, onOpen, selected, onToggle, onCompare }: Props) {
  const full = selected.length >= COMPARE_MAX
  return (
    <section className="history" aria-label="Riwayat skenario">
      <div className="history-head">
        <h2>Riwayat</h2>
        {runs.filter((r) => r.status === 'completed').length >= COMPARE_MIN && (
          <span className="history-compare">
            {selected.length === 0 ? (
              <span className="note">
                Centang {COMPARE_MIN}-{COMPARE_MAX} skenario untuk dibandingkan
              </span>
            ) : (
              <span className="note">{selected.length} dipilih</span>
            )}
            <button type="button" onClick={onCompare} disabled={selected.length < COMPARE_MIN}>
              Bandingkan
            </button>
          </span>
        )}
      </div>
      <ul>
        {[...runs].reverse().map((run) => {
          const final = run.final_distribution
          const done = run.status === 'completed'
          const checked = selected.includes(run.id)
          return (
            <li key={run.id}>
              <input
                type="checkbox"
                aria-label={`Bandingkan: ${run.main_question ?? run.prompt}`}
                checked={checked}
                disabled={!done || (full && !checked)}
                title={!done ? 'Run yang belum selesai tidak bisa dibandingkan' : full && !checked ? `Maksimal ${COMPARE_MAX} skenario` : undefined}
                onChange={() => onToggle(run.id)}
              />
              <button type="button" onClick={() => onOpen(run)}>
                <span className="history-title">{run.main_question ?? run.prompt}</span>
                <span className="history-meta">
                  {final ? `Akhir ${final.support} setuju, ${final.neutral} netral, ${final.oppose} menolak` : statusText(run.status)}
                  {` · ${run.population} orang${run.place ? ` di ${run.place}` : ''}`}
                </span>
                <span className="history-time">{timeAgo(run.created_at)}</span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
