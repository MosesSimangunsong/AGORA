import { useEffect, useMemo, useState, type ChangeEvent, type FormEvent, type ReactNode } from 'react'
import { useSimulation } from '../store'
import { launchPlan } from '../lib/engine'
import { confirmAction, toast } from './Notices'
import {
  addPerson,
  addRole,
  castCharacter,
  editRole,
  removeRole,
  deleteCharacter,
  editPerson,
  fetchCharacters,
  importMarkdown,
  removePerson,
  saveCharacter,
  type PersonaFields,
} from '../lib/library'
import { LEANING_LABEL, LEVEL_LABEL, downloadText, engineLines, fileName, personaMarkdown, stanceText } from '../lib/personaText'
import type { AgentPersona, LibraryCharacter, PlanRole } from '../types'

const PEOPLE_MIN = 10 // sama dengan POPULATION_MIN di backend
const PEOPLE_MAX = 50 // sama dengan POPULATION_MAX di backend
const GROUPS_MIN = 3
const GROUPS_MAX = 7
const LEVELS = ['low', 'medium', 'high'] as const
// Pilihan sikap kelompok; angkanya role impact (-1 menolak sampai 1 mendukung).
const STANCES = [
  { label: 'sangat mendukung', impact: 0.7 },
  { label: 'mendukung', impact: 0.35 },
  { label: 'netral', impact: 0 },
  { label: 'menolak', impact: -0.35 },
  { label: 'sangat menolak', impact: -0.7 },
]
// Jendela pustaka dibuka untuk menambah orang ke sebuah kelompok, atau untuk mengganti orang yang dipilih.
type LibraryTarget = { kind: 'add'; roleId: string; label: string } | { kind: 'replace' }

const nearestStance = (impact: number) => STANCES.reduce((a, b) => (Math.abs(b.impact - impact) < Math.abs(a.impact - impact) ? b : a))

