import type { Layout, LayoutOptions, LayoutZone, RoomObject, ZoneId } from '../types'

// Hasil scan foto: AI membagi foto menjadi lima zona menurut letaknya (atas/belakang = utara, bawah/depan = selatan,
// kiri = barat, kanan = timur). Pengguna bisa membetulkan label, jenis isi, dan kepadatan tiap zona sebelum map dibangun.

const ZONE_NAMES: Record<ZoneId, string> = {
  north: 'Utara · bagian atas/belakang foto',
  west: 'Barat · kiri foto',
  center: 'Tengah · tempat berkumpul',
  east: 'Timur · kanan foto',
  south: 'Selatan · bagian bawah/depan foto',
}
const ZONE_ORDER: ZoneId[] = ['north', 'west', 'center', 'east', 'south']
const AMOUNT_LABEL: Record<string, string> = { few: 'Sedikit', some: 'Sedang', many: 'Banyak' }
const GROUND_LABEL: Record<string, string> = {
  grass: 'Rumput',
  dirt: 'Tanah',
  sand: 'Pasir',
  paved: 'Paving / ubin luar',
  tile: 'Ubin',
  wood: 'Kayu',
  carpet: 'Karpet',
  concrete: 'Beton',
}
const PALETTE_LABEL = { ground: 'Lantai/tanah', wall: 'Dinding', accent: 'Aksen' } as const

/** Teks pendek pilihan: bagian sebelum tanda kurung dari deskripsi backend. */
const short = (text: string) => text.split(' (')[0]

const FACING_LABEL: Record<RoomObject['facing'], string> = { down: 'Menghadap kamera', up: 'Membelakangi kamera', left: 'Menghadap kiri', right: 'Menghadap kanan' }
const MAX_OBJECTS = 40 // sama dengan backend OBJECTS_MAX

/** Letak benda dalam kata-kata (sepertiga foto): "kiri belakang", "tengah depan", dst. */
function where(o: RoomObject): string {
  const h = o.x < 0.34 ? 'kiri' : o.x > 0.66 ? 'kanan' : 'tengah'
  const v = o.z < 0.34 ? 'belakang' : o.z > 0.66 ? 'depan' : 'tengah'
  return h === v ? 'tengah' : `${h} ${v}`
}

/** Denah bebas dari foto: daftar benda dan letaknya, dengan denah mini dari atas (atas = bagian belakang foto). */
function ObjectList({ objects, options, onChange }: { objects: RoomObject[]; options: LayoutOptions; onChange: (objects: RoomObject[]) => void }) {
  const set = (i: number, next: Partial<RoomObject>) => onChange(objects.map((o, k) => (k === i ? { ...o, ...next } : o)))
  return (
    <fieldset className="scan-objects">
      <legend>Benda di foto ({objects.length}): map hanya berisi benda ini, di letaknya</legend>
      <svg className="scan-plan" viewBox="0 0 100 75" role="img" aria-label="Denah mini dari atas: bagian atas = belakang foto, bawah = dekat kamera">
        <rect x="1" y="1" width="98" height="73" rx="2" />
        {objects.map((o, i) => (
          <g key={i}>
            <circle cx={4 + o.x * 92} cy={4 + o.z * 67} r="2.2" />
            <text x={4 + o.x * 92} y={4 + o.z * 67 - 3.2} textAnchor="middle">
              {short(options.objects[o.type] ?? o.type).slice(0, 14)}
            </text>
          </g>
        ))}
      </svg>
      <ul>
        {objects.map((o, i) => (
          <li key={i}>
            <select aria-label={`Jenis benda ${i + 1}`} value={o.type} onChange={(e) => set(i, { type: e.target.value })}>
              {Object.entries(options.objects).map(([kind, text]) => (
                <option key={kind} value={kind}>
                  {short(text)}
                </option>
              ))}
            </select>
            <label className="scan-slider">
              Kiri-kanan
              <input type="range" min={0} max={1} step={0.05} value={o.x} onChange={(e) => set(i, { x: Number(e.target.value) })} />
            </label>
            <label className="scan-slider">
              Belakang-depan
              <input type="range" min={0} max={1} step={0.05} value={o.z} onChange={(e) => set(i, { z: Number(e.target.value) })} />
            </label>
            <select aria-label={`Arah benda ${i + 1}`} value={o.facing} onChange={(e) => set(i, { facing: e.target.value as RoomObject['facing'] })}>
              {options.facings.map((f) => (
                <option key={f} value={f}>
                  {FACING_LABEL[f]}
                </option>
              ))}
            </select>
            <span className="scan-where">{where(o)}</span>
            <button type="button" className="danger" aria-label={`Hapus benda ${i + 1}`} onClick={() => onChange(objects.filter((_, k) => k !== i))}>
              Hapus
            </button>
          </li>
        ))}
      </ul>
      {objects.length < MAX_OBJECTS && (
        <button type="button" onClick={() => onChange([...objects, { type: 'plant', x: 0.5, z: 0.5, facing: 'down' }])}>
          + Tambah benda
        </button>
      )}
    </fieldset>
  )
}

