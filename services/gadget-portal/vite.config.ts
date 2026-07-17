import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, proxy API + health to the KoreNet Prime Agent OS control plane.
// In-cluster, nginx does this (see nginx.conf); VITE_API_BASE can override.
const apiTarget = process.env.VITE_DEV_API_TARGET ?? "http://localhost:8080";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
      "/health": { target: apiTarget, changeOrigin: true },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
  },
});
