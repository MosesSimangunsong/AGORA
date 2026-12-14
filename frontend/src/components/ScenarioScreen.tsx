import { useEffect, useState, type ChangeEvent, type FormEvent } from 'react'
import { useSimulation } from '../store'
import { fetchProfiles, scanPhoto, startAgents, startEngine } from '../lib/engine'
import type { DemoProfile, Layout, ScanResult } from '../types'
import { ScanCard } from './ScanCard'

// Layar awal. Prompt -> engine agen (LLM menyusun skenario dan memilih tempat dari katalog map, agen memutuskan sendiri).
// Profil siap pakai (backend/examples/*.json) tetap bisa dijalankan dengan engine aturan.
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

export function ScenarioScreen() {
  const [prompt, setPrompt] = useState(DEFAULT_PROMPT)
  const [promptError, setPromptError] = useState('')
  const [profiles, setProfiles] = useState<DemoProfile[]>([])
  const [selected, setSelected] = useState('')
  const [loadError, setLoadError] = useState('')
  const [photo, setPhoto] = useState<string | null>(null)
  const [photoError, setPhotoError] = useState('')
  const [scan, setScan] = useState<ScanResult | null>(null)
  const [layout, setLayout] = useState<Layout | null>(null)
  const [scanning, setScanning] = useState(false)

  useEffect(() => {
    fetchProfiles()
      .then((list) => {
        setProfiles(list)
        setSelected(list[0]?.id ?? '')
      })
      .catch((e: Error) => setLoadError(`${e.message}. Pastikan backend berjalan (npm run dev).`))
  }, [])

  const submitPrompt = (e: FormEvent) => {
    e.preventDefault()
    const text = prompt.trim()
    if (text.length < 5 || text.length > 500) {
      setPromptError('Tulis skenario antara 5 dan 500 karakter.')
      return
    }
    if (layout && Object.values(layout.zones).some((zone) => !zone.label.trim())) {
      setPromptError('Setiap zona hasil scan perlu label.')
      return
    }
    if (scanning) {
      setPromptError('Tunggu sebentar, foto masih dipindai.')
      return
    }
    useSimulation.getState().begin(text)
    // Denah hasil scan (yang mungkin sudah diedit) lebih tepat daripada foto mentah; foto dipakai bila scan gagal.
    void startAgents(text, layout ? { layout } : { image: photo })
  }

  const runScan = (image: string) => {
    setScanning(true)
    setPhotoError('')
    setScan(null)
    setLayout(null)
    scanPhoto(image)
      .then((result) => {
        setScan(result)
        setLayout(result.layout)
      })
      .catch((err: Error) => setPhotoError(`${err.message} Foto tetap bisa dipakai langsung saat membuat skenario.`))
      .finally(() => setScanning(false))
  }

  const pickPhoto = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setPhotoError('')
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
    setLayout(null)
    setPhotoError('')
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const profile = profiles.find((p) => p.id === selected)
    if (!profile) return
    useSimulation.getState().begin(profile.main_question)
    startEngine(profile.id)
  }

  return (
    <div className="chat-screen">
      <h1>AGORA</h1>
      <p className="subtitle">Tulis skenario, lalu tonton 50 agen sintetis memutuskan sendiri, berdiskusi, dan berubah sikap selama 5 ronde.</p>
      <form onSubmit={submitPrompt} className="chat-form">
        <input
          aria-label="Skenario dalam bahasa biasa"
          aria-invalid={!!promptError}
          aria-describedby="prompt-help"
          value={prompt}
          maxLength={500}
          onChange={(e) => {
            setPrompt(e.target.value)
            setPromptError('')
          }}
        />
        <button type="submit">Buat skenario</button>
      </form>
      <div className="photo-row">
        <label className="photo-pick">
          <input type="file" accept="image/jpeg,image/png,image/webp" onChange={pickPhoto} />
          {photo ? 'Ganti foto tempat' : 'Lampirkan foto tempat (opsional)'}
        </label>
        {photo && !scan && (
          <>
            <img className="photo-thumb" src={photo} alt="Foto tempat yang akan dibaca AI" />
            {scanning && <span className="note" role="status">Memindai foto: mencari zona, benda, dan warna...</span>}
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
      {photo && scan && layout && (
        <ScanCard photo={photo} summary={scan.summary} layout={layout} options={scan.options} onChange={setLayout} onRescan={() => runScan(photo)} onRemove={removePhoto} />
      )}
      <p id="prompt-help" className={promptError ? 'error' : 'note'}>
        {promptError ||
          (layout
            ? 'Map dibangun dari denah hasil scan di bawah (betulkan dulu bila ada yang keliru), lalu AI menyusun skenario dari teks.'
            : photo
            ? 'AI membaca foto untuk membangun tempatnya (ruangan atau luar ruangan, warna, dan perabot), lalu menyusun skenario dari teks.'
            : 'Tulis kebijakan atau kejadian apa saja. AI merancang tempatnya sendiri sesuai situasi (luar ruangan atau di dalam ruangan), lalu map dibangun otomatis.')}
      </p>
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
      <p className="note">Hasil adalah eksplorasi masyarakat sintetis, bukan prediksi perilaku nyata.</p>
    </div>
  )
}
