import type { Api, ExportFormat } from "@/lib/api"
import { saveBlob } from "@/lib/api"
import { LOCATION_SUGGESTIONS, ROLE_SUGGESTIONS, makeJobs } from "@/lib/demo-data"
import { deadlineState, monthlyFloor, skillList } from "@/lib/jobs"
import { normalizeResume } from "@/lib/resume"
import type {
  Dashboard, DashboardItem, HistoryEntry, Job, LibraryRecord, LogEntry, Meta, Resume, ResumeRecord, Run, Score, SearchOptions,
} from "@/lib/types"
import { local } from "@/lib/storage"

/** Backend tiruan di peramban. Semua data fiktif dan disimpan di localStorage perangkat ini. */

const PORTALS: Record<string, string> = {
  linkedin: "LinkedIn", jobstreet: "JobStreet", loker: "Loker.id", indeed: "Indeed",
  dealls: "Dealls", glints: "Glints", kalibrr: "Kalibrr",
}
const STAGES = ["Disiapkan", "Dilamar", "Tes", "Wawancara", "Penawaran", "Diterima", "Ditolak", "Dibatalkan"]
const STORE = "lokerdesk-demo-v1"

type Archived = { job: Job; first: string; last: string }
type DemoState = {
  archive: Record<string, Archived>
  library: Record<string, LibraryRecord>
  history: (HistoryEntry & { jobs: Job[] })[]
  logs: LogEntry[]
  resumes: ResumeRecord[]
}

