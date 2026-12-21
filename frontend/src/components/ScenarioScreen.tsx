import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react'
import { useSimulation } from '../store'
import { fetchProfiles, preparePlan, scanPhoto, startEngine } from '../lib/engine'
import { deletePlace, describePlace, fetchPlaces, saveScannedPlace } from '../lib/places'
import {
  createProject,
  deleteProject,
  fetchProject,
  fetchProjects,
  nameFromPrompt,
  rememberView,
  renameProject,
  savedView,
  type Project,
  type ProjectDetail,
  type ProjectView,
} from '../lib/projects'
import type { DemoProfile, Layout, SavedPlace, ScanResult } from '../types'
import { ProjectSidebar } from './ProjectSidebar'
import { ProjectHistory } from './ProjectHistory'
import { RunResultView } from './RunResultView'
import { CompareView } from './CompareView'
import { ScanCard } from './ScanCard'

// Layar awal: proyek di kiri (seperti daftar chat); di proyek yang dibuka, kotak prompt lalu riwayat skenario yang bisa
// dibuka lagi (laporan, putar ulang 3D, log). Prompt -> engine agen (LLM menyusun skenario dan tempat, agen memutuskan
// sendiri). Orang dan tempat skenario terakhir proyek mana pun bisa dipakai lagi. Profil siap pakai tetap bisa dijalankan.
const DEFAULT_PROMPT = 'Bagaimana jika sepeda motor dilarang masuk area kampus mulai semester depan?'
const PHOTO_MAX_SIDE = 1024

/** Foto dikecilkan di browser (sisi terpanjang 1024 px, JPEG) sebelum dikirim, supaya ringan untuk backend dan AI. */
function shrinkPhoto(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file)
    const img = new Image()
    img.onload = () => {
      const scale = Math.min(1, PHOTO_MAX_SIDE / Math.max(img.width, img.height))
      const canvas = document.createElement('canvas')
      canvas.width = Math.round(img.width * scale)
      canvas.height = Math.round(img.height * scale)
      canvas.getContext('2d')!.drawImage(img, 0, 0, canvas.width, canvas.height)
      URL.revokeObjectURL(url)
      resolve(canvas.toDataURL('image/jpeg', 0.82))
    }
    img.onerror = () => {
      URL.revokeObjectURL(url)
      reject(new Error('File itu bukan gambar yang bisa dibaca.'))
    }
    img.src = url
  })
}

// Sama dengan backend/app/population.py POPULATION_MIN dan POPULATION_MAX.
const AGENTS_MIN = 10
const AGENTS_MAX = 50

