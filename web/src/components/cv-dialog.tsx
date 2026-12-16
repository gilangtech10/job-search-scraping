import * as React from "react"
import { FileUpIcon, ShieldCheckIcon } from "lucide-react"

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import {
  Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle,
} from "@/components/ui/dialog"
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Spinner } from "@/components/ui/spinner"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "@/components/ui/toast"
import { useApi } from "@/lib/queries"
import { useSession } from "@/lib/store"

export function CvDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (open: boolean) => void }) {
  const api = useApi()
  const { cv, setCv } = useSession()
  const [text, setText] = React.useState(cv)
  const [reading, setReading] = React.useState(false)
  const input = React.useRef<HTMLInputElement>(null)

  // Salin CV sesi ke kolom teks setiap kali dialog dibuka (pola "sesuaikan state saat render").
  const [wasOpen, setWasOpen] = React.useState(open)
  if (open !== wasOpen) {
    setWasOpen(open)
    if (open) setText(cv)
  }

  async function read(file: File) {
    setReading(true)
    try {
      setText(await api.parseCv(file))
    } catch (error) {
      toast.add({ title: "Gagal membaca CV", description: String((error as Error).message), type: "error" })
    } finally {
      setReading(false)
    }
  }

  function apply() {
    setCv(text.trim())
    onOpenChange(false)
    toast.add({
      title: text.trim() ? "Pencocokan CV aktif" : "Pencocokan CV dimatikan",
      description: text.trim() ? "Kolom Skor CV kini tampil di tabel lowongan." : undefined,
      type: "success",
    })
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Cocokkan CV</DialogTitle>
          <DialogDescription>
            Skor menunjukkan persentase keahlian lowongan yang ditemukan di CV Anda.
          </DialogDescription>
        </DialogHeader>
        <FieldGroup>
          <Field>
            <div className="flex items-center justify-between gap-2">
              <FieldLabel htmlFor="cv-text">Teks CV</FieldLabel>
              <Button variant="outline" size="sm" disabled={reading} onClick={() => input.current?.click()}>
                {reading ? <Spinner data-icon="inline-start" /> : <FileUpIcon data-icon="inline-start" />}
                Pilih dokumen
              </Button>
              <input
                ref={input}
                type="file"
                accept=".pdf,.docx,.txt"
                className="sr-only"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  if (file) read(file)
                  e.target.value = ""
                }}
              />
            </div>
            <Textarea
              id="cv-text"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Tempel teks CV atau tulis keahlian, misalnya SQL, Python, Excel…"
              className="min-h-56"
            />
            <FieldDescription>PDF berbasis teks, DOCX, atau TXT hingga 10 MB.</FieldDescription>
          </Field>
        </FieldGroup>
        <Alert>
          <ShieldCheckIcon />
          <AlertTitle>Tetap di perangkat ini</AlertTitle>
          <AlertDescription>
            Teks CV hanya disimpan selama tab ini terbuka dan tidak dikirim ke portal lowongan.
          </AlertDescription>
        </Alert>
        <DialogFooter>
          <Button variant="ghost" onClick={() => setText("")}>Kosongkan</Button>
          <Button onClick={apply}>Terapkan</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