function newId() {
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`
}

function load(): DemoState {
  try {
    const raw = local.get(STORE)
    if (raw) {
      // Versi lama hanya menyimpan satu CV di `resume`.
      const { resume, ...saved } = JSON.parse(raw) as DemoState & { resume?: Partial<Resume> | null }
      const resumes = saved.resumes ?? (resume ? [{ id: newId(), label: "CV saya", resume: normalizeResume(resume) }] : [])
      return { ...saved, resumes }
    }
  } catch {
    /* data rusak: mulai ulang */
  }
  return { archive: {}, library: {}, history: [], logs: [], resumes: [] }
}

const state = load()
const runs = new Map<string, Run & { timer?: number; stop?: boolean }>()
const now = () => new Date().toISOString()
const wait = (ms = 120) => new Promise((resolve) => setTimeout(resolve, ms))
const persist = () => local.set(STORE, JSON.stringify(state))

function log(level: string, source: string, message: string, run = "") {
  state.logs.unshift({ time: now(), level, source, run, message })
  state.logs = state.logs.slice(0, 2000)
  persist()
}

function seedOnce() {
  if (Object.keys(state.archive).length) return
  // Arsip awal agar dashboard dan tampilan Arsip langsung terisi.
  const jobs = makeJobs(96, 3)
  const stamp = new Date(Date.now() - 3 * 86_400_000).toISOString()
  for (const job of jobs) state.archive[job._key] = { job, first: stamp, last: stamp }
  const tracked = jobs.slice(0, 9)
  tracked.forEach((job, i) => {
    state.library[job._key] = {
      key: job._key, job, favorite: i % 2 === 0, stage: STAGES[i % 6], note: i === 1 ? "Wawancara HR Kamis 10.00" : "",
      updated: now(),
    }
  })
  state.history.push({
    id: 1, time: stamp, status: "Selesai", count: jobs.length, jobs,
    options: { keywords: "Data Analyst", location: "Indonesia", pages: 1, sources: Object.keys(PORTALS),
      posted_within: "", work_type: "", run: "a1b2c3d4", new_count: jobs.length, known_count: 0 },
  })
  log("Info", "Sistem", "Data contoh disiapkan untuk mode demo")
  persist()
}

function hash(text: string) {
  let value = 7
  for (const ch of text) value = (value * 31 + ch.charCodeAt(0)) % 100_000
  return value + 11
}

function titleCase(text: string) {
  return text.replace(/\b\w/g, (c) => c.toUpperCase())
}

function generate(options: SearchOptions): Job[] {
  const words = options.keywords.trim()
  const pool = makeJobs(18 * options.sources.length * options.pages, hash(words + options.location))
  const variants = ["", "Senior ", "Junior ", "", "Lead "]
  return pool.map((job, i) => {
    const source = options.sources[i % options.sources.length]
    const matches = words && job.title.toLowerCase().includes(words.toLowerCase().split(" ")[0])
    const title = matches || !words ? job.title : `${variants[i % variants.length]}${titleCase(words)}`.trim()
    const base = { ...job, source, title, job_id: `${hash(words)}${i}` }
    return { ...base, _key: `${source}-${base.job_id}` }
  })
}

function capture(jobs: Job[]) {
  const stamp = now()
  const known: string[] = []
  for (const job of jobs) {
    const existing = state.archive[job._key]
    if (existing) known.push(job._key)
    state.archive[job._key] = { job, first: existing?.first ?? stamp, last: stamp }
  }
  return known
}

function compare(job: Job, cv: string): Score {
  const terms = skillList(job)
  if (!cv.trim() || !terms.length) return { score: null, found: [], missing: [] }
  const text = ` ${cv.toLowerCase().split(/\s+/).join(" ")} `
  const found: string[] = []
  const missing: string[] = []
  for (const term of terms) {
    const escaped = term.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
    ;(new RegExp(`(?<![\\w+#])${escaped}(?![\\w+#])`).test(text) ? found : missing).push(term)
  }
  return { score: Math.round((100 * found.length) / terms.length), found, missing }
}

function top(counter: Map<string, string[]>, limit = 5): DashboardItem[] {
  return [...counter.entries()]
    .map(([label, keys]) => ({ label, count: keys.length, keys }))
    .sort((a, b) => b.count - a.count)
    .slice(0, limit)
}

function add(counter: Map<string, string[]>, label: string, key: string) {
  counter.set(label, [...(counter.get(label) ?? []), key])
}

const SALARY_BINS = ["< Rp 5 jt", "Rp 5 – < 10 jt", "Rp 10 – < 15 jt", "Rp 15 – < 20 jt", "≥ Rp 20 jt"]

function text(rows: string[][]) {
  return rows.map((r) => r.map((v) => `"${String(v ?? "").replace(/"/g, '""')}"`).join(",")).join("\n")
}

export function demoApi(): Api {
  seedOnce()
  return {
    mode: "demo",
    async meta(): Promise<Meta> {
      return {
        version: "6.0", mode: "demo", portals: PORTALS, roles: ROLE_SUGGESTIONS, locations: LOCATION_SUGGESTIONS,
        stages: STAGES, labels: {},
      }
    },

    async startSearch(options) {
      const id = Math.random().toString(16).slice(2, 10)
      const run: Run & { timer?: number; stop?: boolean } = {
        id, kind: "search", status: "running", message: `Mencari di ${options.sources.length} portal…`,
        progress: { done: 0, total: options.sources.length },
        portals: Object.fromEntries(options.sources.map((s) => [s, { state: "waiting", count: 0 }])),
        jobs: [], known: [], historyId: null, options,
      }
      runs.set(id, run)
      log("Info", "Pencarian", `Mulai • ${options.sources.join(", ")} • ${options.pages} halaman`, id)
      const all = generate(options)
      const queue = [...options.sources]
      let tick = 0
      run.timer = window.setInterval(() => {
        tick++
        if (run.stop) {
          for (const name of queue) run.portals[name] = { state: "stopped", count: 0 }
          queue.length = 0
        }
        const active = queue.slice(0, 3)
        for (const name of active) {
          const portal = run.portals[name]
          if (portal.state === "waiting") {
            portal.state = "running"
            continue
          }
          if (tick % 2 === 0 || Math.random() > 0.55) {
            const found = all.filter((j) => j.source === name)
            const partial = name === "jobstreet"
            const jobs = partial ? found.slice(0, Math.ceil(found.length / 2)) : found
            run.portals[name] = partial
              ? { state: "partial", count: jobs.length, error: "HTTP 429 • dibatasi sementara oleh portal" }
              : { state: "done", count: jobs.length }
            run.jobs = [...run.jobs, ...jobs]
            queue.splice(queue.indexOf(name), 1)
            log(partial ? "Peringatan" : "Info", PORTALS[name], `${jobs.length} hasil${partial ? " • parsial" : ""}`, id)
          }
        }
        run.progress.done = options.sources.length - queue.length
        run.message = `${run.progress.done} dari ${options.sources.length} portal selesai`
        if (!queue.length) {
          clearInterval(run.timer)
          run.known = capture(run.jobs)
          const entry = {
            id: (state.history.at(-1)?.id ?? 0) + 1, time: now(), count: run.jobs.length, jobs: run.jobs,
            status: run.stop ? "Dihentikan" : Object.values(run.portals).some((p) => p.state === "partial") ? "Parsial" : "Selesai",
            options: { ...options, run: id, new_count: run.jobs.length - run.known.length, known_count: run.known.length },
          }
          state.history.push(entry)
          state.history = state.history.slice(-30)
          run.historyId = entry.id
          run.status = run.stop ? "stopped" : "done"
          run.message = `${entry.status} • ${entry.options.new_count} baru • ${run.known.length} sudah ada`
          log("Info", "Pencarian", run.message, id)
          persist()
        }
      }, 650)
      return { runId: id }
    },

    async run(id) {
      const run = runs.get(id)
      if (!run) throw new Error("Proses tidak ditemukan")
      const { timer: _timer, stop: _stop, ...rest } = run
      return structuredClone(rest)
    },

    async stopRun(id) {
      const run = runs.get(id)
      if (run) {
        run.stop = true
        log("Info", "Pencarian", "Penghentian diminta", id)
      }
    },

    async startDetails(historyId, jobs) {
      const id = Math.random().toString(16).slice(2, 10)
      const targets = jobs.filter((j) => ["Ringkas", "Gagal"].includes(j._state ?? ""))
      const run: Run & { timer?: number; stop?: boolean } = {
        id, kind: "details", status: "running", message: `Mengambil detail ${targets.length} lowongan…`,
        progress: { done: 0, total: targets.length }, portals: {}, jobs: [], known: [], historyId,
      }
      runs.set(id, run)
      let index = 0
      run.timer = window.setInterval(() => {
        if (run.stop || index >= targets.length) {
          clearInterval(run.timer)
          run.status = run.stop ? "stopped" : "done"
          const failed = run.jobs.filter((j) => j._state === "Gagal").length
          run.message = `${run.stop ? "Dihentikan" : "Selesai"} • ${run.jobs.length - failed} detail diambil • ${failed} gagal`
          for (const job of run.jobs) if (state.archive[job._key]) state.archive[job._key].job = job
          log("Info", "Pencarian", run.message, id)
          persist()
          return
        }
        const job = targets[index++]
        const ok = Math.random() > 0.12
        run.jobs = [...run.jobs, ok
          ? { ...job, _state: "Diambil", _detail: "Diambil", responsibilities: "Menyusun laporan berkala.\nBerkolaborasi dengan tim produk." }
          : { ...job, _state: "Gagal", _detail: "Gagal" }]
        run.progress.done = index
        run.message = `Detail ${index}/${targets.length}`
      }, 450)
      return { runId: id }
    },

    async demoJobs() {
      await wait()
      return makeJobs(24, 99).map((j) => ({ ...j, source: "Demo", _key: `demo-${j.job_id}` }))
    },

    async importJobs(file) {
      const data = JSON.parse(await file.text())
      if (!Array.isArray(data) || !data.every((j) => j && typeof j === "object" && "title" in j))
        throw new Error("Pilih JSON berisi daftar lowongan dengan kolom title.")
      return data.map((j, i) => ({ ...j, _key: j._key ?? `${j.source}-${j.job_id ?? j.url ?? i}`, _state: j._state ?? "Ringkas" }))
    },

    async exportJobs(jobs, format: ExportFormat) {
      const clean = jobs.map(({ _key, _state, ...rest }) => rest)
      if (format === "json") {
        saveBlob(new Blob([JSON.stringify(clean, null, 2)], { type: "application/json" }), "lowongan.json")
        return
      }
      const fields = ["source", "title", "company", "location", "salary", "work_arrangement", "deadline", "skills", "url"]
      const csv = "﻿" + text([fields, ...clean.map((j) => fields.map((f) => String(j[f as keyof typeof j] ?? "")))])
      // Excel asli dibuat oleh backend; mode demo menyimpan CSV yang bisa dibuka Excel.
      saveBlob(new Blob([csv], { type: "text/csv" }), "lowongan.csv")
    },

    async archive() {
      await wait()
      return Object.values(state.archive).sort((a, b) => b.last.localeCompare(a.last)).map((a) => a.job)
    },

    async history() {
      await wait()
      return [...state.history].reverse().map(({ jobs: _jobs, ...entry }) => entry)
    },

    async historyJobs(id) {
      const entry = state.history.find((h) => h.id === id)
      if (!entry) throw new Error("Riwayat ini sudah dihapus.")
      return { options: entry.options, jobs: entry.jobs }
    },

    async deleteHistory(id) {
      state.history = state.history.filter((h) => h.id !== id)
      log("Info", "Riwayat", "Satu pencarian dihapus")
      persist()
    },

    async library() {
      await wait(60)
      return Object.values(state.library).sort((a, b) => b.updated.localeCompare(a.updated))
    },

    async setFavorite(jobs, favorite) {
      for (const job of jobs) {
        const record = state.library[job._key] ?? { key: job._key, job, favorite: false, stage: "", note: "", updated: now() }
        state.library[job._key] = { ...record, favorite, updated: now() }
        if (!favorite && !record.stage) delete state.library[job._key]
      }
      log("Info", "Favorit", `${jobs.length} lowongan ${favorite ? "ditandai" : "dihapus dari favorit"}`)
      persist()
    },

    async track(job, stage, note) {
      const record = state.library[job._key] ?? { key: job._key, job, favorite: false, stage: "", note: "", updated: now() }
      state.library[job._key] = { ...record, job, stage, note: stage ? note : "", updated: now() }
      if (!stage && !record.favorite) delete state.library[job._key]
      log("Info", "Lamaran", `${job._key.slice(0, 8)} • ${record.stage || "Baru"} → ${stage || "Dihapus"}`)
      persist()
    },

    async logs({ level, source, query, offset, limit }) {
      await wait(60)
      const q = query.toLowerCase()
      const rows = state.logs.filter((l) => (!level || l.level === level) && (!source || l.source === source)
        && (!q || `${l.message} ${l.run} ${l.source}`.toLowerCase().includes(q)))
      return { total: rows.length, items: rows.slice(offset, offset + limit) }
    },

    async clearLogs() {
      state.logs = []
      persist()
    },

    async exportLogs() {
      saveBlob(new Blob(["﻿" + text([["Waktu", "Level", "Sumber", "Sesi", "Aktivitas"],
        ...state.logs.map((l) => [l.time, l.level, l.source, l.run, l.message])])], { type: "text/csv" }), "aktivitas.csv")
    },

    async parseCv(file) {
      if (!file.name.toLowerCase().endsWith(".txt"))
        throw new Error("Mode demo hanya membaca TXT. PDF dan DOCX dibaca oleh aplikasi lengkap.")
      return file.text()
    },

    async score(cv, jobs) {
      return Object.fromEntries(jobs.map((j) => [j._key, compare(j, cv)]))
    },

    async dashboard({ source, days }): Promise<Dashboard> {
      await wait()
      const cutoff = days ? Date.now() - days * 86_400_000 : 0
      const rows = Object.values(state.archive).filter((a) =>
        (!source || a.job.source === source) && new Date(a.first).getTime() >= cutoff)
      const keys = { all: [] as string[], soon: [] as string[], expired: [] as string[], unknown: [] as string[] }
      const companies = new Map<string, string[]>()
      const skills = new Map<string, string[]>()
      const portals = new Map<string, string[]>()
      const salaries = new Map<string, string[]>()
      let skillJobs = 0
      for (const { job } of rows) {
        const k = job._key
        keys.all.push(k)
        const due = deadlineState(job)
        if (due === "today" || due === "soon") keys.soon.push(k)
        if (due === "expired") keys.expired.push(k)
        if (due === "unknown") keys.unknown.push(k)
        if (job.company) add(companies, job.company, k)
        const list = skillList(job)
        if (list.length) skillJobs++
        list.forEach((s) => add(skills, s, k))
        add(portals, PORTALS[job.source] ?? job.source, k)
        const floor = monthlyFloor(job)
        if (floor) add(salaries, SALARY_BINS[Math.min(4, Math.floor(floor / 5_000_000))], k)
      }
      return {
        lastSeen: rows.reduce<string | null>((m, a) => (!m || a.last > m ? a.last : m), null),
        totals: { all: keys.all.length, soon: keys.soon.length, expired: keys.expired.length, unknown: keys.unknown.length },
        keys,
        companies: top(companies),
        skills: top(skills, 8),
        portals: top(portals, 7),
        salaries: SALARY_BINS.filter((b) => salaries.has(b)).map((b) => ({ label: b, count: salaries.get(b)!.length, keys: salaries.get(b)! })),
        skillJobs,
        salaryJobs: [...salaries.values()].reduce((n, v) => n + v.length, 0),
      }
    },

    async resumes() {
      return [...state.resumes]
    },

    async addResume(label, resume) {
      const record = { id: newId(), label, resume }
      state.resumes.push(record)
      persist()
      return record
    },

    async saveResume(record) {
      state.resumes = state.resumes.map((r) => (r.id === record.id ? record : r))
      persist()
    },

    async deleteResume(id) {
      state.resumes = state.resumes.filter((r) => r.id !== id)
      persist()
    },

    async exportResume() {
      throw new Error("Ekspor PDF dan DOCX tersedia di aplikasi lengkap. Di pratinjau, gunakan Cetak.")
    },

    async resumeSuggestions(resume) {
      const content = JSON.stringify(resume).toLowerCase()
      const counts = new Map<string, number>()
      for (const { job } of Object.values(state.archive))
        for (const s of skillList(job)) counts.set(s, (counts.get(s) ?? 0) + 1)
      return [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([s]) => s)
        .filter((s) => !content.includes(s.toLowerCase())).slice(0, 8)
    },
  }
}