function ZoneEditor({ id, zone, kinds, free, onChange }: {
  id: ZoneId
  zone: LayoutZone
  kinds: Record<string, string>
  free: boolean // denah bebas: zona hanya titik kumpul berlabel, tanpa isi
  onChange: (zone: LayoutZone) => void
}) {
  return (
    <fieldset className={`scan-zone scan-zone-${id}`}>
      <legend>{ZONE_NAMES[id]}</legend>
      <input aria-label={`Label zona ${ZONE_NAMES[id]}`} value={zone.label} maxLength={40} onChange={(e) => onChange({ ...zone, label: e.target.value })} />
      {!free && <div className="scan-zone-row">
        <select aria-label={`Jenis isi zona ${ZONE_NAMES[id]}`} value={zone.kind} onChange={(e) => onChange({ ...zone, kind: e.target.value })}>
          {Object.entries(kinds).map(([kind, text]) => (
            <option key={kind} value={kind} title={text}>
              {short(text)}
            </option>
          ))}
        </select>
        <select aria-label={`Kepadatan zona ${ZONE_NAMES[id]}`} value={zone.amount ?? 'some'} onChange={(e) => onChange({ ...zone, amount: e.target.value as LayoutZone['amount'] })}>
          {Object.entries(AMOUNT_LABEL).map(([amount, text]) => (
            <option key={amount} value={amount}>
              {text}
            </option>
          ))}
        </select>
      </div>}
      {zone.seen && <p className="scan-seen">Dari foto: {zone.seen}</p>}
    </fieldset>
  )
}

