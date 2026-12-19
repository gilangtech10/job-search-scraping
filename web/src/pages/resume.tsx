import * as React from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"
import {
  ArrowDownIcon, ArrowUpIcon, CheckIcon, CloudCheckIcon, CopyIcon, DownloadIcon, FilePlusIcon, FileTextIcon, FileUserIcon,
  ChevronDownIcon, PencilIcon, PlusIcon, PrinterIcon, SparklesIcon, TrashIcon,
} from "lucide-react"

import { PhotoField } from "@/components/resume-photo"
import { ResumePreview } from "@/components/resume-preview"
import { Checklist, DesignToolbar, StartScreen, type SetResume } from "@/components/resume-tools"
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "@/components/ui/toast"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { useApi } from "@/lib/queries"
import { DEFAULT_LABEL, blankEntry, blankResume, isEmpty, normalizeResume, resumeText, type EntryKind } from "@/lib/resume"
import { sampleLeftovers, validEmail, wordCount } from "@/lib/resume-check"
import { SAMPLES } from "@/lib/resume-samples"
import { local } from "@/lib/storage"
import { useSession } from "@/lib/store"
import type { Resume, ResumeEntry, ResumeRecord } from "@/lib/types"
import { ResumeDraftContext, resumesQueryKey } from "@/lib/use-resume-draft"

const ACTIVE_KEY = "lokerdesk-cv-aktif"