export function ScenarioScreen() {
  const [view, setView] = useState<ProjectView>(savedView)
  const [projects, setProjects] = useState<Project[]>([])
  const [projectsError, setProjectsError] = useState('')
  const [detail, setDetail] = useState<ProjectDetail | null>(null)
  // Proyek asal orang dan tempat (skenario terakhirnya); null: AI menyusun orang dan tempat baru dari prompt.
  const [cast, setCast] = useState<number | null>(null)
  const [openRun, setOpenRun] = useState<number | null>(null) // skenario riwayat yang sedang dibuka hasilnya
  const [picked, setPicked] = useState<number[]>([]) // skenario yang dicentang untuk dibandingkan
  const [comparing, setComparing] = useState<number[] | null>(null) // perbandingan yang sedang dibuka
  const [prompt, setPrompt] = useState(() => (savedView() === null ? DEFAULT_PROMPT : ''))
  const [promptError, setPromptError] = useState('')
  const [profiles, setProfiles] = useState<DemoProfile[]>([])
  const [selected, setSelected] = useState('')
  const [loadError, setLoadError] = useState('')
  const [photo, setPhoto] = useState<string | null>(null)
  const [photoError, setPhotoError] = useState('')
  const [scan, setScan] = useState<ScanResult | null>(null)
  const [layout, setLayout] = useState<Layout | null>(null)
  const [scanning, setScanning] = useState(false)
  const [agents, setAgents] = useState('') // kosong: AI memilih jumlah agen
  const [suggested, setSuggested] = useState<number | null>(null) // saran dari foto; tidak mengalahkan jumlah di prompt
  const [planning, setPlanning] = useState(false) // skenario dan persona sedang disusun
  const [places, setPlaces] = useState<SavedPlace[]>([])
  const [placeId, setPlaceId] = useState<number | null>(null) // tempat dari pustaka; menggantikan foto
  const [placeMessage, setPlaceMessage] = useState('')
  const place = places.find((p) => p.id === placeId) ?? null
  const project = view !== null && view !== 'none' && detail?.project.id === view ? detail.project : null
  const base = project?.base ?? null
  const casts = projects.filter((p) => p.id !== null && p.base) // orang dan tempat yang bisa dipakai lagi, dari proyek mana pun
  const donor = casts.find((p) => p.id === cast) ?? null
  const carrying = donor !== null

  const loadProjects = () =>
    fetchProjects()
      .then((list) => {
        setProjects(list)
        setProjectsError('')
      })
      .catch((e: Error) => setProjectsError(e.message))

  useEffect(() => {
    rememberView(view)
    if (view === null) {
      setDetail(null)
      return
    }
    let live = true
    fetchProject(view === 'none' ? null : view)
      .then((d) => {
        if (!live) return
        setDetail(d)
        setCast(d.project.base ? d.project.id : null) // bawaan: orang dan tempat skenario terakhir proyek ini
      })
      .catch(() => {
        if (!live) return
        setDetail(null)
        setView(null) // proyek sudah dihapus: kembali ke proyek baru
      })
    return () => {
      live = false
    }
  }, [view])

  const openView = (next: ProjectView) => {
    setPromptError('')
    setCast(null)
    setOpenRun(null)
    setPicked([])
    setComparing(null)
    setPrompt(next === null ? DEFAULT_PROMPT : '')
    setView(next)
  }

  const rename = (id: number, name: string) =>
    renameProject(id, name).then((renamed) => {
      setProjects((list) => list.map((p) => (p.id === id ? { ...p, name: renamed.name } : p)))
      setDetail((d) => (d && d.project.id === id ? { ...d, project: { ...d.project, name: renamed.name } } : d))
    })

  const removeProject = (target: Project) => {
    if (target.id === null) return
    if (!window.confirm(`Hapus proyek "${target.name}"? Skenarionya tidak hilang, hanya pindah ke "Tanpa proyek".`)) return
    deleteProject(target.id)
      .then(() => {
        openView(null)
        return loadProjects()
      })
      .catch((err: Error) => setProjectsError(err.message))
  }

  useEffect(() => {
    fetchProfiles()
      .then((list) => {
        setProfiles(list)
        setSelected(list[0]?.id ?? '')
      })
      .catch((e: Error) => setLoadError(`${e.message}. Pastikan backend berjalan (npm run dev).`))
    fetchPlaces()
      .then(setPlaces)
      .catch(() => setPlaces([])) // gagal memuat pustaka tempat tidak menghalangi membuat skenario
    loadProjects()
  }, [])

  const submitPrompt = (e: FormEvent) => {
    e.preventDefault()
    const text = prompt.trim()
    if (text.length < 5 || text.length > 500) {
      setPromptError('Tulis skenario antara 5 dan 500 karakter.')
      return
    }
    if (!carrying && !place && layout && Object.values(layout.zones).some((zone) => !zone.label.trim())) {
      setPromptError('Setiap zona hasil scan perlu label.')
      return
    }
    if (scanning && !place && !carrying) {
      setPromptError('Tunggu sebentar, foto masih dipindai.')
      return
    }
    const count = !carrying && agents.trim() ? Number(agents) : null
    if (count !== null && !(Number.isInteger(count) && count >= AGENTS_MIN && count <= AGENTS_MAX)) {
      setPromptError(`Jumlah agen harus bilangan bulat ${AGENTS_MIN} sampai ${AGENTS_MAX}, atau kosongkan agar AI memilih.`)
      return
    }
    if (planning) return
    // Denah hasil scan (yang mungkin sudah diedit) lebih tepat daripada foto mentah; foto dipakai bila scan gagal.
    const agentsHint = count === null ? suggested : null
    setPlanning(true)
    // Skenario pertama tanpa proyek membuat proyek baru, dinamai dari prompt-nya (seperti judul chat).
    const target =
      typeof view === 'number'
        ? Promise.resolve(view)
        : createProject(nameFromPrompt(text)).then((created) => {
            setView(created.id)
            loadProjects()
            return created.id as number
          })
    target
      .then((projectId) =>
        preparePlan(
          text,
          carrying
            ? { projectId, carryFrom: donor.id }
            : place
              ? { placeId: place.id, agents: count, projectId }
              : layout
                ? { layout, agents: count, agentsHint, projectId }
                : { image: photo, agents: count, agentsHint, projectId },
        ),
      )
      .then((plan) =>
        useSimulation.getState().openReview({
          plan,
          prompt: text,
          seed: Math.floor(Math.random() * 1_000_000),
        }),
      )
      .catch((err: Error) => setPromptError(err.message))
      .finally(() => setPlanning(false))
  }

  const runScan = (image: string) => {
    setScanning(true)
    setPhotoError('')
    setScan(null)
    setSuggested(null)
    setLayout(null)
    scanPhoto(image)
      .then((result) => {
        setScan(result)
        setLayout(result.layout)
        // Saran jumlah orang dari foto tidak mengisi kolom: kolom hanya untuk angka wajib yang diketik pengguna.
        setSuggested(result.population ?? null)
      })
      .catch((err: Error) => setPhotoError(`${err.message} Foto tetap bisa dipakai langsung saat membuat skenario.`))
      .finally(() => setScanning(false))
  }

  const pickPhoto = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setPhotoError('')
    setPlaceId(null) // foto baru berarti tempat baru, bukan tempat dari pustaka
    shrinkPhoto(file)
      .then((image) => {
        setPhoto(image)
        runScan(image)
      })
      .catch((err: Error) => setPhotoError(err.message))
  }

  const removePhoto = () => {
    setPhoto(null)
    setScan(null)
    setSuggested(null)
    setLayout(null)
    setPhotoError('')
  }

  const pickPlace = (value: string) => {
    setPlaceMessage('')
    setPromptError('')
    if (!value) {
      setPlaceId(null)
      return
    }
    removePhoto() // tempat dari pustaka menggantikan foto dan denah hasil scan
    setPlaceId(Number(value))
  }

  const saveScan = () => {
    if (!layout) return
    if (Object.values(layout.zones).some((zone) => !zone.label.trim())) {
      setPlaceMessage('Setiap zona hasil scan perlu label sebelum disimpan.')
      return
    }
    saveScannedPlace(layout)
      .then(({ place: saved }) => {
        setPlaces((list) => [saved, ...list.filter((p) => p.id !== saved.id)])
        setPlaceMessage(`Denah "${saved.name}" tersimpan di pustaka tempat.`)
      })
      .catch((err: Error) => setPlaceMessage(err.message))
  }

  const removePlace = (target: SavedPlace) => {
    if (!window.confirm(`Hapus tempat "${target.name}" dari pustaka?`)) return
    deletePlace(target.id)
      .then(() => {
        setPlaces((list) => list.filter((p) => p.id !== target.id))
        setPlaceId(null)
        setPlaceMessage(`Tempat "${target.name}" dihapus dari pustaka.`)
      })
      .catch((err: Error) => setPlaceMessage(err.message))
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const profile = profiles.find((p) => p.id === selected)
    if (!profile) return
    useSimulation.getState().begin(profile.main_question)
    startEngine(profile.id)
  }

  // Riwayat proyek sebelumnya tidak ditampilkan selama riwayat proyek yang baru dibuka masih dimuat.
  const runs = detail && detail.project.id === (view === 'none' ? null : view) ? detail.runs : []
  return (
    <div className="chat-screen studio">
      <ProjectSidebar
        projects={projects}
        view={view}
        onOpen={openView}
        onRename={rename}
        onDelete={removeProject}
        error={projectsError}
        runs={runs}
        openRun={openRun}
        onOpenRun={(id) => {
          setComparing(null)
          setOpenRun(id)
        }}
      />
      <main className={view === null ? 'studio-main' : 'studio-main top'}>
        {project ? (
          <header className="project-head">
            <h1>{project.name}</h1>
            {base && (
              <p className="note">
                {base.population} orang{base.place ? ` di ${base.place}` : ''}:{' '}
                {base.roles.map((r) => `${r.count} ${r.label.toLowerCase()}`).join(', ')}.
              </p>
            )}
          </header>
        ) : view === 'none' ? (
          <header className="project-head">
            <h1>Tanpa proyek</h1>
            <p className="note">Run sebelum ada proyek. Skenario yang kamu tulis di sini menjadi proyek baru.</p>
          </header>
        ) : (
          <>
            <h1>AGORA</h1>
            <p className="subtitle">
              Tulis skenario, lalu tonton 10-50 agen sintetis memutuskan sendiri, berdiskusi, dan berubah sikap selama 5 ronde.
            </p>
          </>
        )}
        {/* Hasil satu skenario dibuka: kotak prompt disembunyikan, seperti membuka satu chat. */}
        {openRun === null && comparing === null && (
          <>
            <form onSubmit={submitPrompt} className="chat-form">
              <input
                aria-label="Skenario dalam bahasa biasa"
                placeholder={base ? 'Tulis skenario lanjutan, misalnya: kalau naiknya hanya setengahnya?' : 'Tulis skenario'}
                aria-invalid={!!promptError}
                aria-describedby="prompt-help"
                value={prompt}
                maxLength={500}
                onChange={(e) => {
                  setPrompt(e.target.value)
                  setPromptError('')
                }}
              />
              {!carrying && (
                <input
                  className="agents-input"
                  type="number"
                  inputMode="numeric"
                  min={AGENTS_MIN}
                  max={AGENTS_MAX}
                  placeholder={suggested ? `Agen: AI (foto ±${suggested})` : 'Agen: AI'}
                  title={`Jumlah agen ${AGENTS_MIN}-${AGENTS_MAX}. Kosongkan agar AI memilih sesuai besar tempat.`}
                  aria-label={`Jumlah agen (${AGENTS_MIN}-${AGENTS_MAX}), kosongkan agar AI memilih`}
                  value={agents}
                  onChange={(e) => {
                    setAgents(e.target.value)
                    setPromptError('')
                  }}
                />
              )}
              <button type="submit" disabled={planning}>
                {planning ? 'Menyusun...' : 'Buat skenario'}
              </button>
            </form>
            {casts.length > 0 && (
              <div className="place-row cast-row">
                <label>
                  Orang dan tempat
                  <select value={cast ?? ''} onChange={(e) => setCast(e.target.value ? Number(e.target.value) : null)}>
                    <option value="">Baru: AI menyusun dari prompt</option>
                    {casts.map((p) => (
                      <option key={p.id} value={p.id ?? ''}>
                        {p.name}
                        {p.id === view ? ' (proyek ini)' : ''}: {p.base?.population} orang{p.base?.place ? ` di ${p.base.place}` : ''}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            )}
            {!carrying && (
              <>
                <div className="photo-row">
                  <label className="photo-pick">
                    <input type="file" accept="image/jpeg,image/png,image/webp" onChange={pickPhoto} />
                    {photo ? 'Ganti foto tempat' : 'Lampirkan foto tempat (opsional)'}
                  </label>
                  {photo && !scan && (
                    <>
                      <img className="photo-thumb" src={photo} alt="Foto tempat yang akan dibaca AI" />
                      {scanning && (
                        <span className="note" role="status">
                          Memindai foto: mencari zona, benda, dan warna...
                        </span>
                      )}
                      {!scanning && (
                        <button type="button" className="photo-remove" onClick={() => runScan(photo)}>
                          Pindai lagi
                        </button>
                      )}
                      <button type="button" className="photo-remove" onClick={removePhoto}>
                        Hapus foto
                      </button>
                    </>
                  )}
                </div>
                {photoError && <p className="error">{photoError}</p>}
                {places.length > 0 && (
                  <div className="place-row">
                    <label>
                      Tempat tersimpan
                      <select value={placeId ?? ''} onChange={(e) => pickPlace(e.target.value)}>
                        <option value="">Tidak dipakai, AI merancang tempat baru</option>
                        {places.map((p) => (
                          <option key={p.id} value={p.id}>
                            {p.name}
                          </option>
                        ))}
                      </select>
                    </label>
                    {place && (
                      <>
                        <span className="note">{describePlace(place)}</span>
                        <button type="button" className="photo-remove" onClick={() => removePlace(place)}>
                          Hapus dari pustaka
                        </button>
                      </>
                    )}
                  </div>
                )}
                {placeMessage && (
                  <p className="note" role="status">
                    {placeMessage}
                  </p>
                )}
                {photo && scan && layout && (
                  <ScanCard
                    photo={photo}
                    summary={scan.summary}
                    layout={layout}
                    options={scan.options}
                    onChange={setLayout}
                    onRescan={() => runScan(photo)}
                    onRemove={removePhoto}
                    onSave={saveScan}
                  />
                )}
              </>
            )}
            {planning && (
              <p className="note" role="status">
                AI sedang menyusun skenario, tempat, dan persona tiap orang. Persona bisa dicek sebelum simulasi dimulai.
              </p>
            )}
            <p id="prompt-help" className={promptError ? 'error' : 'note'}>
              {promptError ||
                (donor
                  ? `Orang dan tempat dari skenario terakhir "${donor.name}": ${donor.base?.roles.map((r) => `${r.count} ${r.label.toLowerCase()}`).join(', ')}. ` +
                    'AI hanya menyusun ulang pertanyaan, sikap tiap kelompok, dan argumennya dari prompt ini; watak, jumlah, dan tempatnya sama, dan opini mulai dari awal lagi.'
                  : (place
                      ? `Map dibangun dari tempat tersimpan "${place.name}"${
                          place.world_seed === null
                            ? ''
                            : place.population
                              ? ` dengan susunan benda yang sama bila jumlah agennya ${place.population} (jumlah lain membuat ruangannya ikut membesar atau mengecil)`
                              : ' dengan susunan benda yang sama'
                        }; AI hanya menyusun skenario dari teks, tanpa merancang tempat lagi.`
                      : layout
                        ? 'Map dibangun dari denah hasil scan di bawah (betulkan dulu bila ada yang keliru), lalu AI menyusun skenario dari teks.'
                        : photo
                          ? 'AI membaca foto untuk membangun tempatnya (ruangan atau luar ruangan, warna, dan perabot), lalu menyusun skenario dari teks.'
                          : 'Tulis kebijakan atau kejadian apa saja. AI merancang tempatnya sendiri sesuai situasi (luar ruangan atau di dalam ruangan), lalu map dibangun otomatis.') +
                    ` Jumlah agen: ketik ${AGENTS_MIN}-${AGENTS_MAX} di kotak samping, atau kosongkan agar AI memilih (kafe kecil sekitar 10-20, kantor 20-35, desa 40-50). Ruangan ikut mengecil untuk sedikit agen.`)}
            </p>
          </>
        )}
        {openRun !== null ? (
          <RunResultView runId={openRun} onBack={() => setOpenRun(null)} />
        ) : comparing !== null ? (
          <CompareView
            runIds={comparing}
            onBack={() => setComparing(null)}
            onOpenRun={(id) => {
              setComparing(null)
              setOpenRun(id)
            }}
          />
        ) : runs.length > 0 ? (
          <ProjectHistory
            runs={runs}
            onOpen={(run) => setOpenRun(run.id)}
            selected={picked}
            onToggle={(id) => setPicked((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]))}
            onCompare={() => setComparing(picked)}
          />
        ) : (
          project && <p className="note">Belum ada skenario yang dijalankan di proyek ini.</p>
        )}
        {view === null && (
          <>
            <p className="note">Atau jalankan skenario siap pakai dengan engine aturan:</p>
            <form onSubmit={submit} className="chat-form">
              <select aria-label="Skenario" value={selected} onChange={(e) => setSelected(e.target.value)} disabled={profiles.length === 0}>
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.main_question}
                  </option>
                ))}
              </select>
              <button type="submit" disabled={!selected}>
                Jalankan
              </button>
            </form>
            {loadError && <p className="error">{loadError}</p>}
          </>
        )}
        <p className="note">Hasil adalah eksplorasi masyarakat sintetis, bukan prediksi perilaku nyata.</p>
      </main>
    </div>
  )
}
