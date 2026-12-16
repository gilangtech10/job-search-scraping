import {
  BookmarkIcon, BuildingIcon, ClipboardCheckIcon, ExternalLinkIcon, MapPinIcon,
} from "lucide-react"

import { DeadlineBadge, DetailBadge, PortalBadge, ScoreBadge, StageBadge } from "@/components/job-badges"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Separator } from "@/components/ui/separator"
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from "@/components/ui/sheet"
import { formatDate, payText, skillList } from "@/lib/jobs"
import { useFavorite, useLibrary } from "@/lib/queries"
import type { Job, Score } from "@/lib/types"

const SECTIONS: [keyof Job, string][] = [
  ["description", "Deskripsi"], ["qualifications", "Kualifikasi"], ["responsibilities", "Tanggung jawab"],
  ["benefits", "Tunjangan"],
]

const FACTS: [keyof Job, string][] = [
  ["employment_type", "Tipe kerja"], ["work_arrangement", "Pola kerja"], ["experience", "Pengalaman"],
  ["education", "Pendidikan"], ["seniority_level", "Level"], ["industry", "Industri"],
  ["applicants", "Pelamar"], ["openings", "Kuota"],
]

export function JobSheet({ job, score, onOpenChange, onTrack }: {
  job: Job | null
  score?: Score
  onOpenChange: (open: boolean) => void
  onTrack: (job: Job) => void
}) {
  const library = useLibrary()
  const favorite = useFavorite()
  const record = job ? library.byKey.get(job._key) : undefined
  const skills = job ? skillList(job) : []
  return (
    <Sheet open={Boolean(job)} onOpenChange={onOpenChange}>
      <SheetContent className="flex w-full flex-col gap-0 p-0 sm:max-w-xl">
        {job ? (
          <>
            <SheetHeader className="gap-3 border-b p-6">
              <div className="flex flex-wrap items-center gap-1.5">
                <PortalBadge source={job.source} />
                <DeadlineBadge job={job} />
                {record?.stage ? <StageBadge stage={record.stage} /> : null}
                <DetailBadge state={job._state} />
              </div>
              <SheetTitle className="text-xl leading-tight">{job.title}</SheetTitle>
              <SheetDescription className="flex flex-wrap items-center gap-x-4 gap-y-1">
                <span className="inline-flex items-center gap-1.5"><BuildingIcon className="size-3.5" />{job.company || "—"}</span>
                <span className="inline-flex items-center gap-1.5"><MapPinIcon className="size-3.5" />{job.location || "—"}</span>
              </SheetDescription>
            </SheetHeader>
            <ScrollArea className="min-h-0 flex-1">
              <div className="flex flex-col gap-6 p-6">
                <dl className="grid grid-cols-2 gap-x-6 gap-y-4 text-sm">
                  <div className="col-span-2 flex flex-col gap-1">
                    <dt className="text-xs text-muted-foreground">Gaji</dt>
                    <dd className="text-base font-semibold tabular-nums">{payText(job) || "Tidak dicantumkan"}</dd>
                  </div>
                  <div className="flex flex-col gap-1">
                    <dt className="text-xs text-muted-foreground">Diposting</dt>
                    <dd>{formatDate(job.posted_date) !== "—" ? formatDate(job.posted_date) : job.posted_text || "—"}</dd>
                  </div>
                  <div className="flex flex-col gap-1">
                    <dt className="text-xs text-muted-foreground">Batas lamaran</dt>
                    <dd>{formatDate(job.deadline)}</dd>
                  </div>
                  {FACTS.filter(([k]) => job[k] !== undefined && job[k] !== "").map(([k, label]) => (
                    <div key={String(k)} className="flex flex-col gap-1">
                      <dt className="text-xs text-muted-foreground">{label}</dt>
                      <dd>{String(job[k])}</dd>
                    </div>
                  ))}
                </dl>

                {score && score.score !== null ? (
                  <>
                    <Separator />
                    <section className="flex flex-col gap-3">
                      <div className="flex items-center justify-between">
                        <h3 className="text-sm font-medium">Kecocokan dengan CV</h3>
                        <ScoreBadge score={score.score} />
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {score.found.map((s) => <Badge key={s} variant="success">{s}</Badge>)}
                        {score.missing.map((s) => <Badge key={s} variant="outline">{s}</Badge>)}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Hijau: ada di CV. Garis: belum ditemukan. Skor tidak mengukur peluang diterima.
                      </p>
                    </section>
                  </>
                ) : skills.length ? (
                  <>
                    <Separator />
                    <section className="flex flex-col gap-3">
                      <h3 className="text-sm font-medium">Keahlian</h3>
                      <div className="flex flex-wrap gap-1.5">
                        {skills.map((s) => <Badge key={s} variant="secondary">{s}</Badge>)}
                      </div>
                    </section>
                  </>
                ) : null}

                {SECTIONS.filter(([k]) => job[k]).map(([k, label]) => (
                  <section key={String(k)} className="flex flex-col gap-2">
                    <Separator />
                    <h3 className="pt-4 text-sm font-medium">{label}</h3>
                    <p className="text-sm leading-relaxed whitespace-pre-line text-muted-foreground">{String(job[k])}</p>
                  </section>
                ))}
              </div>
            </ScrollArea>
            <SheetFooter className="flex-row gap-2 border-t p-4">
              <Button
                variant="outline"
                onClick={() => favorite.mutate({ jobs: [job], favorite: !record?.favorite })}
              >
                <BookmarkIcon data-icon="inline-start" className={record?.favorite ? "fill-current" : undefined} />
                {record?.favorite ? "Hapus favorit" : "Favorit"}
              </Button>
              <Button variant="outline" onClick={() => onTrack(job)}>
                <ClipboardCheckIcon data-icon="inline-start" />
                {record?.stage ? "Ubah tahap" : "Lacak"}
              </Button>
              {job.url ? (
                <Button className="ml-auto" render={<a href={job.url} target="_blank" rel="noreferrer" />} nativeButton={false}>
                  Buka lowongan
                  <ExternalLinkIcon data-icon="inline-end" />
                </Button>
              ) : null}
            </SheetFooter>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  )
}
