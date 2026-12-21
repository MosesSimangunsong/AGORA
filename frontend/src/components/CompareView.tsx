import { useEffect, useState } from 'react'
import { explainComparison, fetchComparison, type Comparison, type StanceLabel } from '../lib/compare'
import { signed } from '../lib/personaText'
import { timeAgo } from '../lib/projects'
import type { Distribution } from '../types'
import { SaveCharacterButton } from './SaveCharacterButton'

const STANCE: Record<StanceLabel, string> = { support: 'setuju', neutral: 'netral', oppose: 'menolak' }
const ORDER: StanceLabel[] = ['support', 'neutral', 'oppose']
const letter = (index: number) => String.fromCharCode(65 + index) // A, B, C

function Spread({ value, total }: { value: Distribution; total: number }) {
  return (
    <span className="spread" role="img" aria-label={ORDER.map((k) => `${value[k]} ${STANCE[k]}`).join(', ')}>
      {ORDER.map((k) => (
        <span key={k} className={`spread-${k}`} style={{ width: `${(value[k] / total) * 100}%` }} />
      ))}
    </span>
  )
}

const groupStance = (impact: number) => (impact > 0.2 ? 'mendukung' : impact < -0.2 ? 'menolak' : 'netral')

// Perbandingan skenario: sebaran sikap, sikap kelompok, penjelasan AI, dan sikap tiap orang yang sama di semua skenario.
export function CompareView({ runIds, onBack, onOpenRun }: { runIds: number[]; onBack: () => void; onOpenRun: (id: number) => void }) {
  const [data, setData] = useState<Comparison | null>(null)
  const [error, setError] = useState('')
  const [onlyDiffering, setOnlyDiffering] = useState(true)
  const [explanation, setExplanation] = useState<{ text: string; unsupported_numbers: string[] } | null>(null)
  const [explaining, setExplaining] = useState(false)
  const [explainError, setExplainError] = useState('')
  const ids = [...runIds].sort((a, b) => a - b) // urut waktu: A skenario paling awal

  useEffect(() => {
    let live = true
    fetchComparison(ids)
      .then((d) => live && setData(d))
      .catch((e: Error) => live && setError(e.message))
    return () => {
      live = false
    }
  }, [ids.join(',')])

  const explain = () => {
    setExplaining(true)
    setExplainError('')
    explainComparison(ids)
      .then(setExplanation)
      .catch((e: Error) => setExplainError(e.message))
      .finally(() => setExplaining(false))
  }

  const roles = data ? [...new Set(data.runs.flatMap((r) => r.roles.map((role) => role.label)))] : []
  const people = data ? data.people.filter((p) => !onlyDiffering || p.differs) : []

  return (
    <section className="compare" aria-label="Perbandingan skenario">
      <button type="button" className="link-button" onClick={onBack}>
        ← Riwayat
      </button>
      {error && <p className="error">{error}</p>}
      {!data && !error && (
        <p className="note" role="status">
          Memuat perbandingan...
        </p>
      )}
      {data && (
        <>
          <h2>Perbandingan {data.runs.length} skenario</h2>
          <p className="note">
            {data.same_people
              ? 'Orang dan tempatnya sama di semua skenario, jadi perbedaan hasil berasal dari skenarionya.'
              : `Orangnya tidak sama di semua skenario; tabel per orang hanya berisi ${data.people.length} nama yang ada di semua skenario.`}
          </p>

          <div className="compare-columns" style={{ gridTemplateColumns: `repeat(${data.runs.length}, minmax(0, 1fr))` }}>
            {data.runs.map((run, i) => (
              <article key={run.id} className="compare-card">
                <header>
                  <span className="compare-letter">{letter(i)}</span>
                  <span className="note">{timeAgo(run.created_at)}</span>
                </header>
                <p className="compare-prompt">{run.prompt}</p>
                <dl>
                  <dt>Awal</dt>
                  <dd>
                    <Spread value={run.initial_distribution} total={run.population} />
                    {ORDER.map((k) => `${run.initial_distribution[k]} ${STANCE[k]}`).join(', ')}
                  </dd>
                  <dt>Akhir</dt>
                  <dd>
                    <Spread value={run.final_distribution} total={run.population} />
                    <strong>{ORDER.map((k) => `${run.final_distribution[k]} ${STANCE[k]}`).join(', ')}</strong>
                  </dd>
                  <dt>Rata-rata opini</dt>
                  <dd>
                    {run.average_by_round[0].toFixed(2)} → {run.average_by_round[run.average_by_round.length - 1].toFixed(2)}
                  </dd>
                  <dt>Pindah kelompok</dt>
                  <dd>{run.group_switches} orang</dd>
                </dl>
                <button type="button" className="link-button" onClick={() => onOpenRun(run.id)}>
                  Buka hasil lengkap
                </button>
              </article>
            ))}
          </div>

          <h3>Sikap awal tiap kelompok</h3>
          <table className="report-table compare-table">
            <thead>
              <tr>
                <th scope="col">Kelompok</th>
                {data.runs.map((run, i) => (
                  <th key={run.id} scope="col">
                    {letter(i)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {roles.map((label) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {data.runs.map((run) => {
                    const role = run.roles.find((r) => r.label === label)
                    return <td key={run.id}>{role ? `${groupStance(role.impact)} (${signed(role.impact)})` : '-'}</td>
                  })}
                </tr>
              ))}
            </tbody>
          </table>

          <div className="compare-explain">
            {explanation ? (
              <>
                <p>{explanation.text}</p>
                {explanation.unsupported_numbers.length > 0 && (
                  <p className="error">
                    Peringatan: penjelasan AI menyebut angka yang tidak ada di data ({explanation.unsupported_numbers.join(', ')}). Pegang angka di
                    tabel.
                  </p>
                )}
              </>
            ) : (
              <button type="button" onClick={explain} disabled={explaining}>
                {explaining ? 'AI sedang membandingkan...' : 'Jelaskan perbedaannya (AI)'}
              </button>
            )}
            {explainError && <p className="error">{explainError}</p>}
          </div>

          <div className="compare-people-head">
            <h3>Sikap tiap orang</h3>
            <label>
              <input type="checkbox" checked={onlyDiffering} onChange={(e) => setOnlyDiffering(e.target.checked)} />
              Hanya yang sikap akhirnya berbeda ({data.differing} dari {data.people.length})
            </label>
          </div>
          {people.length === 0 ? (
            <p className="note">Sikap akhir semua orang sama di semua skenario.</p>
          ) : (
            <table className="report-table compare-table compare-people">
              <thead>
                <tr>
                  <th scope="col">Orang</th>
                  {data.runs.map((run, i) => (
                    <th key={run.id} scope="col">
                      {letter(i)}: awal → akhir
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {people.map((person) => (
                  <tr key={person.name} className={person.differs ? 'differs' : undefined}>
                    <th scope="row">
                      {person.name}
                      <span className="note">{person.role}</span>
                      <SaveCharacterButton runId={data.runs[0].id} name={person.name} />
                    </th>
                    {person.runs.map((item, i) => (
                      <td key={data.runs[i].id}>
                        <span className={`stance-chip ${item.label_end}`}>{STANCE[item.label_end]}</span>{' '}
                        <span className="compare-score">
                          {Math.round(item.start)} → {Math.round(item.end)}
                        </span>
                        <details>
                          <summary>Kenapa</summary>
                          {item.worry && <p>Yang dipedulikan: {item.worry}</p>}
                          <p>
                            {item.influencers.length
                              ? `Paling dipengaruhi: ${item.influencers.map((f) => `${f.name} (${f.times}x)`).join(', ')}`
                              : 'Tidak mendengar siapa pun yang mengubah opininya.'}
                          </p>
                        </details>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="note">Angka sikap -100 (menolak) sampai +100 (setuju); di atas +20 setuju, di bawah -20 menolak.</p>
        </>
      )}
    </section>
  )
}
