import { useSimulation } from '../store'

export function ReportScreen() {
  const { scenario, summary, reset } = useSimulation()
  return (
    <div className="report">
      <h2>Laporan Akhir</h2>
      <p className="scenario">{scenario}</p>
      <p>{summary}</p>
      <p className="note">Hasil ini adalah simulasi berbasis data, bukan ramalan pasti.</p>
      <button onClick={reset}>Skenario baru</button>
    </div>
  )
}
