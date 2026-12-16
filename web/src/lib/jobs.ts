import type { Job } from "@/lib/types"

/** Aturan tampilan lowongan, setara dengan job_rules.py dan vacancies.py di backend. */

export type DeadlineState = "unknown" | "expired" | "today" | "soon" | "later"

export const DEADLINE_LABELS: Record<DeadlineState, string> = {
  unknown: "Tanpa tanggal",
  expired: "Kedaluwarsa",
  today: "Hari ini",
  soon: "1–6 hari lagi",
  later: "≥ 7 hari lagi",
}

export function isoDate(raw: unknown): Date | null {
  const text = String(raw ?? "").slice(0, 10)
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return null
  const [y, m, d] = text.split("-").map(Number)
  const date = new Date(y, m - 1, d)
  return Number.isNaN(date.getTime()) ? null : date
}

function today() {
  const now = new Date()
  return new Date(now.getFullYear(), now.getMonth(), now.getDate())
}

export function daysUntil(raw: unknown): number | null {
  const due = isoDate(raw)
  if (!due) return null
  return Math.round((due.getTime() - today().getTime()) / 86_400_000)
}

export function deadlineState(job: Job): DeadlineState {
  const days = daysUntil(job.deadline)
  if (days === null) return "unknown"
  if (days < 0) return "expired"
  if (days === 0) return "today"
  return days < 7 ? "soon" : "later"
}

export function deadlineText(job: Job): string {
  const state = deadlineState(job)
  if (state === "soon") return `${daysUntil(job.deadline)} hari lagi`
  if (state === "later") return formatDate(job.deadline)
  return DEADLINE_LABELS[state]
}

export function formatDate(raw: unknown): string {
  const date = isoDate(raw)
  return date
    ? date.toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" })
    : "—"
}

export function monthlyFloor(job: Job): number | null {
  if (!["IDR", "RP"].includes(String(job.currency ?? "").toUpperCase())) return null
  if (!["month", "monthly", "bulan", "per bulan", "/bulan"].includes(String(job.salary_period ?? "").toLowerCase()))
    return null
  const amount = Number(job.salary_min)
  return Number.isFinite(amount) && amount > 0 ? amount : null
}

export function shortPay(job: Job): string {
  const low = monthlyFloor(job)
  const high = Number(job.salary_max)
  if (!low || !Number.isFinite(high) || high < low || low < 1_000_000) return ""
  const fmt = (n: number) => String(Math.round((n / 1_000_000) * 100) / 100).replace(".", ",")
  return `Rp ${low === high ? fmt(low) : `${fmt(low)}–${fmt(high)}`} jt/bln`
}

export function payText(job: Job): string {
  return shortPay(job) || String(job.salary || "")
}

export function workMode(job: Job): string {
  const raw = String(job.work_arrangement ?? "").trim().toLowerCase()
  const map: Record<string, string> = {
    wfh: "remote", telecommute: "remote", "work from home": "remote",
    "on-site": "onsite", "on site": "onsite", wfo: "onsite",
  }
  return map[raw] ?? raw
}

export function skillList(job: Job): string[] {
  return String(job.skills ?? "")
    .split(/[,;|\n•]/)
    .map((s) => s.trim())
    .filter(Boolean)
}

export function postedDays(job: Job): number | null {
  const days = daysUntil(job.posted_date)
  return days === null ? null : -days
}
