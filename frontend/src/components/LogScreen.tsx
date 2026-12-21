import { useEffect, useMemo, useState } from 'react'
import { num, signed } from '../lib/personaText'
import { fetchRunLog, fetchRuns, logUrl, statusText, type LogEntry, type LogPerson, type RunLog, type RunSummary } from '../lib/runLog'

// Halaman log lengkap (?log=<id>): semua yang terjadi dalam satu run, per ronde, bisa disaring per jenis dan per orang.

const STANCE = { support: 'mendukung', neutral: 'netral', oppose: 'menolak' } as const
const GROUPS = [
  { key: 'discussion', label: 'Percakapan', kinds: ['discussion'] },
  { key: 'action', label: 'Tindakan', kinds: ['action'] },
  { key: 'stance', label: 'Perubahan opini', kinds: ['stance'] },
  { key: 'announcement', label: 'Pengumuman', kinds: ['announcement'] },
  { key: 'failed', label: 'Gagal atau ditolak', kinds: ['rejected', 'error', 'other'] },
] as const
type GroupKey = (typeof GROUPS)[number]['key']

const who = (p: LogPerson | null | undefined) => (p ? `${p.name}${p.role ? ` (${p.role})` : ''}` : 'Seseorang')
const names = (list: LogPerson[]) => list.map((p) => p.name).join(', ')
const when = (seconds: number) => new Date(seconds * 1000).toLocaleString('id-ID', { dateStyle: 'medium', timeStyle: 'short' })

/** Semua orang yang terlibat di satu entri, untuk saringan per orang. */
function involved(e: LogEntry): string[] {
  const ids = [e.actor?.id, e.target?.id]
  if (e.kind === 'discussion') ids.push(...e.overheard_by.map((p) => p.id))
  if (e.kind === 'stance') ids.push(...e.changes.map((c) => c.agent.id), ...e.influences.map((i) => i.agent.id))
  if (e.kind === 'announcement') ids.push(...e.reached.map((p) => p.id))
  return ids.filter((id): id is string => !!id)
}

function searchable(e: LogEntry): string {
  const parts = [e.text, e.actor?.name, e.target?.name, e.zone]
  if (e.kind === 'discussion' || e.kind === 'action') parts.push(e.reason, e.emotion)
  if (e.kind === 'discussion') parts.push(e.argument)
  if (e.kind === 'stance') parts.push(...e.changes.map((c) => c.agent.name))
  return parts.filter(Boolean).join(' ').toLowerCase()
}