// Cek persona setelah skenario disusun dan sebelum simulasi jalan. Formulir skenario tetap terpasang di bawahnya,
// jadi "Kembali" tidak menghapus prompt, foto, atau denah. Setiap orang bisa disunting, dikeluarkan, disimpan ke
// pustaka karakter, atau diganti dengan karakter pustaka; tiap kelompok bisa ditambah orang baru (ditulis AI atau
// dari pustaka), dan kelompok baru bisa dibuat (misalnya Senior developer). Pustaka berlaku untuk semua proyek.
// Hasil setiap aksi muncul sebagai notifikasi di kanan atas; hapus dan keluarkan selalu minta konfirmasi dulu.
export function PersonaScreen() {
  const review = useSimulation((s) => s.planReview)
  const [picked, setPicked] = useState(0)
  const [library, setLibrary] = useState<LibraryCharacter[]>([])
  const [libraryFor, setLibraryFor] = useState<LibraryTarget | null>(null)
  const [savingMany, setSavingMany] = useState(false)
  const [editing, setEditing] = useState(false)
  const [busy, setBusy] = useState(false)
  // Jumlah tiap kelompok saat plan pertama dibuka: dasar peringatan bila pengguna menambah melebihi rencana awal.
  const [origin, setOrigin] = useState<{ planId: string; counts: Record<string, number> } | null>(null)

  useEffect(() => {
    fetchCharacters()
      .then(setLibrary)
      .catch((e: Error) => toast(`Pustaka karakter tidak bisa dimuat: ${e.message}`, 'error'))
  }, [])

  if (review && origin?.planId !== review.plan.plan_id) {
    setOrigin({ planId: review.plan.plan_id, counts: Object.fromEntries(review.plan.profile.roles.map((r) => [r.role_id, r.count])) })
  }
  if (!review) return null
  const { plan } = review
  const personas = plan.profile.personas ?? []
  const roles = plan.profile.roles
  const roleLabel = (p: AgentPersona) => roles.find((r) => r.role_id === p.role_id)?.label ?? p.role_id
  const slot = Math.min(picked, personas.length - 1)
  const current = personas[slot]
  const notes = plan.profile_corrections.filter((c) => c.startsWith('Persona') || c.startsWith('Nama'))

  const planned = (roleId: string) => origin?.counts[roleId]
  const run = async (task: () => Promise<string>) => {
    setBusy(true)
    try {
      const text = await task()
      if (text) toast(text)
    } catch (e) {
      toast(e instanceof Error ? e.message : String(e), 'error')
    } finally {
      setBusy(false)
    }
  }
  const warn = (text: string) => toast(text, 'warn')

  const keep = (character: LibraryCharacter) =>
    setLibrary((all) => [...all.filter((c) => c.id !== character.id), character].sort((a, b) => a.name.localeCompare(b.name)))

  const save = () =>
    run(async () => {
      const { character } = await saveCharacter(current, roleLabel(current))
      keep(character)
      return `${character.name} tersimpan di pustaka karakter.`
    })

  const upload = (e: ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? [])
    e.target.value = ''
    if (files.length === 0) return
    void run(async () => {
      const done: string[] = []
      const failed: string[] = []
      for (const file of files) {
        try {
          const { character } = await importMarkdown(await file.text())
          keep(character)
          done.push(character.name)
        } catch (err) {
          failed.push(`${file.name}: ${err instanceof Error ? err.message : String(err)}`)
        }
      }
      setLibraryFor({ kind: 'replace' })
      if (failed.length) throw new Error([done.length ? `Masuk pustaka: ${done.join(', ')}.` : '', ...failed].filter(Boolean).join(' '))
      return `Masuk pustaka: ${done.join(', ')}. Pilih "Pakai" untuk menaruhnya di posisi ${current.name}.`
    })
  }

  const pick = (index: number) => {
    setPicked(index)
    setLibraryFor(null)
    setEditing(false)
  }

  const applyEdit = (fields: Partial<PersonaFields>) =>
    run(async () => {
      const result = await editPerson(plan.plan_id, slot, fields)
      useSimulation.getState().updatePlan(result.plan)
      setEditing(false)
      return `${fields.name ?? current.name} diperbarui; angka engine dihitung ulang.`
    })

  const add = (roleId: string, character: LibraryCharacter | null) => {
    if (personas.length >= PEOPLE_MAX) return warn(`Jumlah orang sudah maksimal (${PEOPLE_MAX}). Keluarkan seseorang dulu.`)
    void run(async () => {
      const result = await addPerson(plan.plan_id, roleId, character?.id ?? null)
      useSimulation.getState().updatePlan(result.plan)
      pick(result.slot)
      const added = result.plan.profile.personas?.[result.slot]
      const role = result.plan.profile.roles.find((r) => r.role_id === roleId)
      const before = planned(roleId)
      if (role && before !== undefined && role.count > before) {
        warn(`${role.label} sekarang ${role.count} orang, lebih dari ${before} di rencana awal. Hasilnya bisa berbeda dari yang ditulis di prompt.`)
      }
      return [`${added?.name ?? 'Orang baru'} ditambahkan; sekarang ${result.plan.population} orang.`, ...result.notes].join(' ')
    })
  }

  const dismiss = async () => {
    const group = personas.filter((p) => p.role_id === current.role_id).length
    if (group <= 1)
      return warn(`${current.name} satu-satunya ${roleLabel(current)}; setiap kelompok minimal satu orang. Hapus kelompoknya bila tidak dipakai.`)
    if (personas.length <= PEOPLE_MIN) return warn(`Jumlah orang minimal ${PEOPLE_MIN}. Tambah orang lain dulu sebelum mengeluarkan ${current.name}.`)
    const yes = await confirmAction({
      title: `Keluarkan ${current.name}?`,
      body: `${current.name} tidak ikut simulasi ini. Karakter di pustaka tidak terhapus.`,
      action: 'Keluarkan',
      danger: true,
    })
    if (!yes) return
    void run(async () => {
      const result = await removePerson(plan.plan_id, slot)
      useSimulation.getState().updatePlan(result.plan)
      pick(Math.max(0, slot - 1))
      return [...result.notes, `Sekarang ${result.plan.population} orang.`].join(' ')
    })
  }

  const saveMany = (chosen: AgentPersona[]) =>
    run(async () => {
      for (const p of chosen) keep((await saveCharacter(p, roleLabel(p))).character)
      setSavingMany(false)
      return `${chosen.length} orang tersimpan di pustaka karakter; bisa dipakai di proyek mana pun.`
    })

  const use = (character: LibraryCharacter) =>
    run(async () => {
      const result = await castCharacter(plan.plan_id, slot, character.id)
      useSimulation.getState().updatePlan(result.plan)
      setLibraryFor(null)
      return [`${character.name} sekarang ${roleLabel(current)}; angka engine dihitung ulang untuk skenario ini.`, ...result.notes].join(' ')
    })

  const remove = async (character: LibraryCharacter) => {
    const yes = await confirmAction({
      title: `Hapus ${character.name} dari pustaka?`,
      body: 'Karakter ini hilang dari pustaka untuk semua proyek dan tidak bisa dikembalikan. Orang di skenario ini tetap ada.',
      action: 'Hapus',
      danger: true,
    })
    if (!yes) return
    void run(async () => {
      await deleteCharacter(character.id)
      setLibrary((all) => all.filter((c) => c.id !== character.id))
      return `${character.name} dihapus dari pustaka.`
    })
  }

  const newGroup = (group: { label: string; count: number; impact: number; likeRoleId: string }) =>
    run(async () => {
      const result = await addRole(plan.plan_id, group)
      useSimulation.getState().updatePlan(result.plan)
      const first = result.plan.profile.personas?.findIndex((p) => p.role_id === result.role_id) ?? -1
      if (first >= 0) pick(first)
      return [`Kelompok ${group.label} (${group.count} orang) ditambahkan; sekarang ${result.plan.population} orang.`, ...result.notes].join(' ')
    })

  const changeGroup = (role: PlanRole, changes: { label: string; impact: number }) =>
    run(async () => {
      const result = await editRole(plan.plan_id, role.role_id, changes)
      useSimulation.getState().updatePlan(result.plan)
      return `Kelompok ${changes.label} diperbarui; opini awal anggotanya dihitung ulang.`
    })

  const dropGroup = async (role: PlanRole) => {
    if (roles.length <= GROUPS_MIN) return warn(`Skenario butuh minimal ${GROUPS_MIN} kelompok.`)
    if (personas.length - role.count < PEOPLE_MIN) {
      return warn(`Tanpa ${role.label} tinggal ${personas.length - role.count} orang; minimal ${PEOPLE_MIN}. Tambah orang di kelompok lain dulu.`)
    }
    const yes = await confirmAction({
      title: `Hapus kelompok ${role.label}?`,
      body: `${role.count} orang di kelompok ini ikut dikeluarkan dari skenario. Karakter di pustaka tidak terhapus.`,
      action: 'Hapus kelompok',
      danger: true,
    })
    if (!yes) return
    void run(async () => {
      const result = await removeRole(plan.plan_id, role.role_id)
      useSimulation.getState().updatePlan(result.plan)
      pick(0)
      return [...result.notes, `Sekarang ${result.plan.population} orang.`].join(' ')
    })
  }

  const downloadAll = () => {
    const text = personas.map((p) => personaMarkdown(p, roleLabel(p))).join('\n---\n\n')
    downloadText(`persona-${fileName(plan.place ?? 'skenario')}.md`, `# Persona: ${plan.profile.main_question}\n\n${text}`)
  }

  return (
    <div className="personas" role="dialog" aria-label="Cek persona sebelum simulasi">
      <header className="personas-head">
        <div>
          <h2>Cek persona</h2>
          <p className="personas-question">{plan.profile.main_question}</p>
          <p className="note">
            {personas.length} orang{plan.place ? ` di ${plan.place}` : ''}. AI menulis watak tiap orang; keteguhan, pengaruh, keaktifan, dan condong
            diubah menjadi angka engine dengan rumus tetap (lihat panel kanan).
          </p>
          {plan.carried && (
            <p className="note">
              Orang dan tempatnya diambil dari skenario sebelumnya (proyek ini atau proyek lain yang dipilih). Watak tetap; yang ditulis ulang hanya
              hal yang dipedulikan tiap orang, dan opini awal dihitung lagi dari sikap kelompok di skenario ini.
            </p>
          )}
        </div>
        <div className="personas-actions">
          <button type="button" onClick={() => useSimulation.getState().closeReview()} disabled={busy}>
            Kembali
          </button>
          <label className="file-button">
            <input type="file" accept=".md,text/markdown,text/plain" multiple onChange={upload} disabled={busy} />
            Unggah .md
          </label>
          <button type="button" onClick={() => setSavingMany(true)} disabled={busy}>
            Simpan orang ke pustaka
          </button>
          <button type="button" onClick={downloadAll}>
            Unduh semua .md
          </button>
          <button type="button" className="primary" onClick={() => launchPlan(review)} disabled={busy}>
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
            <RoleGroup
              key={role.role_id}
              role={role}
              personas={personas}
              current={current}
              busy={busy}
              full={personas.length >= PEOPLE_MAX}
              onBrowse={() => setLibraryFor({ kind: 'add', roleId: role.role_id, label: role.label })}
              planned={planned(role.role_id)}
              onPick={(p) => pick(personas.indexOf(p))}
              onAdd={(character) => add(role.role_id, character)}
              onChange={(changes) => changeGroup(role, changes)}
              onRemove={() => void dropGroup(role)}
            />
          ))}
          <GroupForm roles={roles} people={personas.length} busy={busy} onAdd={newGroup} />
        </div>
        {current && (
          <div className="personas-side">
            <PersonaDetail
              persona={current}
              roleLabel={roleLabel(current)}
              form={editing ? <PersonaForm persona={current} busy={busy} onSave={applyEdit} onCancel={() => setEditing(false)} /> : null}
            >
              <button type="button" onClick={() => setEditing(!editing)} aria-expanded={editing} disabled={busy}>
                {editing ? 'Batal edit' : 'Edit'}
              </button>
              <button type="button" onClick={save} disabled={busy}>
                Simpan ke pustaka
              </button>
              <button type="button" onClick={() => setLibraryFor({ kind: 'replace' })} disabled={busy}>
                Ganti dari pustaka
              </button>
              <button type="button" className="danger" onClick={() => void dismiss()} disabled={busy}>
                Keluarkan
              </button>
            </PersonaDetail>
          </div>
        )}
      </div>
      {libraryFor && current && (
        <LibraryModal
          title={libraryFor.kind === 'add' ? `Tambah ${libraryFor.label} dari pustaka` : `Ganti ${current.name} dari pustaka`}
          note={
            libraryFor.kind === 'add'
              ? `Karakter yang dipilih masuk kelompok ${libraryFor.label}. Watak dan level sifatnya tetap; opini awal dihitung dari sikap kelompok ini, dan hal yang ia pedulikan ditulis ulang untuk topik ini.`
              : `Karakter yang dipilih menggantikan ${current.name} sebagai ${roleLabel(current)}. Watak dan level sifatnya tetap; opini awal dan hal yang ia pedulikan disesuaikan dengan skenario ini.`
          }
          library={library}
          busy={busy}
          blocked={(c) =>
            libraryFor.kind === 'replace'
              ? c.name === current.name
                ? 'sedang dipakai di posisi ini'
                : null
              : personas.some((p) => p.name === c.name)
                ? 'nama sudah dipakai di skenario ini'
                : null
          }
          onUse={(c) => {
            if (libraryFor.kind === 'add') {
              setLibraryFor(null)
              add(libraryFor.roleId, c)
            } else void use(c)
          }}
          onRemove={(c) => void remove(c)}
          onClose={() => setLibraryFor(null)}
        />
      )}
      {savingMany && (
        <SaveModal
          personas={personas}
          roles={roles}
          saved={new Set(library.map((c) => c.name))}
          busy={busy}
          onSave={(chosen) => void saveMany(chosen)}
          onClose={() => setSavingMany(false)}
        />
      )}
    </div>
  )
}

