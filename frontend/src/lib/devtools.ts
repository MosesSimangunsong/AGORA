import { useSimulation } from '../store'
import { crowd } from './crowd'
import { handleChat } from './director'
import { getNavSync } from './navigation'

// Pintu masuk untuk tes end-to-end dan debugging di console. Hanya ada di mode dev (tidak ikut build produksi).
declare global {
  interface Window {
    __agora?: { crowd: typeof crowd; useSimulation: typeof useSimulation; handleChat: typeof handleChat; getNavSync: typeof getNavSync }
  }
}

if (import.meta.env.DEV) {
  window.__agora = { crowd, useSimulation, handleChat, getNavSync }
}