const ENTRY_COPY: Record<EntryKind, { title: string; description: string; add: string; label: string; fields: [keyof ResumeEntry, string, string][] }> = {
  experience: {
    title: "Pengalaman kerja", description: "Urutkan dari yang terbaru. Tulis pencapaian, bukan sekadar tugas.", add: "Tambah pengalaman", label: "Pengalaman",
    fields: [["role", "Posisi", "mis. Staf Administrasi"], ["org", "Perusahaan", "Nama perusahaan"]],
  },
  education: {
    title: "Pendidikan", description: "Mulai dari pendidikan terakhir.", add: "Tambah pendidikan", label: "Pendidikan",
    fields: [["degree", "Gelar & jurusan", "mis. S1 Manajemen"], ["school", "Institusi", "Kampus atau sekolah"]],
  },
  projects: {
    title: "Proyek & organisasi", description: "Opsional. Organisasi, kepanitiaan, dan relawan sangat membantu fresh graduate.", add: "Tambah proyek", label: "Proyek",
    fields: [["role", "Nama proyek / peran", "mis. Ketua Panitia Seminar"], ["org", "Organisasi / klien", "Opsional"]],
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
  const client = useQueryClient()
  const editor = React.useContext(ResumeDraftContext)
  if (!editor) throw new Error("Penyimpanan CV belum siap.")
  const stored = useQuery({ queryKey: resumesQueryKey, queryFn: () => api.resumes(), staleTime: Infinity })
  const [activeId, setActiveId] = React.useState(() => local.get(ACTIVE_KEY))

  if (!stored.data) {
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

  const { drafts, discard } = editor
  const records = stored.data.map((r) => drafts[r.id] ?? r)
  const active = records.find((r) => r.id === activeId) ?? records[0]

  function select(id: string) {
    local.set(ACTIVE_KEY, id)
    setActiveId(id)
  }

  async function create(label: string, resume: Resume) {
    try {
      const record = await api.addResume(label, resume)
      client.setQueryData<ResumeRecord[]>(resumesQueryKey, (list) => [...(list ?? []), record])
      select(record.id)
    } catch (error) {
      toast.add({ title: "CV baru gagal dibuat", description: String((error as Error).message), type: "error" })
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteResume(id)
      client.setQueryData<ResumeRecord[]>(resumesQueryKey, (list) => list?.filter((r) => r.id !== id))
      discard(id)
      toast.add({ title: "CV dihapus", type: "success" })
    } catch (error) {
      toast.add({ title: "CV gagal dihapus", description: String((error as Error).message), type: "error" })
    }
  }

  if (!active) return <StartScreen onCreate={create} />
  return <ResumeEditor key={active.id} record={active} records={records} onSelect={select} onCreate={create} onRemove={remove} />
}

type EditorProps = {
  record: ResumeRecord
  records: ResumeRecord[]
  onSelect: (id: string) => void
  onCreate: (label: string, resume: Resume) => void
  onRemove: (id: string) => void
}

const labelOf = (record: ResumeRecord) => record.label.trim() || DEFAULT_LABEL

/** Pilih, beri nama, salin, dan hapus CV. */
function ResumePicker({ record, records, onSelect, onCreate, onRemove, onRename }: EditorProps & { onRename: (label: string) => void }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Select items={records.map((r) => ({ label: labelOf(r), value: r.id }))} value={record.id} onValueChange={(v) => v && onSelect(v)}>
        <SelectTrigger className="w-64 max-w-full" aria-label="CV yang disunting"><SelectValue /></SelectTrigger>
        <SelectContent>
          <SelectGroup>
            {records.map((r) => <SelectItem key={r.id} value={r.id}>{labelOf(r)}</SelectItem>)}
          </SelectGroup>
        </SelectContent>
      </Select>
      <Popover>
        <PopoverTrigger render={<Button variant="ghost" size="icon" aria-label="Ubah nama CV" />}><PencilIcon /></PopoverTrigger>
        <PopoverContent align="start">
          <Field>
            <FieldLabel htmlFor="cv-label">Nama CV</FieldLabel>
            <Input id="cv-label" maxLength={60} value={record.label} onChange={(e) => onRename(e.target.value)} placeholder="mis. Lamaran admin" />
            <FieldDescription>Hanya tampil di aplikasi, tidak ikut dicetak.</FieldDescription>
          </Field>
        </PopoverContent>
      </Popover>
      <DropdownMenu>
        <DropdownMenuTrigger render={<Button variant="outline" />}>
          <PlusIcon data-icon="inline-start" />
          CV baru
        </DropdownMenuTrigger>
        <DropdownMenuContent className="w-64">
          <DropdownMenuGroup>
            <DropdownMenuItem onClick={() => onCreate(`Salinan ${labelOf(record)}`.slice(0, 60), record.resume)}><CopyIcon />Salin CV ini</DropdownMenuItem>
            <DropdownMenuItem onClick={() => onCreate("CV baru", blankResume())}><FilePlusIcon />Lembar kosong</DropdownMenuItem>
          </DropdownMenuGroup>
          <DropdownMenuSeparator />
          <DropdownMenuGroup>
            <DropdownMenuLabel>Mulai dari contoh</DropdownMenuLabel>
            {SAMPLES.map((s) => (
              <DropdownMenuItem key={s.key} onClick={() => onCreate(`Contoh ${s.label}`, s.resume)}><FileUserIcon />{s.label}</DropdownMenuItem>
            ))}
          </DropdownMenuGroup>
        </DropdownMenuContent>
      </DropdownMenu>
      <AlertDialog>
        <AlertDialogTrigger render={<Button variant="ghost" />}>
          <TrashIcon data-icon="inline-start" />
          Hapus
        </AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Hapus “{labelOf(record)}”?</AlertDialogTitle>
            <AlertDialogDescription>Seluruh isi CV ini dihapus dan tidak bisa dikembalikan.</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Batal</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={() => onRemove(record.id)}>Hapus</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}

function MenuText({ title, hint }: { title: string; hint: string }) {
  return (
    <span className="flex flex-col">
      <span>{title}</span>
      <span className="text-xs text-muted-foreground">{hint}</span>
    </span>
  )
}

function ResumeEditor(props: EditorProps) {
  const { record } = props
  const api = useApi()
  const setCv = useSession((s) => s.setCv)
  const editor = React.useContext(ResumeDraftContext)!
  const [pages, setPages] = React.useState(1)
  const resume = React.useMemo(() => normalizeResume(record.resume), [record.resume])
  const pending = record.id in editor.drafts
  const failed = editor.hasFailed(record.id)

  const suggestions = useQuery({
    queryKey: ["resume-suggestions", record.id, resume.skills],
    queryFn: () => api.resumeSuggestions(resume),
  })

  const set: SetResume = (patch) => editor.update(record, { resume: patch })
  const words = wordCount(resume.summary)
  const emailInvalid = Boolean(resume.email.trim()) && !validEmail(resume.email)

  function addSkill(skill: string) {
    const current = resume.skills.trim().replace(/,$/, "")
    // Baris terakhir yang berlabel ("Alat: …") tidak boleh ikut menampung keahlian umum.
    const separator = /:\s/.test(current.split("\n").at(-1) ?? "") ? "\n" : ", "
    set({ skills: current ? current + separator + skill : skill })
  }

  async function download(format: "pdf" | "docx" | "print") {
    if (!resume.name.trim()) {
      toast.add({ title: "Isi nama lengkap dahulu", type: "warning" })
      return
    }
    const leftovers = sampleLeftovers(resume)
    const warning = leftovers.length ? `Masih ada isi contoh: ${leftovers.join(", ")}. Ganti sebelum dikirim.` : ""
    if (format === "print") {
      if (warning) toast.add({ title: "Periksa dulu CV Anda", description: warning, type: "warning" })
      // Beri waktu menu menutup sebelum dialog cetak menahan halaman.
      window.setTimeout(() => window.print(), 200)
      return
    }
    try {
      await api.exportResume(resume, format)
      toast.add({
        title: "CV diunduh", description: warning || "Berkasnya ada di folder unduhan peramban.",
        type: warning ? "warning" : "success",
      })
    } catch (error) {
      toast.add({ title: "CV gagal diunduh", description: String((error as Error).message), type: "error" })
    }
  }

  function useForMatch() {
    if (isEmpty(resume)) {
      toast.add({ title: "Isi CV terlebih dahulu", type: "warning" })
      return
    }
    setCv(resumeText(resume))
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
              {!pending ? <CloudCheckIcon className="size-3.5" /> : null}
              {failed ? "CV gagal disimpan." : pending ? "Menyimpan…" : "Tersimpan otomatis"}
            </span>
            {failed ? <Button size="xs" variant="outline" onClick={editor.retry}>Coba lagi</Button> : null}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={useForMatch}>
            <CheckIcon data-icon="inline-start" />
            Pakai untuk Cocokkan CV
          </Button>
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button />}>
              <DownloadIcon data-icon="inline-start" />
              Unduh CV
              <ChevronDownIcon data-icon="inline-end" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-64">
              {api.mode === "demo" ? (
                <DropdownMenuItem onClick={() => download("print")}>
                  <PrinterIcon />
                  <MenuText title="Cetak atau simpan PDF" hint="Pilih “Simpan sebagai PDF” di dialog cetak" />
                </DropdownMenuItem>
              ) : (
                <DropdownMenuItem onClick={() => download("pdf")}>
                  <DownloadIcon />
                  <MenuText title="PDF" hint="Untuk dikirim ke perusahaan" />
                </DropdownMenuItem>
              )}
              <DropdownMenuItem disabled={api.mode === "demo"} onClick={() => download("docx")}>
                <FileTextIcon />
                <MenuText title="Word (DOCX)" hint={api.mode === "demo" ? "Tersedia di aplikasi lengkap" : "Untuk disunting lagi"} />
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      <ResumePicker {...props} onRename={(label) => editor.update(record, { label })} />

      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-4">
          <Checklist resume={resume} pages={pages} />
          <Card>
            <CardHeader>
              <CardTitle>Data diri</CardTitle>
              <CardDescription>Bagian paling atas CV. Gunakan email profesional.</CardDescription>
            </CardHeader>
            <CardContent>
              <FieldGroup className="gap-4">
                <PhotoField photo={resume.photo} onChange={(photo) => set({ photo })} />
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field>
                    <FieldLabel htmlFor="cv-name">Nama lengkap</FieldLabel>
                    <Input id="cv-name" value={resume.name} onChange={(e) => set({ name: e.target.value })} placeholder="mis. Rina Putri Lestari" />
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="cv-headline">Judul profesional</FieldLabel>
                    <Input id="cv-headline" value={resume.headline} onChange={(e) => set({ headline: e.target.value })} placeholder="mis. Staf Administrasi · Keuangan" />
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
              <Textarea aria-label="Ringkasan" className="min-h-28" value={resume.summary} onChange={(e) => set({ summary: e.target.value })} placeholder="Contoh: Staf administrasi dengan 3 tahun pengalaman mengelola dokumen dan laporan keuangan…" />
            </CardContent>
          </Card>

          {(["experience", "education", "projects"] as EntryKind[]).map((kind) => (
            <EntryEditor key={kind} kind={kind} entries={resume[kind]} onChange={(entries) => set({ [kind]: entries })} />
          ))}

          <Card>
            <CardHeader>
              <CardTitle>Keahlian</CardTitle>
              <CardDescription>Pisahkan dengan koma. Untuk mengelompokkan, tulis per baris, misalnya “Alat: Excel, Canva”.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <Textarea aria-label="Keahlian" className="min-h-20" value={resume.skills} onChange={(e) => set({ skills: e.target.value })} placeholder={"Alat: Microsoft Excel, Canva\nKeahlian: Komunikasi, Negosiasi"} />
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
                            onClick={() => addSkill(skill)} />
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
              <CardTitle>Informasi pendukung</CardTitle>
              <CardDescription>Semuanya opsional. Satu item per baris.</CardDescription>
            </CardHeader>
            <CardContent>
              <FieldGroup className="gap-4">
                <Field>
                  <FieldLabel htmlFor="cv-certs">Sertifikasi & pelatihan</FieldLabel>
                  <Textarea id="cv-certs" className="min-h-20" value={resume.certifications} onChange={(e) => set({ certifications: e.target.value })} placeholder="mis. Brevet Pajak A & B (2023)" />
                </Field>
                <Field>
                  <FieldLabel htmlFor="cv-publications">Publikasi</FieldLabel>
                  <Textarea id="cv-publications" className="min-h-16" value={resume.publications} onChange={(e) => set({ publications: e.target.value })} placeholder="Nama, A. (2024). Judul artikel. Nama Jurnal, 12(2), 45–58. https://doi.org/…" />
                  <FieldDescription>Jurnal, prosiding, atau buku. Tulis satu sitasi per baris, mulai dari yang terbaru.</FieldDescription>
                </Field>
                <Field>
                  <FieldLabel htmlFor="cv-awards">Penghargaan</FieldLabel>
                  <Textarea id="cv-awards" className="min-h-16" value={resume.awards} onChange={(e) => set({ awards: e.target.value })} placeholder="mis. Karyawan Terbaik (2024)" />
                </Field>
                <Field>
                  <FieldLabel htmlFor="cv-langs">Bahasa</FieldLabel>
                  <Textarea id="cv-langs" className="min-h-16" value={resume.languages} onChange={(e) => set({ languages: e.target.value })} placeholder="mis. Inggris — profesional" />
                </Field>
                <Field>
                  <FieldLabel htmlFor="cv-custom-title">Judul bagian tambahan</FieldLabel>
                  <Input id="cv-custom-title" value={resume.customTitle} onChange={(e) => set({ customTitle: e.target.value })} placeholder="mis. Lisensi, Publikasi, atau Referensi" />
                </Field>
                <Field>
                  <FieldLabel htmlFor="cv-custom">Isi bagian tambahan</FieldLabel>
                  <Textarea id="cv-custom" className="min-h-16" value={resume.custom} onChange={(e) => set({ custom: e.target.value })} placeholder={"SIM A dan SIM C\nBersedia ditempatkan di luar kota"} />
                </Field>
              </FieldGroup>
            </CardContent>
          </Card>
        </div>

        {/* Di layar lebar pratinjau bergulir sendiri, jadi halaman 2 terlihat tanpa menggulir formulir sampai habis. */}
        <div className="flex min-w-0 flex-col gap-3 xl:sticky xl:top-20 xl:max-h-[calc(100svh-6rem)]">
          <DesignToolbar resume={resume} set={set} />
          <div
            role="region" aria-label="Pratinjau CV" tabIndex={0}
            className="rounded-xl border bg-muted/50 p-4 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 md:p-6 xl:min-h-0 xl:overflow-y-auto xl:[scrollbar-gutter:stable]"
          >
            <ResumePreview resume={resume} pages={pages} onPages={setPages} />
          </div>
        </div>
      </div>
    </div>
  )
}
