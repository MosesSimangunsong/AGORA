import { useSimulation } from '../store'
import { SavePlaceButton } from './SavePlaceButton'
import { logUrl } from '../lib/runLog'
import { savedView } from '../lib/projects'
import { stopEngine } from '../lib/engine'
import { ReportBody } from './ReportBody'

export function ReportScreen() {
  const { scenario, report, seed, reset, llm, personas } = useSimulation()
  const nameOf = (id: string) => personas.find((p) => p.id === id)?.name ?? id
  const newScenario = () => {
    stopEngine()
    reset()
  }
  return (
    <div className="report">
      <h2>Laporan Akhir</h2>
      <p className="scenario">{report?.main_question ?? scenario}</p>
      {report && <ReportBody report={report} nameOf={nameOf} llm={llm} seed={seed} />}
      <SavePlaceButton />
      <div className="report-actions">
        {report?.history_id !== undefined && (
          <a className="button-link" href={logUrl(report.history_id)} target="_blank" rel="noreferrer">
            Lihat semua percakapan
          </a>
        )}
        {/* Run di dalam proyek: kembali ke riwayat proyeknya, tempat skenario lanjutan ditulis. */}
        <button onClick={newScenario}>{typeof savedView() === 'number' ? 'Kembali ke proyek' : 'Skenario baru'}</button>
      </div>
    </div>
  )
}
