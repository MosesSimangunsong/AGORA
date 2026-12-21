import { useSimulation } from '../store'
import { SavePlaceButton } from './SavePlaceButton'
import { logUrl } from '../lib/runLog'
import { savedView } from '../lib/projects'
import { stopEngine } from '../lib/engine'
import type { Distribution } from '../types'

const STANCE: Record<string, string> = { support: 'setuju', neutral: 'netral', oppose: 'menolak' }

const pct = (v: number) => `${Math.round(v * 100)}%`

const LABELS: [keyof Distribution, string][] = [
  ['support', 'Setuju'],
  ['neutral', 'Netral'],
  ['oppose', 'Menolak'],
]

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
      {report?.narrative && <p className="narrative">{report.narrative}</p>}
      {!!report?.narrative_unsupported_numbers?.length && (
        <p className="error">
          Peringatan: penjelasan AI menyebut angka yang tidak ada di data engine ({report.narrative_unsupported_numbers.join(', ')}). Pegang angka di tabel.
        </p>
      )}
      {report?.average_by_round && (
        <p>
          Rata-rata opini per ronde (-1 menolak, +1 setuju):{' '}
          {report.average_by_round.map((v, i) => `R${i} ${v.toFixed(3)}`).join(' → ')}
        </p>
      )}
      {report?.final_variance !== undefined && <p>Variansi opini akhir: {report.final_variance} (makin kecil, makin seragam)</p>}
      {report?.action_counts && (
        <p>
          Tindakan agen: {report.action_counts.speak} kali bicara ({report.action_counts.replies} di antaranya membalas),{' '}
          {report.action_counts.approach} mendekati, {report.action_counts.leave} pergi, {report.action_counts.idle} diam.
        </p>
      )}
      {report?.opinion_changes && (
        <>
          <h3>
            Pindah kelompok: {report.group_switches ?? 0} orang · opini bergeser: {report.opinion_changes.length} orang
          </h3>
          <table className="report-table">
            <thead>
              <tr>
                <th scope="col">Agen</th>
                <th scope="col">Awal</th>
                <th scope="col">Akhir</th>
              </tr>
            </thead>
            <tbody>
              {report.opinion_changes.slice(0, 8).map((c) => (
                <tr key={c.agent_id}>
                  <th scope="row">{c.name} · {c.role}</th>
                  <td>{c.before.toFixed(2)} ({STANCE[c.label_before]})</td>
                  <td>{c.after.toFixed(2)} ({STANCE[c.label_after]})</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {report && report.turning_points.length > 0 && (
        <>
          <h3>Percakapan paling berpengaruh</h3>
          {report.turning_points.map((t) => (
            <p key={`${t.round}-${t.agent_id}-${t.speaker_id}`}>
              Ronde {t.round}:{' '}
              {t.channel === 'overheard'
                ? `${nameOf(t.agent_id)} ikut mendengar ${nameOf(t.speaker_id)} berbicara kepada ${nameOf(t.addressed_id ?? '')}`
                : `${nameOf(t.speaker_id)} kepada ${nameOf(t.agent_id)}`}{' '}
              (sikap {nameOf(t.agent_id)}: {t.stance_before.toFixed(0)} → {t.stance_after.toFixed(0)})
              {t.dialogue && <><br />“{t.dialogue}”</>}
            </p>
          ))}
        </>
      )}
      {report?.narrative_error && <p className="error">{report.narrative_error}</p>}
      {!!report?.llm_error_count && (
        <p className="error">{report.llm_error_count} keputusan AI gagal atau ditolak engine; agen tersebut tidak bertindak di ronde itu.</p>
      )}
      {report?.audit && (
        <>
          <h3>Audit kualitas run</h3>
          <table className="report-table">
            <tbody>
              <tr><th scope="row">Agen yang menerima pesan</th><td>{pct(report.audit.reach)}</td></tr>
              <tr><th scope="row">Diajak bicara langsung</th><td>{report.audit.direct_listeners} orang</td></tr>
              <tr>
                <th scope="row">AI memilih orang teratas di daftar</th>
                <td>
                  {report.audit.first_option_rate === null ? '-' : pct(report.audit.first_option_rate)}
                  {report.audit.first_option_expected !== null && ` (wajar ±${pct(report.audit.first_option_expected)})`}
                </td>
              </tr>
              <tr><th scope="row">Percakapan pada pasangan terbanyak</th><td>{pct(report.audit.top_pair_share)}</td></tr>
              <tr><th scope="row">Keputusan diam</th><td>{pct(report.audit.idle_rate)}</td></tr>
              <tr><th scope="row">Keputusan gagal atau ditolak</th><td>{pct(report.audit.invalid_rate)}</td></tr>
              <tr><th scope="row">Ucapan berbeda dengan sikap internal</th><td>{pct(report.audit.stance_mismatch_rate)}</td></tr>
            </tbody>
          </table>
          {report.audit.warnings.length === 0
            ? <p className="note">Tidak ada pola janggal terdeteksi.</p>
            : report.audit.warnings.map((w) => <p key={w} className="error">Peringatan: {w}</p>)}
          {report.history_id !== undefined && (
            <p className="note">
              Rekaman mentah run ini (JSON untuk analisis):{' '}
              <a href={`/api/agents/runs/${report.history_id}`} target="_blank" rel="noreferrer">/api/agents/runs/{report.history_id}</a>
            </p>
          )}
        </>
      )}
      {llm === 'mock' && <p className="error">Mode tiruan: ucapan dan keputusan agen bukan dari AI sungguhan.</p>}
      <p className="note">
        Simulasi masyarakat sintetis (seed {seed}). Ini eksplorasi, bukan prediksi perilaku nyata.
      </p>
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
