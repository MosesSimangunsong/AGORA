// Jam simulasi bersama: semua gerak orang, animasi karakter, dan tempo sutradara memakainya,
// jadi tombol kecepatan (1x, 2x, 5x, 10x) mempercepat tontonan tanpa mengubah hasil engine.
// Cahaya, awan, dan air sengaja tetap berjalan normal.

export const SPEEDS = [1, 2, 5, 10] as const
export type Speed = (typeof SPEEDS)[number]

export const simClock = {
  speed: 1 as number,
  /** Detik simulasi yang berlalu pada frame ini (sudah dikali kecepatan). */
  dt: 0,
  /** Total detik simulasi sejak dunia dipasang. */
  time: 0,
}

/** Dipanggil sekali per frame, sebelum komponen lain. `delta` adalah detik nyata. */
export function advanceSimClock(delta: number) {
  simClock.dt = Math.min(delta, 0.1) * simClock.speed
  simClock.time += simClock.dt
}
