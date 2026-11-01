import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      // Same-origin tunnel to the production API — avoids the CardPortalPolicy
      // CORS restriction on browser fetches from localhost:5173. Used by the
      // LIVE execution panel when apiBase is set to "/korenet-api".
      "/korenet-api": {
        target: "https://api.korenet.cloud",
        changeOrigin: true,
        secure: true,
        rewrite: (p) => p.replace(/^\/korenet-api/, ""),
      },
    },
  },
});
