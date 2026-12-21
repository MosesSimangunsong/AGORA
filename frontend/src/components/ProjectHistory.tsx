import { statusText } from '../lib/runLog'
import { timeAgo, type ProjectRun } from '../lib/projects'

// Riwayat proyek seperti daftar "Recents": skenario terbaru di atas, satu baris per skenario, dibuka untuk melihat hasilnya.
export function ProjectHistory({ runs, onOpen }: { runs: ProjectRun[]; onOpen: (run: ProjectRun) => void }) {
  return (
    <section className="history" aria-label="Riwayat skenario">
      <h2>Riwayat</h2>
      <ul>
        {[...runs].reverse().map((run) => {
          const final = run.final_distribution
          return (
            <li key={run.id}>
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
