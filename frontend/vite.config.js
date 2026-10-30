import os from 'node:os'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Finds this computer's address on the local network (e.g. 192.168.1.20),
// so QR codes work on phones. Set LIVEQA_PUBLIC_HOST to override it.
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

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  define: {
    'import.meta.env.VITE_LAN_HOST': JSON.stringify(findLanAddress()),
  },
  server: {
    // Listen on the local network too, not just this computer
    host: true,
    proxy: {
      // Forward /api/* to the FastAPI backend, dropping the /api prefix
      '/api': {
        target: 'http://127.0.0.1:8000',
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
