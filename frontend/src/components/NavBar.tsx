import { useEffect, useRef, useState } from 'react'

interface Props {
  sidebarOpen: boolean
  onToggleSidebar: () => void
  canBack: boolean
  canForward: boolean
  onBack: () => void
  onForward: () => void
  onHome: () => void
  onNewProject: () => void
}

const Icon = ({ d }: { d: string }) => (
  <svg
    viewBox="0 0 24 24"
    width="18"
    height="18"
    fill="none"
    stroke="currentColor"
    strokeWidth="1.8"
    strokeLinecap="round"
    strokeLinejoin="round"
    aria-hidden="true"
  >
    <path d={d} />
  </svg>
)

// Tombol kiri atas seperti aplikasi Claude: menu, buka/tutup sidebar, mundur dan maju di antara layar yang pernah dibuka.
export function NavBar({ sidebarOpen, onToggleSidebar, canBack, canForward, onBack, onForward, onHome, onNewProject }: Props) {
  const [menu, setMenu] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!menu) return
    const close = (e: MouseEvent | KeyboardEvent) => {
      if (e instanceof KeyboardEvent ? e.key === 'Escape' : !box.current?.contains(e.target as Node)) setMenu(false)
    }
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', close)
    }
  }, [menu])

  const pick = (action: () => void) => {
    setMenu(false)
    action()
  }

  return (
    <div className="nav-bar" ref={box}>
      <button type="button" aria-label="Menu" aria-haspopup="menu" aria-expanded={menu} title="Menu" onClick={() => setMenu((open) => !open)}>
        <Icon d="M4 7h16M4 12h10M4 17h13" />
      </button>
      <button
        type="button"
        aria-label={sidebarOpen ? 'Tutup sidebar' : 'Buka sidebar'}
        aria-pressed={sidebarOpen}
        title={sidebarOpen ? 'Tutup sidebar' : 'Buka sidebar'}
        onClick={onToggleSidebar}
      >
        <Icon d="M5 5h14a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1zM9 5v14" />
      </button>
      <button type="button" aria-label="Mundur" title="Mundur" disabled={!canBack} onClick={onBack}>
        <Icon d="M15 6l-6 6 6 6" />
      </button>
      <button type="button" aria-label="Maju" title="Maju" disabled={!canForward} onClick={onForward}>
        <Icon d="M9 6l6 6-6 6" />
      </button>
      {menu && (
        <div className="nav-menu" role="menu">
          <button type="button" role="menuitem" onClick={() => pick(onHome)}>
            Beranda dan skenario siap pakai
          </button>
          <button type="button" role="menuitem" onClick={() => pick(onNewProject)}>
            Proyek baru
          </button>
        </div>
      )}
    </div>
  )
}
