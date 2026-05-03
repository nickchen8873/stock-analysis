import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    // 5173 falls in a Windows-reserved port range on this machine
    // (Hyper-V/Docker dynamic exclusions). 5300 is outside all known
    // reserved ranges. Run `netsh interface ipv4 show excludedportrange
    // protocol=tcp` to verify if you need to change again.
    port: 5300,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
