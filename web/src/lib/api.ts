import type {
  Dashboard, HistoryEntry, Job, LibraryRecord, LogEntry, Meta, Resume, ResumeRecord, Run, Score, SearchOptions,
} from "@/lib/types"
import { local } from "@/lib/storage"

export type LogQuery = { level: string; source: string; query: string; offset: number; limit: number }
export type ExportFormat = "xlsx" | "csv" | "json"

/** Kontrak yang sama untuk backend FastAPI dan backend tiruan di mode demo. */
export interface Api {
  mode: Meta["mode"]
  meta(): Promise<Meta>
  startSearch(options: SearchOptions): Promise<{ runId: string }>
  run(id: string): Promise<Run>
  stopRun(id: string): Promise<void>
  startDetails(historyId: number | null, jobs: Job[]): Promise<{ runId: string }>
  demoJobs(): Promise<Job[]>
  importJobs(file: File): Promise<Job[]>
  exportJobs(jobs: Job[], format: ExportFormat, extras?: { cv?: string; stage?: boolean }): Promise<void>
  archive(): Promise<Job[]>
  history(): Promise<HistoryEntry[]>
  historyJobs(id: number): Promise<{ options: HistoryEntry["options"]; jobs: Job[] }>
  deleteHistory(id: number): Promise<void>
  library(): Promise<LibraryRecord[]>
  setFavorite(jobs: Job[], favorite: boolean): Promise<void>
  track(job: Job, stage: string, note: string): Promise<void>
  logs(query: LogQuery): Promise<{ total: number; items: LogEntry[] }>
  clearLogs(): Promise<void>
  exportLogs(query: LogQuery): Promise<void>
  parseCv(file: File): Promise<string>
  score(cv: string, jobs: Job[]): Promise<Record<string, Score>>
  dashboard(query: { source: string; days: number }): Promise<Dashboard>
  resumes(): Promise<ResumeRecord[]>
  addResume(label: string, resume: Resume): Promise<ResumeRecord>
  saveResume(record: ResumeRecord): Promise<void>
  deleteResume(id: string): Promise<void>
  exportResume(resume: Resume, format: "pdf" | "docx"): Promise<void>
  resumeSuggestions(resume: Resume): Promise<string[]>
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export const SIGN_IN_REQUIRED = "lokerdesk:sign-in-required"
let signInGeneration = 0

function notifyUnauthorized(response: Response, generation: number) {
  if (response.status === 401 && generation === signInGeneration) {
    window.dispatchEvent(new Event(SIGN_IN_REQUIRED))
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const generation = signInGeneration
  const headers = new Headers(init.headers)
  if (typeof init.body === "string") headers.set("Content-Type", "application/json")
  const response = await fetch(`/api${path}`, { ...init, headers })
  if (!response.ok) {
    notifyUnauthorized(response, generation)
    let detail = response.statusText
    try {
      const body = await response.json()
      detail = body.detail ?? detail
    } catch {
      /* respons bukan JSON */
    }
    throw new ApiError(String(detail), response.status)
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

export function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

async function download(path: string, body: unknown, fallback: string, method = "POST") {
  const generation = signInGeneration
  const response = await fetch(`/api${path}`, {
    method,
    headers: method === "GET" ? undefined : { "Content-Type": "application/json" },
    body: method === "GET" ? undefined : JSON.stringify(body),
  })
  notifyUnauthorized(response, generation)
  if (!response.ok) throw new ApiError(await response.text(), response.status)
  const disposition = response.headers.get("Content-Disposition") ?? ""
  const name = /filename="?([^";]+)"?/.exec(disposition)?.[1] ?? fallback
  saveBlob(await response.blob(), name)
}

function upload<T>(path: string, file: File) {
  const form = new FormData()
  form.append("file", file)
  return request<T>(path, { method: "POST", body: form })
}

const json = (body: unknown) => ({ method: "POST", body: JSON.stringify(body) })

export async function signIn(code: string) {
  await request<void>("/auth/login", json({ code }))
  signInGeneration += 1
}

export function httpApi(mode: Meta["mode"]): Api {
  return {
    mode,
    meta: () => request("/meta"),
    startSearch: (options) => request("/search", json(options)),
    run: (id) => request(`/runs/${id}`),
    stopRun: (id) => request(`/runs/${id}/stop`, { method: "POST" }),
    startDetails: (historyId, jobs) => request("/details", json({ historyId, jobs })),
    demoJobs: () => request("/demo"),
    importJobs: (file) => upload("/import", file),
    exportJobs: (jobs, format, extras) =>
      download("/export", { jobs, format, ...extras }, `lowongan.${format}`),
    archive: () => request("/archive"),
    history: () => request("/history"),
    historyJobs: (id) => request(`/history/${id}`),
    deleteHistory: (id) => request(`/history/${id}`, { method: "DELETE" }),
    library: () => request("/library"),
    setFavorite: (jobs, favorite) => request("/library/favorite", json({ jobs, favorite })),
    track: (job, stage, note) => request("/library/track", json({ job, stage, note })),
    logs: (q) => request(`/logs?${new URLSearchParams(Object.entries(q).map(([k, v]) => [k, String(v)]))}`),
    clearLogs: () => request("/logs", { method: "DELETE" }),
    exportLogs: (q) =>
      download(`/logs/export?${new URLSearchParams({ level: q.level, source: q.source, query: q.query })}`,
        null, "aktivitas.csv", "GET"),
    parseCv: async (file) => (await upload<{ text: string }>("/cv/parse", file)).text,
    score: (cv, jobs) => request("/score", json({ cv, jobs })),
    dashboard: (q) => request(`/dashboard?source=${encodeURIComponent(q.source)}&days=${q.days}`),
    resumes: () => request("/resumes"),
    addResume: (label, resume) => request("/resumes", json({ label, resume })),
    saveResume: ({ id, label, resume }) =>
      request(`/resumes/${id}`, { method: "PUT", body: JSON.stringify({ label, resume }) }),
    deleteResume: (id) => request(`/resumes/${id}`, { method: "DELETE" }),
    exportResume: (resume, format) => download(`/resume/export?format=${format}`, resume, `CV.${format}`),
    resumeSuggestions: async (resume) => (await request<{ skills: string[] }>("/resume/suggestions", json({ ...resume, photo: "" }))).skills,
  }
}

type Connection = { api: Api; needsSignIn: boolean }
type Health = { app: string; mode: Meta["mode"]; auth: boolean; authenticated: boolean }

let current: Promise<Connection> | null = null

/** True bila mode demo dipakai karena backend tidak terjangkau (bukan build demo). */
export let backendMissing = false

async function probe(timeout = 3000): Promise<Health | null> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  try {
    const response = await fetch("/api/health", { signal: controller.signal, cache: "no-store" })
    if (!response.ok) return null
    const health: Health = await response.json()
    return health.app === "LokerDesk" ? health : null
  } catch {
    return null
  } finally {
    clearTimeout(timer)
  }
}

/** Selama backend belum ada, cek berkala dan muat ulang begitu server berjalan. */
function watchBackend() {
  const timer = setInterval(async () => {
    if (await probe(1500)) {
      clearInterval(timer)
      window.location.reload()
    }
  }, 3000)
}

/** Pakai backend bila tersedia, selain itu jatuh ke mode demo (mis. pratinjau statis). */
export function getApi(): Promise<Connection> {
  if (!current) {
    current = (async () => {
      // Hapus kredensial dari skema login lama saat frontend diperbarui.
      local.remove("lokerdesk-token")
      const url = new URL(window.location.href)
      if (url.searchParams.has("token")) {
        url.searchParams.delete("token")
        window.history.replaceState(null, "", url)
      }
      if (import.meta.env.VITE_DEMO !== "1") {
        // Dua percobaan: server yang baru dinyalakan kadang belum siap pada percobaan pertama.
        const health = (await probe()) ?? (await probe())
        if (health) return { api: httpApi(health.mode), needsSignIn: health.auth && !health.authenticated }
        backendMissing = true
        watchBackend()
      }
      const { demoApi } = await import("@/lib/demo-api")
      return { api: demoApi(), needsSignIn: false }
    })()
  }
  return current
}
