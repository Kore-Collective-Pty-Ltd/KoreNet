import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Renderer-only Vite config. The Electron main/preload are compiled separately
// via `tsc -p tsconfig.node.json` (see package.json scripts) to keep the main
// process free of bundler assumptions and able to spawn MCP stdio servers.
export default defineConfig({
  root: '.',
  base: './',
  plugins: [react()],
  build: {
    outDir: 'dist',
    emptyOutDir: true,
  },
  server: {
    port: 5273,
    strictPort: true,
  },
});
