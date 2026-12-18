import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The gateway serves the built SPA from the same origin, so API calls are
// same-origin in production. In dev, proxy /api + /health to the local gateway.
export default defineConfig({
  plugins: [react()],
  // Suppress info-level output (the Unicode "check" glyphs) so the build log is
  // pure ASCII — avoids the Windows az-CLI colorama/cp1252 stream crash in ACR.
  logLevel: 'warn',
  build: {
    outDir: 'dist',
    sourcemap: false,
    chunkSizeWarningLimit: 1500,
  },
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://localhost:8080', changeOrigin: true },
      '/health': { target: 'http://localhost:8080', changeOrigin: true },
      '/readyz': { target: 'http://localhost:8080', changeOrigin: true },
    },
  },
});
