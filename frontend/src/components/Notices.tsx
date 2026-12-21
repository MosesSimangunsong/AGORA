import { useEffect, useRef } from 'react'
import { create } from 'zustand'

// Notifikasi dan konfirmasi di kanan atas layar, dipakai untuk setiap aksi simpan dan hapus.
// toast() memberi tahu hasilnya; confirmAction() menggantikan window.confirm dengan kartu yang muncul halus.

type Tone = 'ok' | 'warn' | 'error'

interface Toast {
  id: number
  text: string
  tone: Tone
  leaving: boolean
}

interface Ask {
  title: string
  body: string
  action: string
  danger: boolean
  answer: (yes: boolean) => void
}

const useNotices = create<{ toasts: Toast[]; ask: Ask | null }>(() => ({ toasts: [], ask: null }))
const STAY_MS: Record<Tone, number> = { ok: 3500, warn: 6000, error: 7000 }
const LEAVE_MS = 200
const SHOWN_MAX = 4
let nextId = 1

function dismiss(id: number) {
  useNotices.setState((s) => ({ toasts: s.toasts.map((t) => (t.id === id ? { ...t, leaving: true } : t)) }))
  window.setTimeout(() => useNotices.setState((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })), LEAVE_MS)
}

export function toast(text: string, tone: Tone = 'ok') {
  const id = nextId++
  useNotices.setState((s) => ({ toasts: [...s.toasts, { id, text, tone, leaving: false }].slice(-SHOWN_MAX) }))
  window.setTimeout(() => dismiss(id), STAY_MS[tone])
}

/** Minta konfirmasi; hasilnya true bila pengguna menekan tombol aksi. */
export function confirmAction(options: { title: string; body: string; action: string; danger?: boolean }): Promise<boolean> {
  useNotices.getState().ask?.answer(false) // konfirmasi lama yang belum dijawab dianggap batal
  return new Promise((resolve) => {
    const answer = (yes: boolean) => {
      useNotices.setState({ ask: null })
      resolve(yes)
    }
    useNotices.setState({ ask: { danger: false, ...options, answer } })
  })
}

const ICON: Record<Tone, string> = { ok: '✓', warn: '!', error: '×' }

export function Notices() {
  const { toasts, ask } = useNotices()
  const cancel = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!ask) return
    cancel.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && ask.answer(false)
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [ask])

  return (
    <div className="notices">
      {ask && (
        <>
          <div className="notice-backdrop" onClick={() => ask.answer(false)} />
          <div className="notice-confirm" role="alertdialog" aria-modal="true" aria-labelledby="notice-title" aria-describedby="notice-body">
            <h3 id="notice-title">{ask.title}</h3>
            <p id="notice-body">{ask.body}</p>
            <div className="notice-actions">
              <button type="button" ref={cancel} onClick={() => ask.answer(false)}>
                Batal
              </button>
              <button type="button" className={ask.danger ? 'danger' : 'primary'} onClick={() => ask.answer(true)}>
                {ask.action}
              </button>
            </div>
          </div>
        </>
      )}
      <ol className="toasts" aria-live="polite">
        {toasts.map((t) => (
          <li key={t.id} className={`toast ${t.tone}${t.leaving ? ' leaving' : ''}`} role={t.tone === 'error' ? 'alert' : 'status'}>
            <span className="toast-icon" aria-hidden="true">
              {ICON[t.tone]}
            </span>
            <span className="toast-text">{t.text}</span>
            <button type="button" className="toast-close" aria-label="Tutup notifikasi" onClick={() => dismiss(t.id)}>
              ×
            </button>
          </li>
        ))}
      </ol>
    </div>
  )
}
