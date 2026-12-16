import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import {
  ArrowDownIcon, ArrowUpIcon, CheckIcon, CloudCheckIcon, DownloadIcon, EraserIcon, FileTextIcon, PlusIcon,
  PrinterIcon, SparklesIcon, TrashIcon, WandSparklesIcon,
} from "lucide-react"

import { ResumePreview } from "@/components/resume-preview"
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "@/components/ui/toast"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { SAMPLE_RESUME } from "@/lib/demo-data"
import { useApi } from "@/lib/queries"
import { blankEntry, blankResume, isEmpty, normalizeResume, resumeText, type EntryKind } from "@/lib/resume"
import { useSession } from "@/lib/store"
import type { Resume, ResumeEntry } from "@/lib/types"
import { ResumeDraftContext, resumeQueryKey } from "@/lib/use-resume-draft"

const ENTRY_COPY: Record<EntryKind, { title: string; description: string; add: string; label: string; fields: [keyof ResumeEntry, string, string][] }> = {
  experience: {
    title: "Pengalaman kerja", description: "Urutkan dari yang terbaru. Tulis pencapaian, bukan sekadar tugas.", add: "Tambah pengalaman", label: "Pengalaman",
    fields: [["role", "Posisi", "mis. Data Analyst"], ["org", "Perusahaan", "Nama perusahaan"]],
  },
  education: {
    title: "Pendidikan", description: "Cantumkan pendidikan terakhir yang relevan.", add: "Tambah pendidikan", label: "Pendidikan",
    fields: [["degree", "Gelar & jurusan", "mis. S1 Informatika"], ["school", "Institusi", "Kampus atau sekolah"]],
  },
  projects: {
    title: "Proyek & organisasi", description: "Opsional, sangat membantu untuk fresh graduate.", add: "Tambah proyek", label: "Proyek",
    fields: [["role", "Nama proyek / peran", "mis. Dashboard Harga Pangan"], ["org", "Organisasi / klien", "Opsional"]],
  },
}

function EntryEditor({ kind, entries, onChange }: { kind: EntryKind; entries: ResumeEntry[]; onChange: (entries: ResumeEntry[]) => void }) {
  const copy = ENTRY_COPY[kind]
  const update = (index: number, patch: Partial<ResumeEntry>) =>
    onChange(entries.map((e, i) => (i === index ? { ...e, ...patch } : e)))
  const move = (index: number, step: number) => {
    const next = [...entries]
    const [item] = next.splice(index, 1)
    next.splice(index + step, 0, item)
    onChange(next)
  }
  return (
    <Card>
      <CardHeader>
        <CardTitle>{copy.title}</CardTitle>
        <CardDescription>{copy.description}</CardDescription>
        <CardAction>
          <Button variant="outline" size="sm" onClick={() => onChange([...entries, blankEntry(kind)])}>
            <PlusIcon data-icon="inline-start" />
            {copy.add}
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {!entries.length ? <p className="text-sm text-muted-foreground">Belum ada entri.</p> : null}
        {entries.map((entry, index) => (
          <div key={index} className="flex flex-col gap-3 rounded-lg border bg-muted/30 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{copy.label} {index + 1}</span>
              <div className="flex gap-0.5">
                <Button variant="ghost" size="icon-sm" disabled={index === 0} onClick={() => move(index, -1)} aria-label="Pindah ke atas"><ArrowUpIcon /></Button>
                <Button variant="ghost" size="icon-sm" disabled={index === entries.length - 1} onClick={() => move(index, 1)} aria-label="Pindah ke bawah"><ArrowDownIcon /></Button>
                <Button variant="ghost" size="icon-sm" onClick={() => onChange(entries.filter((_, i) => i !== index))} aria-label="Hapus entri"><TrashIcon /></Button>
              </div>
            </div>
            <FieldGroup className="gap-3">
              <div className="grid gap-3 sm:grid-cols-2">
                {copy.fields.map(([key, label, placeholder]) => (
                  <Field key={key}>
                    <FieldLabel htmlFor={`${kind}-${index}-${key}`}>{label}</FieldLabel>
                    <Input id={`${kind}-${index}-${key}`} placeholder={placeholder} value={String(entry[key] ?? "")} onChange={(e) => update(index, { [key]: e.target.value })} />
                  </Field>
                ))}
              </div>
              <div className="grid gap-3 sm:grid-cols-3">
                <Field>
                  <FieldLabel htmlFor={`${kind}-${index}-place`}>Lokasi</FieldLabel>
                  <Input id={`${kind}-${index}-place`} placeholder="Kota / Remote" value={entry.place} onChange={(e) => update(index, { place: e.target.value })} />
                </Field>
                <Field>
                  <FieldLabel htmlFor={`${kind}-${index}-start`}>Mulai</FieldLabel>
                  <Input id={`${kind}-${index}-start`} placeholder="Jan 2023" value={entry.start} onChange={(e) => update(index, { start: e.target.value })} />
                </Field>
                <Field>
                  <FieldLabel htmlFor={`${kind}-${index}-end`}>Selesai</FieldLabel>
                  <Input id={`${kind}-${index}-end`} placeholder="Kosong = sekarang" value={entry.end} onChange={(e) => update(index, { end: e.target.value })} />
                </Field>
              </div>
              <Field>
                <FieldLabel htmlFor={`${kind}-${index}-details`}>{kind === "education" ? "Keterangan" : "Pencapaian"}</FieldLabel>
                <Textarea
                  id={`${kind}-${index}-details`}
                  className="min-h-24"
                  placeholder={kind === "education" ? "IPK, prestasi, atau tugas akhir (opsional)" : "Satu poin per baris. Mulai dengan kata kerja dan cantumkan angka bila ada."}
                  value={entry.details}
                  onChange={(e) => update(index, { details: e.target.value })}
                />
              </Field>
            </FieldGroup>
          </div>
        ))}
      </CardContent>
    </Card>
  )
}