function Entry({ e }: { e: LogEntry }) {
  const zone = e.zone ? <span className="log-zone">{e.zone}</span> : null
  switch (e.kind) {
    case 'announcement':
      return (
        <li className="log-entry announcement">
          <div className="log-head"><strong>Pengumuman</strong>{zone}</div>
          <p>{e.text}</p>
          {e.reached.length > 0 && <p className="log-meta">Didengar langsung oleh {names(e.reached)}.</p>}
        </li>
      )
    case 'discussion':
      return (
        <li className="log-entry discussion">
          <div className="log-head"><strong>{who(e.actor)}</strong> → {who(e.target)}{zone}</div>
          <blockquote>{e.text}</blockquote>
          <p className="log-meta">
            {e.expressed_stance && <>Sikap yang diucapkan: {STANCE[e.expressed_stance]}. </>}
            {e.mismatch && e.internal_stance && <span className="log-warn">Berbeda dengan sikap batinnya ({STANCE[e.internal_stance]}). </span>}
            {e.emotion && <>Emosi: {e.emotion}. </>}
            {e.trust !== null && <>Kepercayaan {e.target.name} kepadanya: {num(e.trust)}. </>}
          </p>
          {e.reason && <p className="log-meta">Alasan (dari AI): {e.reason}</p>}
          {e.argument && <p className="log-meta">Argumen: {e.argument}</p>}
          {e.overheard_by.length > 0 && <p className="log-meta">Ikut mendengar: {names(e.overheard_by)}.</p>}
        </li>
      )
    case 'action': {
      const what = e.action === 'approach' && e.target ? `mendekati ${e.target.name}` : e.action === 'leave' ? `pindah ke ${e.zone ?? 'zona lain'}` : e.text
      return (
        <li className="log-entry action">
          <div className="log-head"><strong>{who(e.actor)}</strong> {what}{e.action !== 'leave' && zone}</div>
          {e.reason && <p className="log-meta">Alasan (dari AI): {e.reason}{e.emotion ? `. Emosi: ${e.emotion}.` : ''}</p>}
        </li>
      )
    }
    case 'stance':
      return (
        <li className={`log-entry stance${e.switched ? ' switched' : ''}`}>
          {e.changes.map((c) => (
            <div key={c.agent.id} className="log-head">
              <span>
                <strong>{who(c.agent)}</strong>: opini {signed(c.before)} → {signed(c.after)}{' '}
                {c.label_before === c.label_after ? `(tetap ${STANCE[c.label_after]})` : <span className="log-warn">(berubah dari {STANCE[c.label_before]} menjadi {STANCE[c.label_after]})</span>}
              </span>
              {zone}
            </div>
          ))}
          {e.influences.length > 0 && (
            <p className="log-meta">
              Karena mendengar {e.influences.map((i) => `${i.agent.name}${i.channel === 'direct' ? '' : ' (ikut mendengar)'}`).join(', ')}.
            </p>
          )}
          <details>
            <summary>Hitungan engine</summary>
            <ul className="log-influences">
              {e.influences.map((i) => (
                <li key={`${i.agent.id}-${i.channel}`}>
                  {i.agent.name}: opini {signed(i.opinion)}, bobot kepercayaan {num(i.trust)} ({i.channel === 'direct' ? 'bicara langsung' : 'ikut mendengar'}
                  {i.factor !== 1 ? `, pengaruh ×${num(i.factor)}` : ''})
                </li>
              ))}
            </ul>
            {e.calculation && e.stubbornness !== null && e.initial_opinion !== null && (
              <p className="log-meta">
                Rata-rata yang didengar = ({num(e.calculation.self_weight)} × opini sekarang {signed(e.calculation.current)} + jumlah opini × bobot)
                ÷ ({num(e.calculation.self_weight)} + jumlah bobot) = {signed(e.calculation.social)}. Opini baru = keteguhan {num(e.stubbornness)} × opini
                awal {signed(e.initial_opinion)} + {num(1 - e.stubbornness)} × {signed(e.calculation.social)} = {signed(e.calculation.result)}.
              </p>
            )}
          </details>
        </li>
      )
    case 'rejected':
      return (
        <li className="log-entry failed">
          <div className="log-head"><span><strong>{who(e.actor)}</strong>: keputusan ditolak engine</span></div>
          <p className="log-meta">{e.text}</p>
          {e.attempt.speech && <p className="log-meta">Yang ingin diucapkan: "{e.attempt.speech}"</p>}
        </li>
      )
    case 'error':
      return (
        <li className="log-entry failed">
          <div className="log-head"><span><strong>{who(e.actor)}</strong>: keputusan AI gagal, agen ini tidak berbuat apa-apa di ronde ini</span></div>
          <p className="log-meta">{e.text}</p>
        </li>
      )
    default:
      return (
        <li className="log-entry failed">
          <div className="log-head"><strong>{e.type}</strong></div>
          <p className="log-meta">{e.text}</p>
        </li>
      )
  }
}

