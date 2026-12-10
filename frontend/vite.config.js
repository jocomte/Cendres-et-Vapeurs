import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// IP réelle du visiteur, transmise à l'API dans X-Forwarded-For. On REMPLACE l'en-tête au lieu de le
// compléter : sinon un visiteur pourrait y glisser une fausse adresse (« X-Forwarded-For: 6.6.6.6 »),
// qu'uvicorn retiendrait, et changer d'IP à chaque essai pour contourner les limites anti force brute.
// Sans cet en-tête, l'API verrait toutes les requêtes venir de 127.0.0.1 (limites communes à tous).
const realClientIp = (proxy) => {
  const set = (proxyReq, req) => proxyReq.setHeader('X-Forwarded-For', req.socket.remoteAddress ?? '')
  proxy.on('proxyReq', set)
  proxy.on('proxyReqWs', set)
}

// En-têtes de sécurité des pages du site : aucun autre site ne peut l'afficher dans un cadre invisible
// pour faire cliquer un éditeur à son insu sur « Annuler » ou « Accepter le troc » (clickjacking).
const securityHeaders = {
  'X-Frame-Options': 'DENY',
  'Content-Security-Policy': "frame-ancestors 'none'; base-uri 'self'; object-src 'none'",
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'same-origin'
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  preview: { headers: securityHeaders },
  server: {
    headers: securityHeaders,
    // Proxy : le navigateur appelle /api sur le même port que le site,
    // et Vite transmet au serveur FastAPI (port 8000).
    // → plus de problème de CORS, de port (5173/5174) ni de localhost/127.0.0.1.
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', configure: realClientIp },
      '/ws': { target: 'ws://127.0.0.1:8000', ws: true, configure: realClientIp }
    }
  }
})
