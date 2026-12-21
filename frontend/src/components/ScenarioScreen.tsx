import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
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
import { ProjectThread } from './ProjectThread'
import { ScanCard } from './ScanCard'

// Layar awal: proyek di kiri (seperti daftar chat), riwayat skenario proyek yang dibuka, lalu kotak prompt.
// Prompt -> engine agen (LLM menyusun skenario dan tempat, agen memutuskan sendiri). Skenario lanjutan di proyek yang
// sama memakai lagi orang dan tempatnya. Profil siap pakai (backend/examples/*.json) tetap bisa dijalankan.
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
  const [carry, setCarry] = useState(true) // skenario lanjutan memakai orang dan tempat yang sama
  const composer = useRef<HTMLFormElement>(null)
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
  const carrying = !!base && carry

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
      .then((d) => live && setDetail(d))
      .catch(() => {
        if (!live) return
        setDetail(null)
        setView(null) // proyek sudah dihapus: kembali ke proyek baru
      })
    return () => {
      live = false
    }
  }, [view])

  // Seperti chat: setelah riwayat dimuat, kotak prompt (pesan terbaru) yang terlihat.
  useEffect(() => {
    if (detail?.runs.length) composer.current?.scrollIntoView({ block: 'end' })
  }, [detail])

  const openView = (next: ProjectView) => {
    setPromptError('')
    setCarry(true)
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
            ? { projectId, carry: true }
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
      <ProjectSidebar projects={projects} view={view} onOpen={openView} onRename={rename} onDelete={removeProject} error={projectsError} />
      <main className="studio-main">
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
        {runs.length > 0 && <ProjectThread runs={runs} />}
        {project && runs.length === 0 && (
          <p className="note">Belum ada skenario yang dijalankan di proyek ini. Tulis skenario pertamanya di bawah.</p>
        )}
        {base && (
          <label className="carry">
            <input type="checkbox" checked={carry} onChange={(e) => setCarry(e.target.checked)} />
            Pakai orang dan tempat yang sama ({base.population} orang
            {base.place ? ` di ${base.place}` : ''}), supaya hasilnya bisa dibandingkan dengan skenario sebelumnya
          </label>
        )}
        <form onSubmit={submitPrompt} className="chat-form" ref={composer}>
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
            (carrying
              ? 'AI hanya menyusun ulang pertanyaan, sikap tiap kelompok, dan argumennya dari prompt ini. Orang, watak, jumlah, dan tempatnya sama; opini mulai dari awal lagi.'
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
