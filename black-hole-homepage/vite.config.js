import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  base: '/black-hole/',
  plugins: [vue()],
  build: {
    outDir: 'dist',
    assetsDir: 'app-assets',
    emptyOutDir: true,
  },
})
