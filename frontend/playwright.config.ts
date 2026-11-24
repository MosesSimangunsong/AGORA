import { defineConfig, devices } from '@playwright/test'

// Tes end-to-end AGORA. Server dev Vite dinyalakan otomatis (port 5173).
// Backend FastAPI tidak wajib untuk tes asap ini.
export default defineConfig({
  testDir: './tests/e2e',
  outputDir: './tests/.results',
  reporter: [['list']],
  // Render WebGL lewat GPU (ANGLE/D3D11). Dengan render software (SwiftShader) scene ini hanya ~2 FPS
  // sehingga tes gerak tidak bermakna. Di Mac/Linux, hapus argumen ini jika GPU tidak tersedia.
  use: {
    baseURL: 'http://localhost:5173',
    launchOptions: { args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--enable-gpu-rasterization'] },
  },
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
    timeout: 60_000,
  },
  projects: [
    { name: 'desktop', use: { ...devices['Desktop Chrome'], viewport: { width: 1440, height: 900 } } },
    { name: 'mobile', use: { ...devices['Pixel 7'] } },
  ],
})
