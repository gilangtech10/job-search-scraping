import { resolve } from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// https://vite.dev/config/
export default defineConfig({
  // Jalur relatif agar hasil build bisa disajikan oleh FastAPI maupun hosting statis.
  base: "./",
  plugins: [react(), tailwindcss()],
  server: {
    // Saat pengembangan, teruskan /api ke backend FastAPI lokal.
    proxy: { "/api": "http://127.0.0.1:8765" },
  },
  resolve: {
    alias: {
      "@": resolve(import.meta.dirname, "./src"),
    },
  },
})
