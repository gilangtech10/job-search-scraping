import * as React from "react"
import { BuildingIcon, ClipboardCheckIcon, KanbanSquareIcon, StickyNoteIcon, TableIcon } from "lucide-react"
import { useNavigate } from "react-router"

import { DeadlineBadge, PortalBadge, STAGE_VARIANTS } from "@/components/job-badges"
import { JobsTable } from "@/components/jobs-table"
import { TrackDialog } from "@/components/track-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { ScrollArea, ScrollBar } from "@/components/ui/scroll-area"
import { Skeleton } from "@/components/ui/skeleton"
import { toast } from "@/components/ui/toast"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { useLibrary, useMeta, useTrack } from "@/lib/queries"
import type { Job, LibraryRecord } from "@/lib/types"
import { cn } from "@/lib/utils"

function BoardCard({ record, onOpen }: { record: LibraryRecord; onOpen: (job: Job) => void }) {
  return (
    <button
      type="button"
      draggable
      onDragStart={(e) => {
        e.dataTransfer.setData("text/plain", record.key)
        e.dataTransfer.effectAllowed = "move"
      }}
      onClick={() => onOpen(record.job)}
      className="flex w-full cursor-grab flex-col gap-2 rounded-lg border bg-card p-3 text-left text-sm shadow-xs transition-colors outline-none hover:border-ring/60 focus-visible:ring-3 focus-visible:ring-ring/50 active:cursor-grabbing"
    >
      <span className="line-clamp-2 font-medium">{record.job.title}</span>
      <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <BuildingIcon className="size-3" />
        <span className="truncate">{record.job.company || "—"}</span>
      </span>
      {record.note ? (
        <span className="flex items-start gap-1.5 rounded-md bg-muted/60 px-2 py-1.5 text-xs text-muted-foreground">
          <StickyNoteIcon className="mt-0.5 size-3 shrink-0" />
          <span className="line-clamp-2">{record.note}</span>
        </span>
      ) : null}
      <span className="flex flex-wrap gap-1">
        <PortalBadge source={record.job.source} />
        <DeadlineBadge job={record.job} />
      </span>
    </button>
  )
}

export default function ApplicationsPage() {
  const navigate = useNavigate()
  const meta = useMeta()
  const library = useLibrary()
  const track = useTrack()
  const [view, setView] = React.useState("board")
  const [editing, setEditing] = React.useState<Job | null>(null)
  const [over, setOver] = React.useState<string | null>(null)
  const records = (library.data ?? []).filter((r) => r.stage)
  const stages = meta.data?.stages ?? []

  function drop(stage: string, key: string) {
    const record = records.find((r) => r.key === key)
    setOver(null)
    if (!record || record.stage === stage) return
    track.mutate({ job: record.job, stage, note: record.note })
    toast.add({ title: `Dipindah ke ${stage}`, description: record.job.title, type: "success" })
  }

  return (
    <div className="flex min-w-0 flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-2xl font-semibold tracking-tight">Lamaran</h2>
          <p className="text-sm text-muted-foreground">
            Seret kartu untuk mengubah tahap. Klik kartu untuk menulis catatan. Aplikasi tidak mengirim lamaran.
          </p>
        </div>
        <ToggleGroup variant="outline" size="sm" value={[view]} onValueChange={(v) => v[0] && setView(v[0])}>
          <ToggleGroupItem value="board"><KanbanSquareIcon data-icon="inline-start" />Papan</ToggleGroupItem>
          <ToggleGroupItem value="table"><TableIcon data-icon="inline-start" />Tabel</ToggleGroupItem>
        </ToggleGroup>
      </div>

      {library.isLoading ? <Skeleton className="h-96 w-full rounded-xl" /> : !records.length ? (
        <Empty className="rounded-xl border border-dashed py-16">
          <EmptyHeader>
            <EmptyMedia variant="icon"><ClipboardCheckIcon /></EmptyMedia>
            <EmptyTitle>Belum ada lamaran</EmptyTitle>
            <EmptyDescription>Buka detail lowongan lalu pilih Lacak untuk mulai memantau tahapnya.</EmptyDescription>
          </EmptyHeader>
          <EmptyContent><Button onClick={() => navigate("/")}>Cari lowongan</Button></EmptyContent>
        </Empty>
      ) : view === "table" ? (
        <JobsTable jobs={records.map((r) => r.job)} storageKey="table:applications" empty={null} />
      ) : (
        <ScrollArea className="w-full">
          <div className="flex gap-3 pb-4">
            {stages.map((stage) => {
              const items = records.filter((r) => r.stage === stage)
              return (
                <div
                  key={stage}
                  onDragOver={(e) => {
                    e.preventDefault()
                    setOver(stage)
                  }}
                  onDragLeave={() => setOver((current) => (current === stage ? null : current))}
                  onDrop={(e) => drop(stage, e.dataTransfer.getData("text/plain"))}
                  className={cn(
                    "flex w-64 shrink-0 flex-col gap-2 rounded-xl border bg-muted/40 p-2 transition-colors",
                    over === stage && "border-ring bg-accent"
                  )}
                >
                  <div className="flex items-center justify-between px-1 py-1">
                    <Badge variant={STAGE_VARIANTS[stage] ?? "secondary"}>{stage}</Badge>
                    <span className="text-xs text-muted-foreground tabular-nums">{items.length}</span>
                  </div>
                  <div className="flex min-h-24 flex-col gap-2">
                    {items.map((record) => <BoardCard key={record.key} record={record} onOpen={setEditing} />)}
                    {!items.length ? (
                      <div className="flex h-20 items-center justify-center rounded-lg border border-dashed text-xs text-muted-foreground">
                        Seret ke sini
                      </div>
                    ) : null}
                  </div>
                </div>
              )
            })}
          </div>
          <ScrollBar orientation="horizontal" />
        </ScrollArea>
      )}
      <TrackDialog job={editing} onOpenChange={(open) => !open && setEditing(null)} />
    </div>
  )
}
