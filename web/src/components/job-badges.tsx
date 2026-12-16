import { Badge } from "@/components/ui/badge"
import { deadlineState, deadlineText } from "@/lib/jobs"
import type { Job } from "@/lib/types"

type Variant = "default" | "secondary" | "destructive" | "outline" | "success" | "warning" | "info"

export const PORTAL_NAMES: Record<string, string> = {
  linkedin: "LinkedIn", jobstreet: "JobStreet", loker: "Loker.id", indeed: "Indeed",
  dealls: "Dealls", glints: "Glints", kalibrr: "Kalibrr", Demo: "Demo",
}

export function portalName(source: string) {
  return PORTAL_NAMES[source] ?? source
}

export function DeadlineBadge({ job }: { job: Job }) {
  const state = deadlineState(job)
  const variant: Variant = { expired: "destructive", today: "warning", soon: "warning", later: "success", unknown: "outline" }[state] as Variant
  return <Badge variant={variant}>{deadlineText(job)}</Badge>
}

export function PortalBadge({ source }: { source: string }) {
  return <Badge variant="secondary">{portalName(source)}</Badge>
}

export const STAGE_VARIANTS: Record<string, Variant> = {
  Disiapkan: "outline", Dilamar: "info", Tes: "warning", Wawancara: "warning",
  Penawaran: "success", Diterima: "success", Ditolak: "destructive", Dibatalkan: "secondary",
}

export function StageBadge({ stage }: { stage: string }) {
  if (!stage) return <span className="text-muted-foreground">—</span>
  return <Badge variant={STAGE_VARIANTS[stage] ?? "secondary"}>{stage}</Badge>
}

export function ScoreBadge({ score }: { score: number | null | undefined }) {
  if (score === null || score === undefined) return <span className="text-muted-foreground">—</span>
  const variant: Variant = score >= 75 ? "success" : score >= 40 ? "info" : "warning"
  return <Badge variant={variant} className="tabular-nums">{score}%</Badge>
}

export function DetailBadge({ state }: { state?: string }) {
  const variant: Variant = state === "Diambil" || state === "Tersedia" ? "success" : state === "Gagal" ? "destructive" : "outline"
  return <Badge variant={variant}>{state === "Ringkas" ? "Ringkasan" : state || "—"}</Badge>
}
