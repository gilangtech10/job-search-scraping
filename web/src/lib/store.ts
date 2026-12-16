import { create } from "zustand"
import { session } from "@/lib/storage"

import type { Job, SearchOptions } from "@/lib/types"

export type Scope = "new" | "all" | "archive"

type Subset = { keys: string[]; title: string } | null

type SessionState = {
  /** Hasil sesi pencarian aktif (atau data yang dibuka dari riwayat/JSON). */
  jobs: Job[]
  known: string[]
  historyId: number | null
  label: string
  scope: Scope
  subset: Subset
  runId: string | null
  detailRunId: string | null
  options: SearchOptions
  cv: string
  setResults: (jobs: Job[], extra?: Partial<Pick<SessionState, "known" | "historyId" | "label" | "scope">>) => void
  mergeJobs: (updated: Job[]) => void
  setScope: (scope: Scope) => void
  openSubset: (keys: string[], title: string) => void
  setRun: (runId: string | null) => void
  setDetailRun: (runId: string | null) => void
  setOptions: (options: Partial<SearchOptions>) => void
  setCv: (cv: string) => void
}

const CV_KEY = "lokerdesk-cv"

export const defaultOptions: SearchOptions = {
  keywords: "",
  location: "Indonesia",
  pages: 1,
  sources: ["linkedin", "jobstreet", "loker", "indeed", "dealls", "glints", "kalibrr"],
  posted_within: "",
  work_type: "",
}

export const useSession = create<SessionState>((set) => ({
  jobs: [],
  known: [],
  historyId: null,
  label: "",
  scope: "new",
  subset: null,
  runId: null,
  detailRunId: null,
  options: defaultOptions,
  // Teks CV hanya disimpan selama tab terbuka, tidak dikirim ke basis data.
  cv: session.get(CV_KEY) ?? "",
  setResults: (jobs, extra = {}) =>
    set({ jobs, known: [], historyId: null, label: "", scope: "all", subset: null, ...extra }),
  mergeJobs: (updated) =>
    set((state) => {
      const map = new Map(updated.map((j) => [j._key, j]))
      return { jobs: state.jobs.map((j) => map.get(j._key) ?? j) }
    }),
  setScope: (scope) => set({ scope, subset: null }),
  openSubset: (keys, title) => set({ scope: "archive", subset: { keys, title } }),
  setRun: (runId) => set({ runId }),
  setDetailRun: (detailRunId) => set({ detailRunId }),
  setOptions: (options) => set((state) => ({ options: { ...state.options, ...options } })),
  setCv: (cv) => {
    if (cv) session.set(CV_KEY, cv)
    else session.remove(CV_KEY)
    set({ cv })
  },
}))
