# LokerDesk • frontend web

Frontend React + TypeScript + Vite + Tailwind + shadcn/ui untuk LokerDesk. Panduan lengkap ada di [README utama](../README.md).

```powershell
npm install
npm run dev        # http://localhost:5173, /api diteruskan ke backend di :8765
npm run lint       # ESLint
npm run build      # typecheck + build ke dist/ (disajikan oleh server.py)
```

Tanpa backend, tampilan otomatis memakai mode demo dengan data fiktif (`src/lib/demo-api.ts`). Untuk build yang selalu memakai mode demo (mis. untuk hosting statis), setel `VITE_DEMO=1` saat build, misalnya di PowerShell: `$env:VITE_DEMO=1; npx vite build --outDir dist-demo`.

Menambah komponen shadcn: `npx shadcn@latest add <nama>` (komponen masuk ke `src/components/ui`).
