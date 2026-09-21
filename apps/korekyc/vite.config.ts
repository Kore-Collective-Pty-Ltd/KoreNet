import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';

export default defineConfig({
  plugins: [react(), VitePWA({
    registerType: 'prompt', injectRegister: false,
    manifest: {
      id: '/', name: 'KoreKYC', short_name: 'KoreKYC', description: 'Identity onboarding and documentary review',
      start_url: '/', scope: '/', display: 'standalone', background_color: '#f4f6f5', theme_color: '#16634f',
      icons: [192, 512].map(size => ({ src: `/icon-${size}.png`, sizes: `${size}x${size}`, type: 'image/png', purpose: 'any' })),
    },
    workbox: { globPatterns: ['**/*.{js,css,html,png,woff2}'], navigateFallbackAllowlist: [/^\/$/],
      runtimeCaching: [{ urlPattern: /\/api\//, handler: 'NetworkOnly' }], cleanupOutdatedCaches: true },
  })],
  server: { proxy: { '/api': 'http://127.0.0.1:5187', '/readyz': 'http://127.0.0.1:5187' } },
});