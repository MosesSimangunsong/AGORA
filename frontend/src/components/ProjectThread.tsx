import { logUrl, statusText } from '../lib/runLog'
import type { ProjectRun } from '../lib/projects'
import type { Distribution } from '../types'

const spread = (d: Distribution) => `${d.support} setuju, ${d.neutral} netral, ${d.oppose} menolak`

// Riwayat satu proyek seperti percakapan: prompt pengguna, lalu kartu hasil skenario itu.
export function ProjectThread({ runs }: { runs: ProjectRun[] }) {
  return (
    <ol className="thread">
      {runs.map((run, index) => (
        <li key={run.id}>
          <p className="thread-prompt">{run.prompt}</p>
          <article className="result">
            <header>
              <strong>Skenario {index + 1}</strong>
              <span className="note">
                {run.population} orang{run.place ? ` di ${run.place}` : ''} · {new Date(run.created_at * 1000).toLocaleString('id-ID')}
              </span>
            </header>
            {run.main_question && <p className="result-question">{run.main_question}</p>}
            {run.initial_distribution && run.final_distribution ? (
              <p>
                Awal {spread(run.initial_distribution)}. Akhir <strong>{spread(run.final_distribution)}</strong>.
              </p>
            ) : (
              <p className="note">{statusText(run.status)}</p>
            )}
            {run.narrative && (
              <details>
                <summary>Penjelasan AI</summary>
                <p>{run.narrative}</p>
              </details>
            )}
            <a href={logUrl(run.id)} target="_blank" rel="noreferrer">
              Lihat log lengkap
            </a>
          </article>
        </li>
      ))}
    </ol>
  )
}
