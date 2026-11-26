import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Semua request /api dan /ws diteruskan ke backend FastAPI (port 8000),
// jadi frontend tidak perlu tahu alamat backend secara langsung.
// Alamat backend bisa diganti lewat AGORA_BACKEND (mis. http://localhost:8001) bila port 8000 sudah dipakai.
const backend = process.env.AGORA_BACKEND ?? 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    port: Number(process.env.AGORA_FRONTEND_PORT ?? 5173),
    proxy: {
      '/api': backend,
      '/ws': { target: backend.replace(/^http/, 'ws'), ws: true },
    },
  },
})
