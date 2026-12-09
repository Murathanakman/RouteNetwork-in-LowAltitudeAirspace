import { existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { defineConfig } from '@playwright/test'

const webDirectory = fileURLToPath(new URL('.', import.meta.url))
const apiDirectory = fileURLToPath(new URL('../api/', import.meta.url))
const localPython = fileURLToPath(new URL('../api/.venv/bin/python', import.meta.url))
const python = process.env.AIRSPACE_API_PYTHON || (existsSync(localPython) ? localPython : 'python3.13')
const shellPython = `'${python.replaceAll("'", "'\\''")}'`
const baseURL = 'http://127.0.0.1:5173'

export default defineConfig({
  testDir: './e2e',
  timeout: 45_000,
  use: {
    baseURL,
    browserName: 'chromium',
    channel: process.env.AIRSPACE_BROWSER_CHANNEL,
    launchOptions: {
      args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    },
    viewport: { width: 1440, height: 1000 },
  },
  webServer: [
    {
      command: `${shellPython} -m uvicorn --app-dir tests browser_app:app --host 127.0.0.1 --port 8000`,
      cwd: apiDirectory,
      url: 'http://127.0.0.1:8000/healthz',
    },
    {
      command: 'npm run dev -- --host 127.0.0.1 --port 5173 --strictPort',
      cwd: webDirectory,
      url: baseURL,
    },
  ],
})
