import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const port = parseInt(env.VITE_APP_PORT || '3088')
  const apiBaseUrl = env.VITE_API_BASE_URL || 'http://localhost:8188'
  const wsBaseUrl = env.VITE_WS_BASE_URL || 'ws://localhost:8188'

  return {
    plugins: [vue(), tailwindcss()],
    resolve: {
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) }
    },
    server: {
      port: port,
      proxy: {
        '/api': {
          target: apiBaseUrl,
          changeOrigin: true,
          ws: true
        },
        '/ws': {
          target: wsBaseUrl,
          ws: true
        }
      }
    }
  }
})
