import os from 'node:os'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Finds this computer's address on the local network (e.g. 192.168.1.20),
// so QR codes work on phones. Set LIVEQA_PUBLIC_HOST to override it.
// It is looked up on every request, so switching networks needs no restart.
function findLanAddress() {
  if (process.env.LIVEQA_PUBLIC_HOST) return process.env.LIVEQA_PUBLIC_HOST
  const skip = /^(lo|docker|br-|virbr|veth|podman|tailscale|tun|wg)/
  for (const [name, addresses] of Object.entries(os.networkInterfaces())) {
    if (skip.test(name)) continue
    const ipv4 = addresses?.find((a) => a.family === 'IPv4' && !a.internal)
    if (ipv4) return ipv4.address
  }
  return ''
}

// Serves the current address at /lan-host (dev server and `vite preview`)
function lanHostEndpoint() {
  const handler = (req, res, next) => {
    if (req.url !== '/lan-host') return next()
    res.setHeader('Content-Type', 'application/json')
    res.setHeader('Cache-Control', 'no-store')
    res.end(JSON.stringify({ host: findLanAddress() }))
  }
  return {
    name: 'lan-host-endpoint',
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const path = req.url.split('?')[0]
        const internalCheck = /^\/api\/sessions\/\d+\/presenter-check\/?$/.test(path)
        const cleanup = req.method === 'DELETE' && /^\/api\/sessions\/\d+\/questions\/?$/.test(path)
        if (!internalCheck && !cleanup) return next()
        res.statusCode = 403
        res.end()
      })
      server.middlewares.use(handler)
    },
    configurePreviewServer(server) {
      server.middlewares.use(handler)
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), lanHostEndpoint()],
  server: {
    // Listen on the local network too, not just this computer
    host: true,
    // Forward /api/* to the services like the nginx gateway does in Docker,
    // dropping the /api prefix. Keys starting with ^ are regular expressions;
    // the first match wins, so the catch-all /api comes last.
    proxy: {
      '^/api/sessions/\\d+/questions': {
        target: 'http://127.0.0.1:8002', // question service
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      '/api': {
        target: 'http://127.0.0.1:8000', // event service
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
