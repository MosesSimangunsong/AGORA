import { useState, type FormEvent } from 'react'
import type { Project, ProjectRun, ProjectView } from '../lib/projects'

interface Props {
  projects: Project[]
  view: ProjectView
  onOpen: (view: ProjectView) => void
  onRename: (id: number, name: string) => Promise<void>
  onDelete: (project: Project) => void
  error: string
  runs: ProjectRun[] // skenario proyek yang sedang dibuka, ditampilkan di bawah namanya
  openRun: number | null
  onOpenRun: (runId: number) => void
}

// Daftar proyek di kiri, seperti daftar chat: proyek baru, buka, ganti nama, hapus.
export function ProjectSidebar({ projects, view, onOpen, onRename, onDelete, error, runs, openRun, onOpenRun }: Props) {
  const [editing, setEditing] = useState<number | null>(null)
  const [name, setName] = useState('')
  const [renameError, setRenameError] = useState('')

  const startRename = (project: Project) => {
    setEditing(project.id)
    setName(project.name)
    setRenameError('')
  }

  const submitRename = (e: FormEvent) => {
    e.preventDefault()
    if (editing === null) return
    if (!name.trim()) {
      setRenameError('Nama proyek tidak boleh kosong.')
      return
    }
    onRename(editing, name.trim())
      .then(() => setEditing(null))
      .catch((err: Error) => setRenameError(err.message))
  }

  return (
    <nav className="projects" aria-label="Proyek">
      <button type="button" className="project-new" onClick={() => onOpen(null)} aria-current={view === null ? 'page' : undefined}>
        + Proyek baru
      </button>
      <p className="projects-title">Proyek</p>
      {error && <p className="error">{error}</p>}
      {projects.length === 0 && !error && <p className="note">Skenario pertamamu otomatis menjadi proyek.</p>}
      <ul>
        {projects.map((project) => {
          const key = project.id ?? 'none'
          const active = view === key
          if (project.id !== null && editing === project.id) {
            return (
              <li key={key}>
                <form onSubmit={submitRename} className="project-rename">
                  <input
                    aria-label="Nama proyek"
                    aria-invalid={!!renameError}
                    value={name}
                    maxLength={80}
                    autoFocus
                    onChange={(e) => {
                      setName(e.target.value)
                      setRenameError('')
                    }}
                    onKeyDown={(e) => e.key === 'Escape' && setEditing(null)}
                  />
                  <button type="submit">Simpan</button>
                  {renameError && <span className="error">{renameError}</span>}
                </form>
              </li>
            )
          }
          return (
            <li key={key} className={active ? 'active' : undefined}>
              <button
                type="button"
                className="project-open"
                onClick={() => onOpen(key)}
                aria-current={active && openRun === null ? 'page' : undefined}
                aria-expanded={active}
              >
                <span className="project-name">{project.name}</span>
                <span className="project-meta">{project.id === null ? `${project.runs} run lama` : `${project.runs ?? 0} skenario`}</span>
              </button>
              {project.id !== null && active && (
                <span className="project-tools">
                  <button type="button" onClick={() => startRename(project)}>
                    Ganti nama
                  </button>
                  <button type="button" className="danger" onClick={() => onDelete(project)}>
                    Hapus
                  </button>
                </span>
              )}
              {active && runs.length > 0 && (
                <ul className="project-runs" aria-label={`Skenario di ${project.name}`}>
                  {[...runs].reverse().map((run) => (
                    <li key={run.id}>
                      <button
                        type="button"
                        className={openRun === run.id ? 'on' : undefined}
                        onClick={() => onOpenRun(run.id)}
                        aria-current={openRun === run.id ? 'page' : undefined}
                        title={run.main_question ?? run.prompt}
                      >
                        {run.main_question ?? run.prompt}
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          )
        })}
      </ul>
    </nav>
  )
}
