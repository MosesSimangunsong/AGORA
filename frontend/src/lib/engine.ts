import { Director } from './director'
import { useSimulation } from '../store'
import type { DemoProfile, EngineEvent, EngineReport, EngineRun } from '../types'

// Menyambung ke stream SSE engine (/api/demo/stream): satu event `run` (profil + 50 agen),
// lalu satu `sim` per event, lalu `done` (laporan). Sambung ulang otomatis oleh EventSource memakai
// Last-Event-ID, dan sutradara melewati event yang sudah pernah diterima (sequence_no).

let current: { source: EventSource; director: Director } | null = null

export async function fetchProfiles(): Promise<DemoProfile[]> {
  const res = await fetch('/api/demo/profiles')
  if (!res.ok) throw new Error(`Gagal memuat profil (${res.status})`)
  return (await res.json()) as DemoProfile[]
}

export function stopEngine() {
  current?.source.close()
  current?.director.stop()
  current = null
}

export function startEngine(profile: string, seed: number = Math.floor(Math.random() * 1_000_000)) {
  open(`/api/demo/stream?profile=${encodeURIComponent(profile)}&seed=${seed}`, false)
  return seed
}

/** Engine agen: prompt -> skenario (LLM) -> agen memutuskan lewat LLM. */
export function startAgents(prompt: string, seed: number = Math.floor(Math.random() * 1_000_000)) {
  open(`/api/agents/stream?prompt=${encodeURIComponent(prompt)}&seed=${seed}`, true)
  return seed
}

function open(url: string, agents: boolean) {
  stopEngine()
  const director = new Director()
  const source = new EventSource(url)
  current = { source, director }
  const fail = (text: string) => {
    source.close()
    director.stop()
    useSimulation.getState().setError(text)
  }

  source.addEventListener('run', (e) => {
    useSimulation.getState().loadRun(JSON.parse((e as MessageEvent).data) as EngineRun)
  })
  source.addEventListener('status', (e) => useSimulation.getState().setStatus(JSON.parse((e as MessageEvent).data).text))
  source.addEventListener('failed', (e) => fail(JSON.parse((e as MessageEvent).data).text))
  source.addEventListener('sim', (e) => director.enqueue(JSON.parse((e as MessageEvent).data) as EngineEvent))
  source.addEventListener('done', (e) => {
    const { report } = JSON.parse((e as MessageEvent).data) as { report: EngineReport }
    useSimulation.getState().setStatus('')
    director.finish(() => useSimulation.getState().finish(report))
    source.close() // stream selesai; tanpa ini EventSource menyambung ulang dan menjalankan run lagi
  })
  source.onerror = () => {
    if (useSimulation.getState().report) return
    // Engine agen tidak boleh tersambung ulang otomatis: setiap sambungan menjalankan ulang semua panggilan LLM.
    if (agents) fail('Koneksi ke engine agen terputus. Jalankan ulang skenario.')
    else if (source.readyState === EventSource.CLOSED) {
      useSimulation.getState().setError('Tidak bisa terhubung ke backend. Pastikan backend sudah berjalan (npm run dev).')
    }
  }
}
