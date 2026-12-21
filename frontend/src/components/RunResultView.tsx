import { useEffect, useState } from 'react'
import { replayRun } from '../lib/engine'
import { fetchResult, timeAgo, type RunResult } from '../lib/projects'
import { logUrl, statusText } from '../lib/runLog'
import { ReportBody } from './ReportBody'

// Hasil satu skenario dari riwayat: laporan akhirnya, putar ulang di 3D, dan log lengkap.
export function RunResultView({ runId, onBack }: { runId: number; onBack: () => void }) {
  const [result, setResult] = useState<RunResult | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let live = true
    fetchResult(runId)
      .then((r) => live && setResult(r))
      .catch((e: Error) => live && setError(e.message))
    return () => {
      live = false
    }
  }, [runId])

  return (
    <section className="run-result" aria-label="Hasil skenario">
      <button type="button" className="link-button" onClick={onBack}>
        ← Riwayat
      </button>
      {error && <p className="error">{error}</p>}
      {!result && !error && (
        <p className="note" role="status">
          Memuat hasil...
        </p>
      )}
      {result && (
        <>
          <p className="thread-prompt">{result.prompt}</p>
          <h2>{result.main_question ?? 'Hasil skenario'}</h2>
          <p className="note">
            {Object.keys(result.names).length} orang{result.place ? ` di ${result.place}` : ''} · {timeAgo(result.created_at)} ·{' '}
            {statusText(result.status)}
          </p>
          <div className="report-actions">
            {/* Run terputus tetap bisa diputar sampai kejadian terakhir yang tersimpan. */}
            <button type="button" className="primary" onClick={() => replayRun(result)}>
              Putar ulang 3D
            </button>
            <a className="button-link" href={logUrl(result.id)} target="_blank" rel="noreferrer">
              Lihat log lengkap
            </a>
          </div>
          {result.report ? (
            <div className="report-inline">
              <ReportBody report={result.report} nameOf={(id) => result.names[id] ?? id} llm={result.llm} seed={result.seed} />
            </div>
          ) : (
            <p className="note">Run ini terputus sebelum selesai, jadi belum ada laporan akhir. Log dan putar ulang tetap bisa dibuka.</p>
          )}
        </>
      )}
    </section>
  )
}
