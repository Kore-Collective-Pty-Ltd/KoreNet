import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// HTTPS is terminated at the ingress in production. The dev server proxies /api to the
// module so the SPA never embeds the backend origin or any secret.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: process.env.VITE_API_BASE_URL ?? 'https://localhost:8443',
        changeOrigin: true,
        secure: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: true,
  },
});
