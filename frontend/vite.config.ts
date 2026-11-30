import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Vite config for the React frontend.
// The dev server runs on port 5173 and proxies /api calls to the FastAPI backend
// so the browser can use same-origin requests during development.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
      // WebSocket endpoint for live audit feed / job progress.
      "/ws": {
        target: "ws://localhost:8000",
        ws: true,
      },
    },
  },
});
