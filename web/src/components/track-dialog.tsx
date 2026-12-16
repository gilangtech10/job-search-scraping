import * as React from "react"
import { TrashIcon } from "lucide-react"

import { Button } from "@/components/ui/button"
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "@/components/ui/toast"
import { useLibrary, useMeta, useTrack } from "@/lib/queries"
import type { Job } from "@/lib/types"

export function TrackDialog({ job, onOpenChange, defaultStage }: {
  job: Job | null
  onOpenChange: (open: boolean) => void
  defaultStage?: string
}) {
  const meta = useMeta()
  const library = useLibrary()
  const track = useTrack()
  const record = job ? library.byKey.get(job._key) : undefined
  const stages = meta.data?.stages ?? []
  const [stage, setStage] = React.useState("")
  const [note, setNote] = React.useState("")

  // Isi ulang formulir hanya saat dialog dibuka untuk lowongan (lain).
  const [openedKey, setOpenedKey] = React.useState<string | undefined>(undefined)
  if (job?._key !== openedKey) {
    setOpenedKey(job?._key)
    if (job) {
      setStage(record?.stage || defaultStage || stages[0] || "Disiapkan")
      setNote(record?.note ?? "")
    }
  }

  async function save(nextStage: string) {
    if (!job) return
    await track.mutateAsync({ job, stage: nextStage, note })
    onOpenChange(false)
    toast.add({
      title: nextStage ? `Tahap: ${nextStage}` : "Pelacakan dihapus",
      description: job.title,
      type: "success",
    })
  }

  const items = stages.map((s) => ({ label: s, value: s }))
  return (
    <Dialog open={Boolean(job)} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>{record?.stage ? "Ubah tahap lamaran" : "Lacak lamaran"}</DialogTitle>
          <DialogDescription className="line-clamp-2">
            {job?.title}{job?.company ? ` · ${job.company}` : ""}
          </DialogDescription>
        </DialogHeader>
        <FieldGroup>
          <Field>
            <FieldLabel>Tahap</FieldLabel>
            <Select items={items} value={stage} onValueChange={(value) => setStage(String(value))}>
              <SelectTrigger className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  {items.map((item) => (
                    <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
          </Field>
          <Field>
            <FieldLabel htmlFor="track-note">Catatan pribadi</FieldLabel>
            <Textarea
              id="track-note"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Tanggal wawancara, kontak, atau langkah berikutnya…"
              className="min-h-28"
            />
          </Field>
        </FieldGroup>
        <DialogFooter className="sm:justify-between">
          {record?.stage ? (
            <Button variant="ghost" onClick={() => save("")} disabled={track.isPending}>
              <TrashIcon data-icon="inline-start" />
              Hapus pelacakan
            </Button>
          ) : <span />}
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => onOpenChange(false)}>Batal</Button>
            <Button onClick={() => save(stage)} disabled={track.isPending}>Simpan</Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
