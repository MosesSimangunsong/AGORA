import { Director } from './director'
import { MAP_THEME, PROCEDURAL_MAP, PROCEDURAL_WORLD, hasMapTheme } from './mapTheme'
import { useSimulation } from '../store'
import type { AgentPlan, DemoProfile, EngineEvent, EngineReport, EngineRun, Layout, ScanResult } from '../types'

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

// Scene plan yang menunggu halaman dimuat ulang dengan map pilihannya. Map hanya bisa dipilih saat halaman
// dimuat (lib/mapTheme.ts), jadi rencana dititipkan di sessionStorage, bukan di URL: dipakai sekali, dan
// refresh biasa tidak menjalankan ulang semua panggilan LLM.
const PENDING_PLAN = 'agora:pending-plan'

interface PendingPlan {
  planId: string
  setting: string
  seed: number
  prompt: string
  replay?: number // putar ulang run tersimpan ini, bukan menjalankan plan
}

/**
 * Engine agen: prompt -> scene plan (LLM menyusun skenario dan memilih tempat) -> map yang tepat dimuat ->
 * agen memutuskan lewat LLM. Bila tempat pilihan berbeda dari map yang terbuka, halaman dimuat ulang ke
 * `?map=<tempat>` dan simulasi dilanjutkan oleh resumePendingPlan().
 */
/** Foto tempat -> ringkasan dan denah per zona dari AI, untuk ditinjau dan diedit pengguna sebelum dipakai. */
export async function scanPhoto(image: string): Promise<ScanResult> {
  let res: Response
  try {
    res = await fetch('/api/agents/scan', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ image }) })
  } catch {
    throw new Error('Tidak bisa terhubung ke backend. Pastikan backend sudah berjalan (npm run dev).')
  }
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new Error(typeof body?.detail === 'string' ? body.detail : `Gagal memindai foto (${res.status}).`)
  return body as ScanResult
}

/**
 * Langkah 1 engine agen: prompt -> scene plan + persona tiap agen. Simulasi belum jalan; persona dicek dulu di
 * PersonaScreen, lalu launchPlan() menjalankannya. Gagal = Error berisi pesan yang bisa ditampilkan.
 *
 * `place.setting`: map Blender bawaan. `place.placeId`: tempat dari pustaka (denah + susunan bendanya). `place.layout`: denah hasil scan yang sudah
 * disetujui (dipakai apa adanya). `place.image`: foto tempat yang dibaca AI sekaligus saat menyusun skenario.
 * Semuanya dikirim lewat POST; foto dan denah karena ukurannya.
 */
export async function preparePlan(
  prompt: string,
  place: {
    image?: string | null
    layout?: Layout | null
    placeId?: number | null
    setting?: string | null
    agents?: number | null
    agentsHint?: number | null
    projectId?: number | null
    carryFrom?: number | null // orang dan tempat dari skenario terakhir proyek ini (boleh proyek lain)
    carryPlace?: boolean // false: hanya orangnya yang dibawa; tempat dari setting/placeId, atau dirancang AI
  } = {},
): Promise<AgentPlan> {
  const {
    image = null,
    layout = null,
    placeId = null,
    setting = null,
    agents = null,
    agentsHint = null,
    projectId = null,
    carryFrom = null,
    carryPlace = true,
  } = place
  // `agents` kosong: AI memilih jumlah agen sesuai besar tempat.
  // `agentsHint` (saran dari foto) hanya petunjuk: jumlah yang disebut prompt tetap menang.
  const count = agents ? { agents } : agentsHint ? { agents_hint: agentsHint } : {}
  let res: Response
  try {
    res =
      image || layout || placeId !== null || setting || projectId !== null
        ? await fetch('/api/agents/plan', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(
              // Skenario lanjutan: orang dan jumlahnya dari skenario terakhir proyek; tempatnya ikut kecuali diganti.
              carryFrom !== null
                ? {
                    prompt,
                    project_id: projectId,
                    carry_from: carryFrom,
                    ...(carryPlace ? {} : { carry_place: false, ...(setting ? { setting } : placeId !== null ? { place_id: placeId } : {}) }),
                  }
                : {
                    prompt,
                    project_id: projectId,
                    ...(setting ? { setting } : placeId !== null ? { place_id: placeId } : layout ? { layout } : { image }),
                    ...count,
                  },
            ),
          })
        : await fetch(`/api/agents/plan?${new URLSearchParams({ prompt, ...(agents ? { agents: String(agents) } : {}) })}`)
  } catch {
    throw new Error('Tidak bisa terhubung ke backend. Pastikan backend sudah berjalan (npm run dev).')
  }
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new Error(typeof body?.detail === 'string' ? body.detail : `Gagal menyusun skenario (${res.status}).`)
  return body as AgentPlan
}