function RoleGroup(props: {
  role: PlanRole
  personas: AgentPersona[]
  current?: AgentPersona
  busy: boolean
  full: boolean
  planned?: number
  onPick: (p: AgentPersona) => void
  onAdd: (character: LibraryCharacter | null) => void
  onBrowse: () => void
  onChange: (changes: { label: string; impact: number }) => void
  onRemove: () => void
}) {
  const { role, personas, current, busy, full, planned, onPick, onAdd, onBrowse, onChange, onRemove } = props
  const [adding, setAdding] = useState(false)
  const [renaming, setRenaming] = useState(false)
  const [label, setLabel] = useState(role.label)
  const [impact, setImpact] = useState(nearestStance(role.impact).impact)
  const members = personas.filter((p) => p.role_id === role.role_id)
  const over = planned !== undefined && members.length > planned

  const openEdit = () => {
    setLabel(role.label)
    setImpact(nearestStance(role.impact).impact)
    setRenaming(true)
  }
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!label.trim()) return toast('Nama kelompok tidak boleh kosong.', 'warn')
    setRenaming(false)
    onChange({ label: label.trim(), impact })
  }

  return (
    <section className="role-group">
      {renaming ? (
        <form className="role-edit" onSubmit={submit} aria-label={`Ubah kelompok ${role.label}`}>
          <input value={label} maxLength={40} onChange={(e) => setLabel(e.target.value)} aria-label="Nama kelompok" autoFocus />
          <select value={impact} onChange={(e) => setImpact(Number(e.target.value))} aria-label="Sikap kelompok">
            {STANCES.map((s) => (
              <option key={s.impact} value={s.impact}>
                {s.label}
              </option>
            ))}
          </select>
          <button type="button" onClick={() => setRenaming(false)}>
            Batal
          </button>
          <button type="submit" className="primary" disabled={busy}>
            Simpan
          </button>
        </form>
      ) : (
        <div className="role-head">
          <h3>
            {role.label} · {members.length} orang <span>sikap kelompok {stanceText(role.impact * 60)}</span>
            {planned === undefined && <span className="badge">kelompok baru</span>}
            {over && (
              <span className="badge warn" title="Jumlahnya melebihi rencana awal dari prompt">
                +{members.length - planned} dari rencana ({planned})
              </span>
            )}
          </h3>
          <div className="role-tools">
            <button type="button" onClick={openEdit} disabled={busy}>
              Ubah
            </button>
            <button type="button" className="danger" onClick={onRemove} disabled={busy}>
              Hapus kelompok
            </button>
          </div>
        </div>
      )}
      <ul className="persona-cards">
        {members.map((p) => (
          <li key={p.name}>
            <button type="button" className={p === current ? 'selected' : ''} onClick={() => onPick(p)} aria-pressed={p === current}>
              <strong>{p.name}</strong>
              {p.from_prompt && <span className="badge">dari prompt</span>}
              {p.from_library && <span className="badge from-library">dari pustaka</span>}
              <span className="traits">{p.traits.join(', ')}</span>
              <span className={`score ${stanceText(p.engine.initial_score)}`}>opini awal {p.engine.initial_score}</span>
            </button>
          </li>
        ))}
        <li>
          {adding && !full ? (
            <div className="persona-add-menu">
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setAdding(false)
                  onAdd(null)
                }}
              >
                Orang baru (ditulis AI)
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setAdding(false)
                  onBrowse()
                }}
              >
                Dari pustaka (cari nama atau peran)
              </button>
              <button type="button" className="link-button" onClick={() => setAdding(false)}>
                Batal
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="persona-add"
              disabled={busy}
              aria-disabled={full}
              title={full ? `Maksimal ${PEOPLE_MAX} orang` : undefined}
              onClick={() => (full ? onAdd(null) : setAdding(true))}
            >
              + Tambah {role.label}
            </button>
          )}
        </li>
      </ul>
    </section>
  )
}

