import { readFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// In dev, proxy API + health to the KoreNet Prime Agent OS control plane.
// In-cluster, nginx does this (see nginx.conf); VITE_API_BASE can override.
const apiTarget = process.env.VITE_DEV_API_TARGET ?? "http://localhost:8080";
const omegaTarget = process.env.VITE_DEV_OMEGA_TARGET ?? "http://localhost:8081";
const authTarget = process.env.VITE_DEV_AUTH_TARGET ?? "http://localhost:8000";
const fabricPath = new URL("../shared/omegafinal_product_fabric.v1.json", import.meta.url);
const productFabric: Plugin = {
  name: "canonical-omegafinal-product-fabric",
  configureServer(server) {
    server.middlewares.use("/product-fabric.json", (_request, response) => {
      response.setHeader("Content-Type", "application/json");
      response.setHeader("Cache-Control", "no-store");
      response.end(readFileSync(fabricPath, "utf8"));
    });
  },
  generateBundle() {
    this.emitFile({ type: "asset", fileName: "product-fabric.json", source: readFileSync(fabricPath, "utf8") });
  },
};

export default defineConfig({
  plugins: [react(), productFabric],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: apiTarget, changeOrigin: true },
      "/health": { target: apiTarget, changeOrigin: true },
      "/omega": { target: omegaTarget, changeOrigin: true, rewrite: (path) => path.replace(/^\/omega/, "") },
      "/session": { target: authTarget, changeOrigin: true, rewrite: (path) => path.replace(/^\/session/, "/api/v1/auth") },
      "/telemetry/error": { target: authTarget, changeOrigin: true, rewrite: () => "/api/v1/events/error" },
      "/telemetry/teams": { target: authTarget, changeOrigin: true, rewrite: () => "/api/v1/teams/send-message" },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
  },
});
