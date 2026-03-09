import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 4200,
    proxy: {
      '/api': { target: 'http://10.198.212.4:6969/', changeOrigin: true },
      '/ws':  { target: 'ws://10.198.212.4:6969',   ws: true, changeOrigin: true },
    },
  },
})
