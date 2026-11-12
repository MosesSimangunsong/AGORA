import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Semua request /api dan /ws diteruskan ke backend FastAPI (port 8000),
// jadi frontend tidak perlu tahu alamat backend secara langsung.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
      '/ws': { target: 'ws://localhost:8000', ws: true },
    },
  },
})
