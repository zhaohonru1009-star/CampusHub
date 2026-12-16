import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

const devApiOrigin = process.env.CAMPUSHUB_DEV_API_ORIGIN

export default defineConfig({
  plugins: [vue()],
  server: { proxy: devApiOrigin ? { '/api': { target: devApiOrigin } } : undefined },
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          ui: ['element-plus'],
          charts: ['echarts/core', 'echarts/charts', 'echarts/components', 'echarts/renderers'],
        },
      },
    },
  },
})
