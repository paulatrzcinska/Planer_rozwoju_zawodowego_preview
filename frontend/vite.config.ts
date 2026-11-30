import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true, // zajęty port = błąd zamiast cichego przejścia na inny port
    // W trakcie programowania zapytania /api trafiają do lokalnego serwera FastAPI
    proxy: { "/api": "http://localhost:8000" },
  },
});
