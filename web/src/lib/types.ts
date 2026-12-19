export type Job = {
  source: string
  title: string
  company?: string
  location?: string
  job_id?: string
  url?: string
  company_url?: string
  posted_date?: string
  posted_text?: string
  employment_type?: string
  work_arrangement?: string
  salary?: string
  salary_min?: number | string
  salary_max?: number | string
  currency?: string
  salary_period?: string
  deadline?: string
  skills?: string
  description?: string
  qualifications?: string
  responsibilities?: string
  benefits?: string
  education?: string
  experience?: string
  applicants?: string | number
  openings?: string | number
  industry?: string
  seniority_level?: string
  _detail?: string
  /** Identitas stabil dari server (sha256 portal + ID). */
  _key: string
  /** Status detail: Ringkas, Tersedia, Diambil, Gagal, Tidak tersedia. */
  _state?: string
  [field: string]: unknown
}

export type SearchOptions = {
  keywords: string
  location: string
  pages: number
  sources: string[]
  posted_within: "" | "day" | "week" | "month"
  work_type: "" | "onsite" | "remote" | "hybrid"
}

export type PortalState = {
  state: "waiting" | "running" | "done" | "partial" | "failed" | "stopped"
  count: number
  message?: string
  error?: string
}

export type Run = {
  id: string
  kind: "search" | "details"
  status: "running" | "done" | "stopped" | "failed"
  message: string
  progress: { done: number; total: number }
  portals: Record<string, PortalState>
  jobs: Job[]
  /** Kunci lowongan yang sudah pernah ditemukan sebelumnya. */
  known: string[]
  historyId: number | null
  options?: SearchOptions
}

export type LibraryRecord = {
  key: string
  favorite: boolean
  stage: string
  note: string
  updated: string
  job: Job
}

export type HistoryEntry = {
  id: number
  time: string
  status: string
  count: number
  options: SearchOptions & { run?: string; new_count?: number; known_count?: number; details?: boolean }
}

export type LogEntry = {
  time: string
  level: string
  source: string
  run: string
  message: string
}

export type Meta = {
  version: string
  mode: "local" | "server" | "demo"
  portals: Record<string, string>
  roles: string[]
  locations: string[]
  stages: string[]
  labels: Record<string, string>
}

export type Score = { score: number | null; found: string[]; missing: string[] }

export type DashboardItem = { label: string; count: number; keys: string[] }

export type Dashboard = {
  lastSeen: string | null
  totals: { all: number; soon: number; expired: number; unknown: number }
  keys: { all: string[]; soon: string[]; expired: string[]; unknown: string[] }
  companies: DashboardItem[]
  skills: DashboardItem[]
  portals: DashboardItem[]
  salaries: DashboardItem[]
  skillJobs: number
  salaryJobs: number
}

export type ResumeEntry = {
  role?: string
  degree?: string
  org?: string
  school?: string
  place: string
  start: string
  end: string
  details: string
}

export type ResumeSection =
  | "summary" | "experience" | "projects" | "education" | "skills" | "certifications" | "publications"
  | "awards" | "languages" | "custom"

export type Resume = {
  lang: "id" | "en"
  template: "ats" | "modern" | "formal" | "compact" | "minimal" | "timeline" | "banner" | "sidebar"
  /** Kosong berarti warna bawaan templat. */
  accent: "" | "blue" | "navy" | "green" | "maroon" | "purple" | "black"
  /** Tata letak; kosong berarti mengikuti templat. */
  textSize: "" | "small" | "large"
  spacing: "" | "tight" | "loose"
  margin: "" | "narrow" | "wide"
  font: "" | "sans" | "serif"
  /** Data URL JPEG 3:4, atau kosong. */
  photo: string
  order: ResumeSection[]
  hidden: ResumeSection[]
  name: string
  headline: string
  email: string
  phone: string
  location: string
  links: string
  summary: string
  skills: string
  certifications: string
  publications: string
  awards: string
  languages: string
  customTitle: string
  custom: string
  experience: ResumeEntry[]
  education: ResumeEntry[]
  projects: ResumeEntry[]
}

/** Satu CV tersimpan. `label` hanya nama di aplikasi, tidak ikut tercetak. */
export type ResumeRecord = { id: string; label: string; resume: Resume }