/** Kartu "+ Kelompok baru": nama, jumlah orang, sikap, dan kelompok contoh yang ditiru kepentingan dan penampilannya. */
function GroupForm(props: {
  roles: PlanRole[]
  people: number
  busy: boolean
  onAdd: (group: { label: string; count: number; impact: number; likeRoleId: string }) => void
}) {
  const { roles, people, busy, onAdd } = props
  const [open, setOpen] = useState(false)
  const [label, setLabel] = useState('')
  const [count, setCount] = useState('2')
  const [impact, setImpact] = useState(0)
  const [like, setLike] = useState('')
  const room = PEOPLE_MAX - people
  const wanted = Number(count)
  const likeRoleId = roles.some((r) => r.role_id === like) ? like : roles[0]?.role_id
  const duplicate = roles.some((r) => r.label.toLowerCase() === label.trim().toLowerCase())
  const problem =
    roles.length >= GROUPS_MAX
      ? `Kelompok sudah maksimal (${GROUPS_MAX}). Hapus satu kelompok dulu.`
      : room < 1
        ? `Jumlah orang sudah maksimal (${PEOPLE_MAX}).`
        : !Number.isInteger(wanted) || wanted < 1
          ? 'Jumlah orang minimal 1.'
          : wanted > room
            ? `Terlalu banyak: sisa tempat hanya ${room} orang (maksimal ${PEOPLE_MAX}).`
            : duplicate
              ? `Kelompok ${label.trim()} sudah ada.`
              : ''

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (!label.trim()) return toast('Isi nama kelompoknya dulu, misalnya Senior developer.', 'warn')
    if (problem) return toast(problem, 'warn')
    setOpen(false)
    setLabel('')
    onAdd({ label: label.trim(), count: wanted, impact, likeRoleId })
  }

  if (!open) {
    return (
      <button type="button" className="group-add" onClick={() => setOpen(true)} disabled={busy}>
        + Kelompok baru
        <small>misalnya Senior developer, dengan jumlah orang dan sikap sendiri</small>
      </button>
    )
  }
  return (
    <form className="group-form" onSubmit={submit} aria-label="Kelompok baru">
      <h3>Kelompok baru</h3>
      <div className="persona-form-row">
        <label>
          Nama kelompok
          <input value={label} maxLength={40} placeholder="Senior developer" onChange={(e) => setLabel(e.target.value)} autoFocus />
        </label>
        <label className="narrow">
          Jumlah
          <input
            type="number"
            min={1}
            max={Math.max(1, room)}
            value={count}
            onChange={(e) => setCount(e.target.value)}
            aria-invalid={wanted > room}
          />
        </label>
      </div>
      <div className="persona-form-row">
        <label>
          Sikap kelompok
          <select value={impact} onChange={(e) => setImpact(Number(e.target.value))}>
            {STANCES.map((s) => (
              <option key={s.impact} value={s.impact}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Mirip kelompok
          <select value={likeRoleId} onChange={(e) => setLike(e.target.value)}>
            {roles.map((r) => (
              <option key={r.role_id} value={r.role_id}>
                {r.label}
              </option>
            ))}
          </select>
        </label>
      </div>
      <p className={problem ? 'group-warning' : 'note'} role={problem ? 'alert' : undefined}>
        {problem ||
          `Kepentingan, penampilan, dan zona mengikuti kelompok contoh; watak tiap orang ditulis AI. Sisa tempat ${room} orang, ${GROUPS_MAX - roles.length} kelompok.`}
      </p>
      <div className="persona-form-actions">
        <button type="button" onClick={() => setOpen(false)}>
          Batal
        </button>
        <button type="submit" className="primary" disabled={busy || !!problem}>
          Tambah kelompok
        </button>
      </div>
    </form>
  )
}

/** Formulir sunting satu orang: watak dan level sifatnya; angka engine dihitung ulang backend dari level ini. */
function PersonaForm(props: { persona: AgentPersona; busy: boolean; onSave: (f: Partial<PersonaFields>) => void; onCancel: () => void }) {
  const { persona: p, busy, onSave, onCancel } = props
  const [form, setForm] = useState({ ...p, traits: p.traits.join(', '), age: String(p.age) })
  const [error, setError] = useState('')
  const set = (field: keyof typeof form) => (e: ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) => {
    setForm((f) => ({ ...f, [field]: e.target.value }))
    setError('')
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const age = Number(form.age)
    if (!form.name.trim()) return setError('Nama tidak boleh kosong.')
    if (!Number.isInteger(age) || age < 17 || age > 80) return setError('Umur harus bilangan bulat 17-80.')
    const traits = form.traits
      .split(',')
      .map((t) => t.trim())
      .filter(Boolean)
    if (traits.length === 0) return setError('Isi minimal satu sifat.')
    onSave({
      name: form.name.trim(),
      age,
      background: form.background,
      traits,
      speech: form.speech,
      worry: form.worry,
      stubbornness: form.stubbornness,
      influence: form.influence,
      activity: form.activity,
      leaning: form.leaning,
    })
  }

  const level = (field: 'stubbornness' | 'influence' | 'activity', label: string) => (
    <label>
      {label}
      <select value={form[field]} onChange={set(field)}>
        {LEVELS.map((l) => (
          <option key={l} value={l}>
            {LEVEL_LABEL[l]}
          </option>
        ))}
      </select>
    </label>
  )

  return (
    <form className="persona-form" onSubmit={submit} aria-label={`Edit ${p.name}`}>
      <div className="persona-form-row">
        <label>
          Nama
          <input value={form.name} maxLength={20} onChange={set('name')} />
        </label>
        <label className="narrow">
          Umur
          <input type="number" min={17} max={80} value={form.age} onChange={set('age')} />
        </label>
      </div>
      <label>
        Latar
        <textarea rows={3} maxLength={200} value={form.background} onChange={set('background')} />
      </label>
      <label>
        Sifat (pisahkan dengan koma, maksimal 4)
        <input value={form.traits} onChange={set('traits')} />
      </label>
      <label>
        Cara bicara
        <input maxLength={120} value={form.speech} onChange={set('speech')} />
      </label>
      <label>
        Yang dipedulikan
        <textarea rows={2} maxLength={150} value={form.worry} onChange={set('worry')} />
      </label>
      <div className="persona-form-row">
        {level('stubbornness', 'Keteguhan')}
        {level('influence', 'Pengaruh')}
        {level('activity', 'Keaktifan')}
      </div>
      <label>
        Condong
        <select value={form.leaning} onChange={set('leaning')}>
          {Object.entries(LEANING_LABEL).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div className="persona-form-actions">
        <button type="button" onClick={onCancel} disabled={busy}>
          Batal
        </button>
        <button type="submit" className="primary" disabled={busy}>
          Simpan perubahan
        </button>
      </div>
    </form>
  )
}

function PersonaDetail(props: { persona: AgentPersona; roleLabel: string; form: ReactNode; children: ReactNode }) {
  const { persona: p, roleLabel, form, children } = props
  const markdown = personaMarkdown(p, roleLabel)
  return (
    <article className="persona-detail" aria-label={`Persona ${p.name}`}>
      <div className="persona-detail-head">
        <div>
          <h3>{p.name}</h3>
          <div className="note">
            {roleLabel} · umur {p.age}
            {p.from_prompt && ` · dari prompt: "${p.prompt_note}"`}
            {p.from_library && ' · dari pustaka'}
          </div>
        </div>
        <button type="button" onClick={() => downloadText(`${fileName(p.name)}.md`, markdown)}>
          Unduh .md
        </button>
      </div>
      <div className="persona-detail-actions">{children}</div>
      {form}
      <dl hidden={!!form}>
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

/** Bingkai jendela kecil di tengah layar: muncul halus, ditutup dengan Esc, klik di luar, atau tombol tutup. */
function Sheet(props: { title: string; onClose: () => void; children: ReactNode; footer?: ReactNode }) {
  const { title, onClose, children, footer } = props
  useEffect(() => {
    // Esc saat kartu konfirmasi terbuka hanya menutup konfirmasinya.
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && !document.querySelector('.notice-confirm') && onClose()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="sheet-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <section className="sheet" role="dialog" aria-modal="true" aria-label={title}>
        <header className="sheet-head">
          <h3>{title}</h3>
          <button type="button" className="sheet-close" aria-label="Tutup" onClick={onClose}>
            ×
          </button>
        </header>
        <div className="sheet-body">{children}</div>
        {footer && <footer className="sheet-foot">{footer}</footer>}
      </section>
    </div>
  )
}

const matches = (query: string, ...texts: string[]) => {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean)
  const haystack = texts.join(' ').toLowerCase()
  return words.every((w) => haystack.includes(w))
}

/** Pustaka karakter dengan pencarian nama, peran asal, atau sifat; dipakai untuk menambah dan mengganti orang. */
function LibraryModal(props: {
  title: string
  note: string
  library: LibraryCharacter[]
  busy: boolean
  blocked: (c: LibraryCharacter) => string | null
  onUse: (c: LibraryCharacter) => void
  onRemove: (c: LibraryCharacter) => void
  onClose: () => void
}) {
  const { title, note, library, busy, blocked, onUse, onRemove, onClose } = props
  const [query, setQuery] = useState('')
  const [role, setRole] = useState<string | null>(null)
  const roles = useMemo(() => [...new Set(library.map((c) => c.source_role).filter(Boolean))].sort(), [library])
  const shown = library.filter((c) => (role === null || c.source_role === role) && matches(query, c.name, c.source_role, c.traits.join(' ')))

  return (
    <Sheet title={title} onClose={onClose}>
      <p className="note">{note}</p>
      <input
        className="sheet-search"
        type="search"
        placeholder="Cari nama, peran, atau sifat, misalnya: developer teliti"
        aria-label="Cari karakter di pustaka"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        autoFocus
      />
      {roles.length > 1 && (
        <div className="sheet-chips" role="group" aria-label="Saring menurut peran asal">
          <button type="button" className={role === null ? 'on' : ''} aria-pressed={role === null} onClick={() => setRole(null)}>
            Semua peran
          </button>
          {roles.map((r) => (
            <button key={r} type="button" className={role === r ? 'on' : ''} aria-pressed={role === r} onClick={() => setRole(role === r ? null : r)}>
              {r}
            </button>
          ))}
        </div>
      )}
      <p className="sheet-count">
        {shown.length} dari {library.length} karakter
      </p>
      {library.length === 0 ? (
        <p className="note">Pustaka masih kosong. Simpan orang dengan "Simpan ke pustaka", atau unggah file .md.</p>
      ) : shown.length === 0 ? (
        <p className="note">Tidak ada karakter yang cocok dengan pencarian ini.</p>
      ) : (
        <ul className="sheet-list">
          {shown.map((c) => {
            const reason = blocked(c)
            return (
              <li key={c.id} className={reason ? 'blocked' : undefined}>
                <div>
                  <strong>{c.name}</strong>{' '}
                  <span className="note">
                    dulu {c.source_role || 'tanpa peran'} · umur {c.age}
                  </span>
                  <div className="traits">{c.traits.join(', ')}</div>
                  <div className="note">
                    teguh {LEVEL_LABEL[c.stubbornness]} · pengaruh {LEVEL_LABEL[c.influence]} · aktif {LEVEL_LABEL[c.activity]} ·{' '}
                    {LEANING_LABEL[c.leaning]}
                    {reason && <span className="sheet-reason"> · {reason}</span>}
                  </div>
                </div>
                <div className="library-actions">
                  <button type="button" className="primary" onClick={() => onUse(c)} disabled={busy || !!reason}>
                    Pakai
                  </button>
                  <button type="button" className="danger" onClick={() => onRemove(c)} disabled={busy}>
                    Hapus
                  </button>
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </Sheet>
  )
}

/** Pilih siapa saja yang disimpan ke pustaka: semua, per kelompok, atau satu per satu. */
function SaveModal(props: {
  personas: AgentPersona[]
  roles: PlanRole[]
  saved: Set<string>
  busy: boolean
  onSave: (chosen: AgentPersona[]) => void
  onClose: () => void
}) {
  const { personas, roles, saved, busy, onSave, onClose } = props
  const [chosen, setChosen] = useState<Set<string>>(() => new Set(personas.map((p) => p.name)))
  const [query, setQuery] = useState('')
  const label = (roleId: string) => roles.find((r) => r.role_id === roleId)?.label ?? roleId
  const toggle = (names: string[], on: boolean) =>
    setChosen((set) => {
      const next = new Set(set)
      for (const n of names) {
        if (on) next.add(n)
        else next.delete(n)
      }
      return next
    })
  const picked = personas.filter((p) => chosen.has(p.name))

  return (
    <Sheet
      title="Simpan orang ke pustaka"
      onClose={onClose}
      footer={
        <>
          <button
            type="button"
            className="link-button"
            onClick={() =>
              toggle(
                personas.map((p) => p.name),
                true,
              )
            }
          >
            Pilih semua
          </button>
          <button type="button" className="link-button" onClick={() => setChosen(new Set())}>
            Kosongkan
          </button>
          <span className="sheet-spacer" />
          <button type="button" onClick={onClose}>
            Batal
          </button>
          <button type="button" className="primary" disabled={busy || picked.length === 0} onClick={() => onSave(picked)}>
            {busy ? 'Menyimpan...' : picked.length === personas.length ? `Simpan semua (${picked.length})` : `Simpan ${picked.length} orang`}
          </button>
        </>
      }
    >
      <p className="note">
        Orang yang disimpan bisa dipakai di proyek mana pun. Nama yang sudah ada di pustaka diperbarui dengan watak yang sekarang.
      </p>
      <input
        className="sheet-search"
        type="search"
        placeholder="Cari nama, peran, atau sifat"
        aria-label="Cari orang di skenario ini"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        autoFocus
      />
      <div className="sheet-groups">
        {roles.map((role) => {
          const members = personas.filter((p) => p.role_id === role.role_id && matches(query, p.name, role.label, p.traits.join(' ')))
          if (members.length === 0) return null
          const names = members.map((p) => p.name)
          const all = names.every((n) => chosen.has(n))
          return (
            <section key={role.role_id}>
              <label className="sheet-group-head">
                <input type="checkbox" checked={all} onChange={() => toggle(names, !all)} />
                <strong>{label(role.role_id)}</strong>
                <span className="note">
                  {names.filter((n) => chosen.has(n)).length}/{names.length} dipilih
                </span>
              </label>
              <ul className="sheet-checks">
                {members.map((p) => (
                  <li key={p.name}>
                    <label>
                      <input type="checkbox" checked={chosen.has(p.name)} onChange={(e) => toggle([p.name], e.target.checked)} />
                      <span>
                        <strong>{p.name}</strong> <span className="note">{p.traits.join(', ')}</span>
                        {p.from_prompt && <span className="badge">dari prompt</span>}
                        {saved.has(p.name) && <span className="badge from-library">sudah di pustaka, diperbarui</span>}
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            </section>
          )
        })}
      </div>
    </Sheet>
  )
}
