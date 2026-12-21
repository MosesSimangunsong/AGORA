import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { Project, ProjectRun, ProjectView } from '../lib/projects'

interface Props {
  projects: Project[]
  view: ProjectView
  naming: boolean // form nama proyek baru sedang terbuka
  onNew: () => void
  onOpen: (view: ProjectView) => void
  onRename: (id: number, name: string) => Promise<void>
  onDelete: (project: Project) => void
  error: string
  runs: ProjectRun[] // skenario proyek yang sedang dibuka, ditampilkan di bawah namanya
  openRun: number | null
  onOpenRun: (runId: number) => void
}

// Daftar proyek di kiri, seperti daftar chat: proyek baru, buka, ganti nama, hapus.
export function ProjectSidebar({ projects, view, naming, onNew, onOpen, onRename, onDelete, error, runs, openRun, onOpenRun }: Props) {
  const [editing, setEditing] = useState<number | null>(null)
  const [name, setName] = useState('')
  const [renameError, setRenameError] = useState('')
  const [menuFor, setMenuFor] = useState<number | null>(null) // proyek yang menu "..."-nya terbuka
  const menu = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (menuFor === null) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !menu.current?.contains(e.target as Node)) setMenuFor(null)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [menuFor])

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
      <button type="button" className="project-new" onClick={onNew} aria-current={naming ? 'page' : undefined}>
        + Proyek baru
      </button>
      <p className="projects-title">Proyek</p>
      {error && <p className="error">{error}</p>}
      {projects.length === 0 && !error && <p className="note">Skenario pertamamu otomatis menjadi proyek.</p>}
      <ul>
        {projects.map((project) => {
          const key = project.id ?? 'none'
          const active = !naming && view === key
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
            <li key={key} className={[active && 'active', menuFor === project.id && 'menu-open'].filter(Boolean).join(' ') || undefined}>
              <div className="project-row">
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
                {project.id !== null && (
                  <div className="project-more" ref={menuFor === project.id ? menu : undefined}>
                    <button
                      type="button"
                      aria-label={`Pilihan untuk ${project.name}`}
                      aria-haspopup="menu"
                      aria-expanded={menuFor === project.id}
                      title="Pilihan"
                      onClick={() => setMenuFor(menuFor === project.id ? null : project.id)}
                    >
                      <svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true">
                        <circle cx="5" cy="12" r="1.7" />
                        <circle cx="12" cy="12" r="1.7" />
                        <circle cx="19" cy="12" r="1.7" />
                      </svg>
                    </button>
                    {menuFor === project.id && (
                      <div className="project-menu" role="menu">
                        <button
                          type="button"
                          role="menuitem"
                          onClick={() => {
                            setMenuFor(null)
                            startRename(project)
                          }}
                        >
                          Ganti nama
                        </button>
                        <hr />
                        <button
                          type="button"
                          role="menuitem"
                          className="danger"
                          onClick={() => {
                            setMenuFor(null)
                            onDelete(project)
                          }}
                        >
                          Hapus
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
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
