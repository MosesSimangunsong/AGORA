import { useEffect, useState, type ChangeEvent, type ReactNode } from 'react'
import { useSimulation } from '../store'
import { launchPlan } from '../lib/engine'
import { castCharacter, deleteCharacter, fetchCharacters, importMarkdown, saveCharacter } from '../lib/library'
import { LEANING_LABEL, LEVEL_LABEL, downloadText, engineLines, fileName, personaMarkdown, stanceText } from '../lib/personaText'
import type { AgentPersona, LibraryCharacter, PlanRole } from '../types'

interface Message {
  text: string
  error?: boolean
}

// Cek persona setelah skenario disusun dan sebelum simulasi jalan. Formulir skenario tetap terpasang di bawahnya,
// jadi "Kembali" tidak menghapus prompt, foto, atau denah. Persona bisa disimpan ke pustaka karakter, diunggah dari
// .md, atau diganti satu per satu dengan karakter dari pustaka.
export function PersonaScreen() {
  const review = useSimulation((s) => s.planReview)
  const [picked, setPicked] = useState(0)
  const [library, setLibrary] = useState<LibraryCharacter[]>([])
  const [choosing, setChoosing] = useState(false)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<Message | null>(null)

  useEffect(() => {
    fetchCharacters()
      .then(setLibrary)
      .catch((e: Error) => setMessage({ text: `Pustaka karakter tidak bisa dimuat: ${e.message}`, error: true }))
  }, [])

  if (!review) return null
  const { plan } = review
  const personas = plan.profile.personas ?? []
  const roles = plan.profile.roles
  const roleLabel = (p: AgentPersona) => roles.find((r) => r.role_id === p.role_id)?.label ?? p.role_id
  const slot = Math.min(picked, personas.length - 1)
  const current = personas[slot]
  const notes = plan.profile_corrections.filter((c) => c.startsWith('Persona') || c.startsWith('Nama'))

  const run = async (task: () => Promise<string>) => {
    setBusy(true)
    setMessage(null)
    try {
      setMessage({ text: await task() })
    } catch (e) {
      setMessage({ text: e instanceof Error ? e.message : String(e), error: true })
    } finally {
      setBusy(false)
    }
  }

  const keep = (character: LibraryCharacter) =>
    setLibrary((all) => [...all.filter((c) => c.id !== character.id), character].sort((a, b) => a.name.localeCompare(b.name)))

  const save = () =>
    run(async () => {
      const { character } = await saveCharacter(current, roleLabel(current))
      keep(character)
      return `${character.name} tersimpan di pustaka karakter.`
    })

  const upload = (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? [])
    e.target.value = ''
    if (files.length === 0) return
    void run(async () => {
      const done: string[] = []
      const failed: string[] = []
      for (const file of files) {
        try {
          const { character } = await importMarkdown(await file.text())
          keep(character)
          done.push(character.name)
        } catch (err) {
          failed.push(`${file.name}: ${err instanceof Error ? err.message : String(err)}`)
        }
      }
      setChoosing(true)
      if (failed.length) throw new Error([done.length ? `Masuk pustaka: ${done.join(', ')}.` : '', ...failed].filter(Boolean).join(' '))
      return `Masuk pustaka: ${done.join(', ')}. Pilih "Pakai" untuk menaruhnya di posisi ${current.name}.`
    })
  }

  const use = (character: LibraryCharacter) =>
    run(async () => {
      const result = await castCharacter(plan.plan_id, slot, character.id)
      useSimulation.getState().updatePlan(result.plan)
      setChoosing(false)
      return [`${character.name} sekarang ${roleLabel(current)}; angka engine dihitung ulang untuk skenario ini.`, ...result.notes].join(' ')
    })

  const remove = (character: LibraryCharacter) => {
    if (!window.confirm(`Hapus ${character.name} dari pustaka? Ini tidak bisa dibatalkan.`)) return
    void run(async () => {
      await deleteCharacter(character.id)
      setLibrary((all) => all.filter((c) => c.id !== character.id))
      return `${character.name} dihapus dari pustaka.`
    })
  }

  const downloadAll = () => {
    const text = personas.map((p) => personaMarkdown(p, roleLabel(p))).join('\n---\n\n')
    downloadText(`persona-${fileName(plan.place ?? 'skenario')}.md`, `# Persona: ${plan.profile.main_question}\n\n${text}`)
  }

  return (
    <div className="personas" role="dialog" aria-label="Cek persona sebelum simulasi">
      <header className="personas-head">
        <div>
          <h2>Cek persona</h2>
          <p className="personas-question">{plan.profile.main_question}</p>
          <p className="note">
            {personas.length} orang{plan.place ? ` di ${plan.place}` : ''}. AI menulis watak tiap orang; keteguhan, pengaruh, keaktifan,
            dan condong diubah menjadi angka engine dengan rumus tetap (lihat panel kanan).
          </p>
          {plan.carried && (
            <p className="note">
              Orang dan tempatnya diambil dari skenario sebelumnya (proyek ini atau proyek lain yang dipilih). Watak tetap; yang ditulis ulang hanya hal yang
              dipedulikan tiap orang, dan opini awal dihitung lagi dari sikap kelompok di skenario ini.
            </p>
          )}
        </div>
        <div className="personas-actions">
          <button type="button" onClick={() => useSimulation.getState().closeReview()} disabled={busy}>
            Kembali
          </button>
          <label className="file-button">
            <input type="file" accept=".md,text/markdown,text/plain" multiple onChange={upload} disabled={busy} />
            Unggah .md
          </label>
          <button type="button" onClick={downloadAll}>
            Unduh semua .md
          </button>
          <button type="button" className="primary" onClick={() => launchPlan(review)} disabled={busy}>
            Mulai simulasi
          </button>
        </div>
      </header>
      {message && (
        <p className={message.error ? 'error' : 'personas-message'} role="status">
          {message.text}
        </p>
      )}
      {notes.length > 0 && (
        <ul className="personas-notes">
          {notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      <div className="personas-body">
        <div className="personas-groups">
          {roles.map((role) => (
            <RoleGroup
              key={role.role_id}
              role={role}
              personas={personas}
              current={current}
              onPick={(p) => {
                setPicked(personas.indexOf(p))
                setChoosing(false)
              }}
            />
          ))}
        </div>
        {current && (
          <div className="personas-side">
            <PersonaDetail persona={current} roleLabel={roleLabel(current)}>
              <button type="button" onClick={save} disabled={busy}>
                Simpan ke pustaka
              </button>
              <button type="button" onClick={() => setChoosing(!choosing)} aria-expanded={choosing} disabled={busy}>
                {choosing ? 'Tutup pustaka' : 'Ganti dari pustaka'}
              </button>
            </PersonaDetail>
            {choosing && <LibraryPicker library={library} target={current} busy={busy} onUse={use} onRemove={remove} />}
          </div>
        )}
      </div>
    </div>
  )
}

function RoleGroup(props: { role: PlanRole; personas: AgentPersona[]; current?: AgentPersona; onPick: (p: AgentPersona) => void }) {
  const { role, personas, current, onPick } = props
  const members = personas.filter((p) => p.role_id === role.role_id)
  return (
    <section>
      <h3>
        {role.label} · {members.length} orang <span>sikap kelompok {stanceText(role.impact * 60)}</span>
      </h3>
      <ul className="persona-cards">
        {members.map((p) => (
          <li key={p.name}>
            <button type="button" className={p === current ? 'selected' : ''} onClick={() => onPick(p)} aria-pressed={p === current}>
              <strong>{p.name}</strong>
              {p.from_prompt && <span className="badge">dari prompt</span>}
              {p.from_library && <span className="badge library">dari pustaka</span>}
              <span className="traits">{p.traits.join(', ')}</span>
              <span className={`score ${stanceText(p.engine.initial_score)}`}>opini awal {p.engine.initial_score}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

function PersonaDetail({ persona: p, roleLabel, children }: { persona: AgentPersona; roleLabel: string; children: ReactNode }) {
  const markdown = personaMarkdown(p, roleLabel)
  return (
    <article className="persona-detail" aria-label={`Persona ${p.name}`}>
      <div className="persona-detail-head">
        <div>
          <h3>{p.name}</h3>
          <div className="note">
            {roleLabel} · umur {p.age}
            {p.from_prompt && ` · dari prompt: "${p.prompt_note}"`}
            {p.from_library && ' · dari pustaka'}
          </div>
        </div>
        <button type="button" onClick={() => downloadText(`${fileName(p.name)}.md`, markdown)}>
          Unduh .md
        </button>
      </div>
      <div className="persona-detail-actions">{children}</div>
      <dl>
        <dt>Latar</dt>
        <dd>{p.background}</dd>
        <dt>Sifat</dt>
        <dd>{p.traits.join(', ')}</dd>
        <dt>Cara bicara</dt>
        <dd>{p.speech}</dd>
        <dt>Yang dipedulikan</dt>
        <dd>{p.worry}</dd>
        <dt>Condong</dt>
        <dd>{LEANING_LABEL[p.leaning]}</dd>
      </dl>
      <h4>Angka engine</h4>
      <ul className="engine-lines">
        {engineLines(p).map((l) => (
          <li key={l.label}>
            <span>{l.label}</span>
            <strong>{l.value}</strong>
            <small>{l.detail}</small>
          </li>
        ))}
      </ul>
      <details>
        <summary>Lihat sebagai .md</summary>
        <pre>{markdown}</pre>
      </details>
    </article>
  )
}

function LibraryPicker(props: {
  library: LibraryCharacter[]
  target: AgentPersona
  busy: boolean
  onUse: (c: LibraryCharacter) => void
  onRemove: (c: LibraryCharacter) => void
}) {
  const { library, target, busy, onUse, onRemove } = props
  return (
    <section className="library" aria-label="Pustaka karakter">
      <h4>Pustaka karakter</h4>
      <p className="note">
        Karakter yang dipakai menggantikan {target.name} di peran yang sama. Watak dan level sifatnya tetap; opini awal dihitung ulang dari sikap
        peran di skenario ini, dan hal yang ia pedulikan ditulis ulang untuk topik ini.
      </p>
      {library.length === 0 ? (
        <p className="note">Pustaka masih kosong. Simpan persona dengan "Simpan ke pustaka", atau unggah file .md.</p>
      ) : (
        <ul>
          {library.map((c) => (
            <li key={c.id}>
              <div>
                <strong>{c.name}</strong> <span className="note">dulu {c.source_role} · umur {c.age}</span>
                <div className="traits">{c.traits.join(', ')}</div>
                <div className="note">
                  teguh {LEVEL_LABEL[c.stubbornness]} · pengaruh {LEVEL_LABEL[c.influence]} · aktif {LEVEL_LABEL[c.activity]} ·{' '}
                  {LEANING_LABEL[c.leaning]}
                </div>
              </div>
              <div className="library-actions">
                <button type="button" onClick={() => onUse(c)} disabled={busy || c.name === target.name}>
                  Pakai
                </button>
                <button type="button" className="danger" onClick={() => onRemove(c)} disabled={busy}>
                  Hapus
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