/** Langkah 2: jalankan plan yang personanya sudah dicek. Map lain = halaman dimuat ulang lalu resumePendingPlan(). */
export function launchPlan({ plan, prompt, seed }: { plan: AgentPlan; prompt: string; seed: number }) {
  stopEngine()
  useSimulation.getState().begin(prompt)
  if (plan.setting && moveToMap({ planId: plan.plan_id, setting: plan.setting, seed, prompt }, plan.place)) return
  openPlan(plan.plan_id, seed)
}

/** Putar ulang run tersimpan di dunianya (map dibangun ulang dari denah dan seed run itu), tanpa memanggil AI. */
export function replayRun(run: { id: number; setting: string | null; prompt: string; place: string | null }) {
  stopEngine()
  useSimulation.getState().begin(run.prompt)
  const pending: PendingPlan = { planId: `riwayat-${run.id}`, setting: run.setting ?? '', seed: 0, prompt: run.prompt, replay: run.id }
  if (run.setting && moveToMap(pending, run.place)) return
  openReplay(run.id)
}

/**
 * Muat ulang halaman ke map milik plan (atau run) ini bila belum terbuka; lanjutannya di resumePendingPlan().
 * Map prosedural dibangun dari denahnya, jadi selalu dimuat ulang kecuali dunianya sama. false = sudah di map itu.
 */
function moveToMap(pending: PendingPlan, place: string | null): boolean {
  const procedural = pending.setting === PROCEDURAL_MAP
  const needsReload = procedural ? PROCEDURAL_WORLD !== pending.planId : pending.setting !== MAP_THEME.id && hasMapTheme(pending.setting)
  if (!needsReload) return false
  sessionStorage.setItem(PENDING_PLAN, JSON.stringify(pending))
  useSimulation.getState().setStatus(`Tempat: ${place ?? pending.setting}. ${procedural ? 'Membangun map...' : 'Memuat map...'}`)
  const url = new URL(window.location.href)
  url.searchParams.set('map', pending.setting)
  if (procedural) url.searchParams.set('world', pending.planId)
  else url.searchParams.delete('world')
  window.location.assign(url)
  return true
}

/** Lanjutkan scene plan yang dititipkan sebelum halaman dimuat ulang ke map pilihannya. Dipanggil sekali saat start. */
export function resumePendingPlan(): boolean {
  const raw = sessionStorage.getItem(PENDING_PLAN)
  if (!raw) return false
  sessionStorage.removeItem(PENDING_PLAN)
  let pending: PendingPlan
  try {
    pending = JSON.parse(raw) as PendingPlan
  } catch {
    return false
  }
  // Map gagal berpindah (tema tidak dikenal frontend): jangan jalankan di map yang salah tanpa memberi tahu.
  const wrongWorld = pending.setting === PROCEDURAL_MAP && PROCEDURAL_WORLD !== pending.planId
  if (pending.setting !== MAP_THEME.id || wrongWorld) {
    useSimulation.getState().begin(pending.prompt)
    useSimulation.getState().setError(`Map "${pending.setting}" tidak bisa dimuat. Buat skenario lagi.`)
    return true
  }
  useSimulation.getState().begin(pending.prompt)
  if (pending.replay !== undefined) openReplay(pending.replay)
  else openPlan(pending.planId, pending.seed)
  return true
}

function openPlan(planId: string, seed: number) {
  open(`/api/agents/stream?plan=${encodeURIComponent(planId)}&seed=${seed}`, true)
}

function openReplay(runId: number) {
  open(`/api/agents/runs/${runId}/replay`, true)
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
