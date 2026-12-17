import { tanstackStart } from '@tanstack/react-start/plugin/vite'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type ProxyOptions } from 'vite'

// `uv run petrica serve` only accepts requests whose Host and Origin are its own address.
const backend = 'http://127.0.0.1:8000'

const proxy: ProxyOptions = {
  target: backend,
  // Rewrites Host to the backend address.
  changeOrigin: true,
  configure(server) {
    server.on('proxyReq', (request, incoming) => {
      // Requests from this page carry this server's origin. Requests from other sites
      // keep their Origin, so the backend still rejects them.
      if (incoming.headers.origin === `http://${incoming.headers.host}`) {
        request.setHeader('Origin', backend)
      }
    })
  },
}

export default defineConfig({
  plugins: [tanstackStart({ spa: { enabled: true } }), react(), tailwindcss()],
  resolve: { tsconfigPaths: true },
  // `vite preview` reuses this proxy.
  server: { proxy: { '/reformulate': proxy, '/generate': proxy } },
})
