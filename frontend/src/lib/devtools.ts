import { useSimulation } from '../store'
import { crowd } from './crowd'
import { Director } from './director'
import { startEngine } from './engine'
import { getNavSync } from './navigation'
import { coverageAt } from './wander'
import { react, reactionLog } from './expressions'

// Pintu masuk untuk tes end-to-end dan debugging di console. Hanya ada di mode dev (tidak ikut build produksi).
declare global {
  interface Window {
    __agora?: {
      crowd: typeof crowd
      useSimulation: typeof useSimulation
      Director: typeof Director
      startEngine: typeof startEngine
      getNavSync: typeof getNavSync
      coverageAt: typeof coverageAt
      react: typeof react // MS-1: memicu ekspresi/gestur dari console atau tes
      reactionLog: typeof reactionLog
      three?: { camera: unknown; controls: unknown; scene?: unknown } // diisi World.tsx (kamera, OrbitControls, scene) untuk tes
    }
  }
}

if (import.meta.env.DEV) {
  window.__agora = { crowd, useSimulation, Director, startEngine, getNavSync, coverageAt, react, reactionLog }
}
