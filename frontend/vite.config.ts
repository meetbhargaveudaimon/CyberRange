import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// https://vite.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  // Where the FastAPI server runs while developing (uvicorn's default port).
  const backend = env.VITE_BACKEND_URL || 'http://localhost:8000'

  // The browser calls /api/... on the frontend's own origin and Vite forwards it to the backend.
  // That is why the backend needs no CORS configuration during development.
  const proxy = { '/api': { target: backend, changeOrigin: true } }

  return {
    plugins: [react()],
    server: { proxy },
    preview: { proxy },
  }
})
