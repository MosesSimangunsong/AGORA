// Panggilan JSON ke backend dengan pesan galat yang bisa langsung ditampilkan.

export async function call<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new Error('Tidak bisa terhubung ke backend. Pastikan backend sudah berjalan (npm run dev).')
  }
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new Error(typeof body?.detail === 'string' ? body.detail : `Permintaan gagal (${res.status}).`)
  return body as T
}

export const json = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})