export function ScanCard({ photo, summary, layout, options, onChange, onRescan, onRemove, onSave }: {
  photo: string
  summary: string
  layout: Layout
  options: LayoutOptions
  onChange: (layout: Layout) => void
  onRescan: () => void
  onRemove: () => void
  onSave: () => void
}) {
  const env = layout.environment
  const kinds = options.kinds[env]
  const free = env === 'indoor' && (layout.objects?.length ?? 0) > 0
  const setZone = (id: ZoneId, zone: LayoutZone) => onChange({ ...layout, zones: { ...layout.zones, [id]: zone } })
  // Ganti ruangan <-> luar ruangan: jenis isi dan lantai yang tidak berlaku diganti pilihan pertama lingkungan baru.
  const setEnvironment = (next: Layout['environment']) => {
    const nextKinds = Object.keys(options.kinds[next])
    const zones = Object.fromEntries(
      Object.entries(layout.zones).map(([id, zone]) => [id, nextKinds.includes(zone.kind) ? zone : { ...zone, kind: nextKinds[0] }]),
    ) as Layout['zones']
    const grounds = options.grounds[next]
    onChange({
      ...layout,
      environment: next,
      zones,
      ground: grounds.includes(layout.ground) ? layout.ground : grounds[0],
      wall_items: next === 'indoor' ? layout.wall_items : [],
      objects: next === 'indoor' ? layout.objects : undefined,
      walls: next === 'indoor' ? layout.walls : undefined,
    })
  }
  const toggleWallItem = (item: string) => {
    const items = layout.wall_items ?? []
    onChange({ ...layout, wall_items: items.includes(item) ? items.filter((i) => i !== item) : [...items, item].slice(0, 6) })
  }
  return (
    <section className="scan-card" aria-label="Hasil scan foto tempat">
      <header className="scan-head">
        <img src={photo} alt="Foto tempat yang dipindai" />
        <div>
          <input className="scan-name" aria-label="Nama tempat" value={layout.name} maxLength={60} onChange={(e) => onChange({ ...layout, name: e.target.value })} />
          <p className="scan-summary">{summary}</p>
          <div className="scan-actions">
            <button type="button" onClick={onSave} title="Simpan denah ini (dengan suntingannya) agar bisa dipakai lagi tanpa foto">
              Simpan ke pustaka
            </button>
            <button type="button" onClick={onRescan}>
              Pindai ulang
            </button>
            <button type="button" className="danger" onClick={onRemove}>
              Hapus foto
            </button>
          </div>
        </div>
      </header>
      <div className="scan-settings">
        <label>
          Tempat
          <select value={env} onChange={(e) => setEnvironment(e.target.value as Layout['environment'])}>
            <option value="indoor">Di dalam ruangan</option>
            <option value="outdoor">Luar ruangan</option>
          </select>
        </label>
        <label>
          {env === 'indoor' ? 'Lantai' : 'Tanah'}
          <select value={layout.ground} onChange={(e) => onChange({ ...layout, ground: e.target.value })}>
            {options.grounds[env].map((g) => (
              <option key={g} value={g}>
                {GROUND_LABEL[g] ?? g}
              </option>
            ))}
          </select>
        </label>
        {env === 'indoor' && (
          <label>
            Dinding
            <select value={layout.walls ?? 'solid'} onChange={(e) => onChange({ ...layout, walls: e.target.value })}>
              {Object.entries(options.walls).map(([style, text]) => (
                <option key={style} value={style}>
                  {short(text)}
                </option>
              ))}
            </select>
          </label>
        )}
        {!free && <label>
          Landmark di tengah
          <select value={layout.landmark} onChange={(e) => onChange({ ...layout, landmark: e.target.value })}>
            {Object.entries(options.landmarks).map(([kind, text]) => (
              <option key={kind} value={kind}>
                {short(text)}
              </option>
            ))}
          </select>
        </label>}
        {(Object.keys(PALETTE_LABEL) as (keyof typeof PALETTE_LABEL)[]).map((key) => (
          <label key={key} className="scan-color">
            {PALETTE_LABEL[key]}
            <input type="color" value={layout.palette?.[key] ?? '#cccccc'} onChange={(e) => onChange({ ...layout, palette: { ...layout.palette, [key]: e.target.value } })} />
          </label>
        ))}
      </div>
      {env === 'indoor' && (
        <fieldset className="scan-wall">
          <legend>Di dinding</legend>
          {Object.entries(options.wall_items).map(([item, text]) => (
            <label key={item}>
              <input type="checkbox" checked={layout.wall_items?.includes(item) ?? false} onChange={() => toggleWallItem(item)} />
              {short(text)}
            </label>
          ))}
        </fieldset>
      )}
      {env === 'indoor' && (
        <ObjectList objects={layout.objects ?? []} options={options} onChange={(objects) => onChange({ ...layout, objects })} />
      )}
      {free && <p className="scan-seen">Zona di bawah hanya titik kumpul agen (berlabel), tidak menambah benda ke map.</p>}
      <div className="scan-compass">
        {ZONE_ORDER.map((id) => (
          <ZoneEditor key={id} id={id} zone={layout.zones[id]} kinds={kinds} free={free} onChange={(zone) => setZone(id, zone)} />
        ))}
      </div>
    </section>
  )
}
