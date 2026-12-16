import { resolve } from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig } from "vite"

// https://vite.dev/config/
export default defineConfig({
  // Jalur relatif agar hasil build bisa disajikan oleh FastAPI maupun hosting statis.
  base: "./",
  plugins: [react(), tailwindcss()],
  build: {
    rolldownOptions: {
      output: {
        // Pustaka pihak ketiga dipisah per kelompok: jarang berubah, jadi tetap tersimpan
        // di cache peramban saat kode aplikasi diperbarui.
        codeSplitting: {
          groups: [
            { name: "react", test: /node_modules[\\/](react|react-dom|react-router|scheduler)[\\/]/ },
            { name: "ui", test: /node_modules[\\/](@base-ui|@floating-ui|cmdk|lucide-react)[\\/]/ },
            { name: "data", test: /node_modules[\\/](@tanstack|zustand)[\\/]/ },
          ],
        },
      },
    },
  },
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
