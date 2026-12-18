import { useState } from 'react'
import { useSimulation } from '../store'
import { launchPlan } from '../lib/engine'
import { LEANING_LABEL, downloadText, engineLines, fileName, personaMarkdown, stanceText } from '../lib/personaText'
import type { AgentPersona, PlanRole } from '../types'

// Cek persona setelah skenario disusun dan sebelum simulasi jalan. Formulir skenario tetap terpasang di bawahnya,
// jadi "Kembali" tidak menghapus prompt, foto, atau denah.
export function PersonaScreen() {
  const review = useSimulation((s) => s.planReview)
  const [picked, setPicked] = useState(0)
  if (!review) return null
  const { plan } = review
  const personas = plan.profile.personas ?? []
  const roles = plan.profile.roles
  const roleOf = (p: AgentPersona) => roles.find((r) => r.role_id === p.role_id)
  const current = personas[Math.min(picked, personas.length - 1)]
  const notes = plan.profile_corrections.filter((c) => c.startsWith('Persona'))

  const downloadAll = () => {
    const text = personas.map((p) => personaMarkdown(p, roleOf(p)?.label ?? p.role_id)).join('\n---\n\n')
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
        </div>
        <div className="personas-actions">
          <button type="button" onClick={() => useSimulation.getState().closeReview()}>
            Kembali
          </button>
          <button type="button" onClick={downloadAll}>
            Unduh semua .md
          </button>
          <button type="button" className="primary" onClick={() => launchPlan(review)}>
            Mulai simulasi
          </button>
        </div>
      </header>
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
            <RoleGroup key={role.role_id} role={role} personas={personas} current={current} onPick={(p) => setPicked(personas.indexOf(p))} />
          ))}
        </div>
        {current && <PersonaDetail persona={current} roleLabel={roleOf(current)?.label ?? current.role_id} />}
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
              <span className="traits">{p.traits.join(', ')}</span>
              <span className={`score ${stanceText(p.engine.initial_score)}`}>opini awal {p.engine.initial_score}</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

function PersonaDetail({ persona: p, roleLabel }: { persona: AgentPersona; roleLabel: string }) {
  const markdown = personaMarkdown(p, roleLabel)
  return (
    <article className="persona-detail" aria-label={`Persona ${p.name}`}>
      <div className="persona-detail-head">
        <div>
          <h3>{p.name}</h3>
          <div className="note">
            {roleLabel} · umur {p.age}
            {p.from_prompt && ` · dari prompt: "${p.prompt_note}"`}
          </div>
        </div>
        <button type="button" onClick={() => downloadText(`${fileName(p.name)}.md`, markdown)}>
          Unduh .md
        </button>
      </div>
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