export default function ResumePage() {
  const api = useApi()
  const setCv = useSession((s) => s.setCv)
  const editor = React.useContext(ResumeDraftContext)
  if (!editor) throw new Error("Penyimpanan CV belum siap.")
  const stored = useQuery({ queryKey: resumeQueryKey, queryFn: () => api.resume(), staleTime: Infinity })
  const resume = editor.draft ?? (stored.isSuccess ? normalizeResume(stored.data) : null)

  const suggestions = useQuery({
    queryKey: ["resume-suggestions", resume?.skills],
    queryFn: () => api.resumeSuggestions(resume!),
    enabled: Boolean(resume),
  })

  if (!resume) {
    if (stored.isError) {
      return (
        <div className="flex items-center gap-2 p-6">
          <p>CV gagal dimuat.</p>
          <Button variant="outline" onClick={() => stored.refetch()}>Coba lagi</Button>
        </div>
      )
    }
    return <div className="p-6"><Skeleton className="h-[70vh] rounded-xl" /></div>
  }

  const set = (patch: Partial<Resume>) => editor.update(resume, patch)
  const words = resume.summary.trim() ? resume.summary.trim().split(/\s+/).length : 0
  const emailInvalid = Boolean(resume.email.trim()) && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(resume.email.trim())

  async function exportAs(format: "pdf" | "docx") {
    if (!resume!.name.trim()) {
      toast.add({ title: "Isi nama lengkap dahulu", type: "warning" })
      return
    }
    try {
      await api.exportResume(resume!, format)
      toast.add({ title: `CV tersimpan sebagai ${format.toUpperCase()}`, type: "success" })
    } catch (error) {
      toast.add({ title: "Ekspor belum tersedia", description: String((error as Error).message), type: "info" })
    }
  }

  function useForMatch() {
    if (isEmpty(resume!)) {
      toast.add({ title: "Isi CV terlebih dahulu", type: "warning" })
      return
    }
    setCv(resumeText(resume!))
    toast.add({ title: "CV dipakai untuk pencocokan", description: "Skor CV kini tampil di tabel lowongan.", type: "success" })
  }

  return (
    <div className="flex flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-2xl font-semibold tracking-tight">Buat CV</h2>
          <p className="text-sm text-muted-foreground">Susun CV ramah ATS dengan pratinjau langsung.</p>
          <div className="flex items-center gap-1 text-sm text-muted-foreground">
            <span role="status" className="inline-flex items-center gap-1">
              {!editor.draft ? <CloudCheckIcon className="size-3.5" /> : null}
              {editor.failed ? "CV gagal disimpan." : editor.draft ? "Menyimpan…" : "Tersimpan otomatis"}
            </span>
            {editor.failed ? <Button size="xs" variant="outline" onClick={editor.retry}>Coba lagi</Button> : null}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="ghost" onClick={() => set({ ...SAMPLE_RESUME, template: resume.template, lang: resume.lang })}>
            <WandSparklesIcon data-icon="inline-start" />
            Isi contoh
          </Button>
          <AlertDialog>
            <AlertDialogTrigger render={<Button variant="ghost" />}>
              <EraserIcon data-icon="inline-start" />
              Kosongkan
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Kosongkan seluruh isi CV?</AlertDialogTitle>
                <AlertDialogDescription>Tindakan ini tidak bisa dibatalkan.</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Batal</AlertDialogCancel>
                <AlertDialogAction variant="destructive" onClick={() => set({ ...blankResume(), template: resume.template, lang: resume.lang })}>Kosongkan</AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
          <Button variant="outline" onClick={useForMatch}>
            <CheckIcon data-icon="inline-start" />
            Pakai untuk Cocokkan CV
          </Button>
          <Button variant="outline" onClick={() => exportAs("docx")}>
            <FileTextIcon data-icon="inline-start" />
            DOCX
          </Button>
          <Button onClick={() => (api.mode === "demo" ? window.print() : exportAs("pdf"))}>
            {api.mode === "demo" ? <PrinterIcon data-icon="inline-start" /> : <DownloadIcon data-icon="inline-start" />}
            {api.mode === "demo" ? "Cetak / PDF" : "Ekspor PDF"}
          </Button>
        </div>
      </div>

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>Data diri</CardTitle>
              <CardDescription>Bagian paling atas CV. Gunakan email profesional.</CardDescription>
            </CardHeader>
            <CardContent>
              <FieldGroup className="gap-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field>
                    <FieldLabel htmlFor="cv-name">Nama lengkap</FieldLabel>
                    <Input id="cv-name" value={resume.name} onChange={(e) => set({ name: e.target.value })} placeholder="mis. Rina Putri Lestari" />
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="cv-headline">Judul profesional</FieldLabel>
                    <Input id="cv-headline" value={resume.headline} onChange={(e) => set({ headline: e.target.value })} placeholder="mis. Data Analyst · SQL, Python" />
                  </Field>
                  <Field data-invalid={emailInvalid || undefined}>
                    <FieldLabel htmlFor="cv-email">Email</FieldLabel>
                    <Input id="cv-email" type="email" aria-invalid={emailInvalid || undefined} value={resume.email} onChange={(e) => set({ email: e.target.value })} placeholder="nama@email.com" />
                    {emailInvalid ? <FieldDescription>Format email tampaknya belum benar.</FieldDescription> : null}
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="cv-phone">Telepon</FieldLabel>
                    <Input id="cv-phone" value={resume.phone} onChange={(e) => set({ phone: e.target.value })} placeholder="08xx-xxxx-xxxx" />
                  </Field>
                </div>
                <Field>
                  <FieldLabel htmlFor="cv-location">Domisili</FieldLabel>
                  <Input id="cv-location" value={resume.location} onChange={(e) => set({ location: e.target.value })} placeholder="Kota, Provinsi" />
                </Field>
                <Field>
                  <FieldLabel htmlFor="cv-links">Tautan</FieldLabel>
                  <Textarea id="cv-links" className="min-h-16" value={resume.links} onChange={(e) => set({ links: e.target.value })} placeholder={"linkedin.com/in/nama\ngithub.com/nama"} />
                  <FieldDescription>Satu tautan per baris: LinkedIn, GitHub, atau portofolio.</FieldDescription>
                </Field>
              </FieldGroup>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Ringkasan</CardTitle>
              <CardDescription>2–4 kalimat tentang keahlian utama dan nilai yang Anda bawa.</CardDescription>
              <CardAction><Badge variant={words > 80 ? "warning" : "secondary"} className="tabular-nums">{words} kata</Badge></CardAction>
            </CardHeader>
            <CardContent>
              <Textarea className="min-h-28" value={resume.summary} onChange={(e) => set({ summary: e.target.value })} placeholder="Contoh: Data analyst dengan 3 tahun pengalaman…" />
            </CardContent>
          </Card>

          {(["experience", "education", "projects"] as EntryKind[]).map((kind) => (
            <EntryEditor key={kind} kind={kind} entries={resume[kind]} onChange={(entries) => set({ [kind]: entries })} />
          ))}

          <Card>
            <CardHeader>
              <CardTitle>Keahlian</CardTitle>
              <CardDescription>Pisahkan dengan koma. Gunakan istilah yang sama dengan lowongan.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <Textarea className="min-h-20" value={resume.skills} onChange={(e) => set({ skills: e.target.value })} placeholder="SQL, Python, Power BI, Komunikasi" />
              {suggestions.data?.length ? (
                <div className="flex flex-col gap-2">
                  <span className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <SparklesIcon className="size-3.5" />
                    Sering dicari di lowongan Anda
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {suggestions.data.map((skill) => (
                      <Tooltip key={skill}>
                        <TooltipTrigger render={
                          <Button variant="outline" size="xs" className="rounded-full"
                            onClick={() => set({ skills: resume.skills.trim() ? `${resume.skills.trim().replace(/,$/, "")}, ${skill}` : skill })} />
                        }>
                          <PlusIcon data-icon="inline-start" />
                          {skill}
                        </TooltipTrigger>
                        <TooltipContent>Tambahkan hanya bila memang Anda kuasai</TooltipContent>
                      </Tooltip>
                    ))}
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Sertifikasi & bahasa</CardTitle>
              <CardDescription>Satu item per baris.</CardDescription>
            </CardHeader>
            <CardContent>
              <FieldGroup className="gap-4">
                <Field>
                  <FieldLabel htmlFor="cv-certs">Sertifikasi</FieldLabel>
                  <Textarea id="cv-certs" className="min-h-20" value={resume.certifications} onChange={(e) => set({ certifications: e.target.value })} placeholder="mis. Google Data Analytics (2023)" />
                </Field>
                <Field>
                  <FieldLabel htmlFor="cv-langs">Bahasa</FieldLabel>
                  <Textarea id="cv-langs" className="min-h-16" value={resume.languages} onChange={(e) => set({ languages: e.target.value })} placeholder="mis. Inggris — profesional" />
                </Field>
              </FieldGroup>
            </CardContent>
          </Card>
        </div>

        <div className="flex min-w-0 flex-col gap-3 xl:sticky xl:top-20">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <ToggleGroup variant="outline" size="sm" value={[resume.template]} onValueChange={(v) => v[0] && set({ template: v[0] as Resume["template"] })}>
              <ToggleGroupItem value="ats">ATS klasik</ToggleGroupItem>
              <ToggleGroupItem value="modern">Modern</ToggleGroupItem>
            </ToggleGroup>
            <Select
              items={[{ label: "Judul bagian: Indonesia", value: "id" }, { label: "Section titles: English", value: "en" }]}
              value={resume.lang}
              onValueChange={(v) => set({ lang: (v ?? "id") as Resume["lang"] })}
            >
              <SelectTrigger size="sm" className="w-52"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  <SelectItem value="id">Judul bagian: Indonesia</SelectItem>
                  <SelectItem value="en">Section titles: English</SelectItem>
                </SelectGroup>
              </SelectContent>
            </Select>
          </div>
          <div className="rounded-xl border bg-muted/50 p-4 md:p-6">
            <ResumePreview resume={resume} />
          </div>
        </div>
      </div>
    </div>
  )
}