export function LogScreen({ runId }: { runId: number }) {
  const [log, setLog] = useState<RunLog | null>(null)
  const [error, setError] = useState('')
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [shown, setShown] = useState<Record<GroupKey, boolean>>({ discussion: true, action: true, stance: true, announcement: true, failed: true })
  const [person, setPerson] = useState('')
  const [query, setQuery] = useState('')

  const load = () => {
    setError('')
    fetchRunLog(runId).then(setLog).catch((err: Error) => setError(err.message))
  }
  useEffect(load, [runId])
  useEffect(() => {
    fetchRuns().then(setRuns).catch(() => setRuns([]))
  }, [])

  const rounds = useMemo(() => {
    if (!log) return []
    const kinds = new Set<string>(GROUPS.filter((g) => shown[g.key]).flatMap((g) => g.kinds))
    const text = query.trim().toLowerCase()
    return log.rounds
      .map((r) => ({
        round: r.round,
        entries: r.entries.filter((e) => kinds.has(e.kind) && (!person || involved(e).includes(person)) && (!text || searchable(e).includes(text))),
      }))
      .filter((r) => r.entries.length > 0)
  }, [log, shown, person, query])

  const total = rounds.reduce((sum, r) => sum + r.entries.length, 0)
  const count = (key: GroupKey) => (log ? GROUPS.find((g) => g.key === key)!.kinds.reduce((sum, k) => sum + log.counts[k], 0) : 0)

  return (
    <div className="log-page">
      <header className="log-top">
        <a href={window.location.pathname}>← Kembali ke AGORA</a>
        {runs.length > 0 && (
          <label>
            Run lain
            <select value={runId} onChange={(e) => window.location.assign(logUrl(Number(e.target.value)))}>
              {!runs.some((r) => r.id === runId) && <option value={runId}>Run {runId}</option>}
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id} · {when(r.created_at)} · {r.prompt.slice(0, 60)}
                </option>
              ))}
            </select>
          </label>
        )}
      </header>
      <h1>Log lengkap</h1>
      {error && <p className="error">{error}</p>}
      {!log && !error && <p className="note">Memuat log...</p>}
      {log && (
        <>
          <p className="scenario">{log.run.main_question ?? log.run.prompt}</p>
          <p className="note">
            Run {log.run.id} · {when(log.run.created_at)} · {statusText(log.run.status)} · seed {log.run.seed} · {log.run.llm === 'mock' ? 'mode tiruan' : 'AI ' + log.run.llm}
            {log.run.place ? ` · ${log.run.place}` : ''}
            {log.run.status !== 'completed' && (
              <>
                {' '}
                <button type="button" className="link-button" onClick={load}>Muat ulang</button>
              </>
            )}
          </p>
          <p className="note">Prompt: {log.run.prompt}</p>
          <div className="log-filters">
            <div className="log-chips" role="group" aria-label="Jenis kejadian">
              {GROUPS.map((g) => (
                <label key={g.key} className={shown[g.key] ? 'on' : ''}>
                  <input type="checkbox" checked={shown[g.key]} onChange={() => setShown((s) => ({ ...s, [g.key]: !s[g.key] }))} />
                  {g.label} ({count(g.key)})
                </label>
              ))}
            </div>
            <select aria-label="Saring per orang" value={person} onChange={(e) => setPerson(e.target.value)}>
              <option value="">Semua orang</option>
              {[...log.people].sort((a, b) => a.name.localeCompare(b.name)).map((p) => (
                <option key={p.id} value={p.id}>{who(p)}</option>
              ))}
            </select>
            <input type="search" aria-label="Cari di log" placeholder="Cari kata, nama, atau argumen" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <p className="note" role="status">{total} kejadian ditampilkan.</p>
          {rounds.map((r) => (
            <section key={r.round} className="log-round">
              <h2>Ronde {r.round}</h2>
              <ol>
                {r.entries.map((e) => <Entry key={e.seq} e={e} />)}
              </ol>
            </section>
          ))}
          {log.run.status !== 'completed' && <p className="note">Run ini belum selesai atau terputus; log berhenti di kejadian terakhir yang tersimpan.</p>}
        </>
      )}
    </div>
  )
}
