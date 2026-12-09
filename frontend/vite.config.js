import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Proxy : le navigateur appelle /api sur le même port que le site,
    // et Vite transmet au serveur FastAPI (port 8000).
    // → plus de problème de CORS, de port (5173/5174) ni de localhost/127.0.0.1.
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true }
    }
  }
})
