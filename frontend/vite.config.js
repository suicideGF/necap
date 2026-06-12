import { defineConfig } from 'vite'
import legacy from '@vitejs/plugin-legacy'
import EnvironmentPlugin from 'vite-plugin-environment'

export default defineConfig({
  plugins: [
    legacy({
      targets: ['defaults', 'not IE 11']
    }),
    EnvironmentPlugin({
      VITE_CAPTCHA_KEY: 'fef5c67c39074e9d845f4bf579cc07af'
    })
  ],
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:12960',
        changeOrigin: true
      }
    }
  },
  build: {
    outDir: 'dist',
    assetsDir: 'assets',
    sourcemap: true,
    minify: 'terser',
    rollupOptions: {
      output: {
        manualChunks: {
          'vendor': ['vite']
        }
      }
    }
  }
})