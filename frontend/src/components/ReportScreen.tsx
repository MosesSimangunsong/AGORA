import { useSimulation } from '../store'
import { stopEngine } from '../lib/engine'
import type { Distribution } from '../types'

const LABELS: [keyof Distribution, string][] = [
  ['support', 'Setuju'],
  ['neutral', 'Netral'],
  ['oppose', 'Menolak'],
]

export function ReportScreen() {
  const { scenario, report, seed, reset, llm } = useSimulation()
  const newScenario = () => {
    stopEngine()
    reset()
  }
  return (
    <div className="report">
      <h2>Laporan Akhir</h2>
      <p className="scenario">{report?.main_question ?? scenario}</p>
      {report && (
        <table className="report-table">
          <thead>
            <tr>
              <th scope="col">Sikap</th>
              <th scope="col">Awal</th>
              <th scope="col">Akhir</th>
              <th scope="col">%</th>
            </tr>
          </thead>
          <tbody>
            {LABELS.map(([key, label]) => (
              <tr key={key}>
                <th scope="row">{label}</th>
                <td>{report.initial_distribution[key]}</td>
                <td>{report.final_distribution[key]}</td>
                <td>{report.final_percentages[key]}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {report && <p>Titik balik: {report.turning_points.length}</p>}
      {report?.final_variance !== undefined && <p>Variansi opini akhir: {report.final_variance}</p>}
      {report?.narrative && <p className="narrative">{report.narrative}</p>}
      {report?.narrative_error && <p className="error">{report.narrative_error}</p>}
      {!!report?.llm_error_count && (
        <p className="error">{report.llm_error_count} keputusan AI gagal atau ditolak engine; agen tersebut tidak bertindak di ronde itu.</p>
      )}
      {llm === 'mock' && <p className="error">Mode tiruan: ucapan dan keputusan agen bukan dari AI sungguhan.</p>}
      <p className="note">
        Simulasi masyarakat sintetis (seed {seed}). Ini eksplorasi, bukan prediksi perilaku nyata.
      </p>
      <button onClick={newScenario}>Skenario baru</button>
    </div>
  )
}
