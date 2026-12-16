import * as React from "react"
import {
  ArchiveIcon, CheckCircle2Icon, CircleAlertIcon, CircleDashedIcon, ClockIcon, FlaskConicalIcon, FolderOpenIcon,
  Layers3Icon, ListFilterIcon, MapPinIcon, MinusIcon, OctagonXIcon, PlusIcon, ScrollTextIcon, SearchIcon,
  SparklesIcon, SquareIcon, XIcon,
} from "lucide-react"
import { useNavigate } from "react-router"

import { JobsTable } from "@/components/jobs-table"
import { portalName } from "@/components/job-badges"
import { SuggestInput } from "@/components/suggest-input"
import { Alert, AlertAction, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle, CardAction } from "@/components/ui/card"
import { Checkbox } from "@/components/ui/checkbox"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Field, FieldDescription, FieldGroup, FieldLabel, FieldLegend, FieldSet } from "@/components/ui/field"
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupInput } from "@/components/ui/input-group"
import { Label } from "@/components/ui/label"
import { Popover, PopoverContent, PopoverDescription, PopoverHeader, PopoverTitle, PopoverTrigger } from "@/components/ui/popover"
import { Progress } from "@/components/ui/progress"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Spinner } from "@/components/ui/spinner"
import { toast } from "@/components/ui/toast"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { useApi, useArchive, useMeta } from "@/lib/queries"
import { useSession, type Scope } from "@/lib/store"
import type { Job, PortalState, Run } from "@/lib/types"
import { useRun } from "@/lib/use-run"

const QUICK = ["Data Analyst", "IT Support", "Frontend Developer", "UI/UX Designer"]
const AGE = [
  { label: "Semua waktu", value: "" }, { label: "24 jam terakhir", value: "day" },
  { label: "7 hari terakhir", value: "week" }, { label: "30 hari terakhir", value: "month" },
]
const WORK = [
  { label: "Semua pola kerja", value: "" }, { label: "Di kantor", value: "onsite" },
  { label: "Remote", value: "remote" }, { label: "Hybrid", value: "hybrid" },
]

function PortalPicker({ portals, disabled }: { portals: Record<string, string>; disabled: boolean }) {
  const { options, setOptions } = useSession()
  const selected = new Set(options.sources)
  const all = Object.keys(portals)
  const toggle = (name: string, on: boolean) =>
    setOptions({ sources: all.filter((p) => (p === name ? on : selected.has(p))) })
  return (
    <Popover>
      <PopoverTrigger render={<Button variant="outline" className="w-full justify-start" disabled={disabled} />}>
        <Layers3Icon data-icon="inline-start" />
        {selected.size === all.length ? "Semua portal" : `${selected.size} portal`}
        <Badge variant="secondary" className="ml-auto tabular-nums">{selected.size}/{all.length}</Badge>
      </PopoverTrigger>
      <PopoverContent align="start" className="w-64">
        <FieldSet>
          <div className="flex items-center justify-between">
            <FieldLegend variant="label">Portal</FieldLegend>
            <Button variant="link" size="xs" onClick={() => setOptions({ sources: selected.size === all.length ? [] : all })}>
              {selected.size === all.length ? "Hapus semua" : "Pilih semua"}
            </Button>
          </div>
          <FieldGroup className="gap-2.5">
            {all.map((name) => (
              <Field key={name} orientation="horizontal">
                <Checkbox id={`portal-${name}`} checked={selected.has(name)} onCheckedChange={(v) => toggle(name, Boolean(v))} />
                <FieldLabel htmlFor={`portal-${name}`} className="font-normal">{portals[name]}</FieldLabel>
              </Field>
            ))}
          </FieldGroup>
        </FieldSet>
      </PopoverContent>
    </Popover>
  )
}

function SearchBar({ running, onSearch }: { running: boolean; onSearch: () => void }) {
  const meta = useMeta()
  const { options, setOptions } = useSession()
  const linkedIn = options.sources.includes("linkedin")
  const filters = Number(Boolean(options.posted_within)) + Number(Boolean(options.work_type))
  return (
    <Card>
      <CardContent>
        <form
          className="grid items-end gap-3 md:grid-cols-2 xl:grid-cols-[minmax(0,2fr)_minmax(0,1.4fr)_11rem_8.5rem_auto_auto]"
          onSubmit={(e) => {
            e.preventDefault()
            onSearch()
          }}
        >
          <Field>
            <FieldLabel htmlFor="keyword">Kata kunci</FieldLabel>
            <SuggestInput
              id="keyword"
              icon={SearchIcon}
              items={meta.data?.roles ?? []}
              value={options.keywords}
              onChange={(keywords) => setOptions({ keywords })}
              placeholder="Posisi, mis. Data Analyst"
              disabled={running}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="location">Lokasi</FieldLabel>
            <SuggestInput
              id="location"
              icon={MapPinIcon}
              items={meta.data?.locations ?? []}
              value={options.location}
              onChange={(location) => setOptions({ location })}
              placeholder="Kota atau Indonesia"
              disabled={running}
            />
          </Field>
          <Field>
            <Label>Portal</Label>
            <PortalPicker portals={meta.data?.portals ?? {}} disabled={running} />
          </Field>
          <Field>
            <FieldLabel htmlFor="pages">Halaman/portal</FieldLabel>
            <InputGroup>
              <InputGroupAddon>
                <InputGroupButton size="icon-xs" aria-label="Kurangi" disabled={running || options.pages <= 1}
                  onClick={() => setOptions({ pages: Math.max(1, options.pages - 1) })}>
                  <MinusIcon />
                </InputGroupButton>
              </InputGroupAddon>
              <InputGroupInput
                id="pages"
                inputMode="numeric"
                className="text-center tabular-nums"
                value={options.pages}
                disabled={running}
                onChange={(e) => setOptions({ pages: Math.min(20, Math.max(1, Number(e.target.value.replace(/\D/g, "")) || 1)) })}
              />
              <InputGroupAddon align="inline-end">
                <InputGroupButton size="icon-xs" aria-label="Tambah" disabled={running || options.pages >= 20}
                  onClick={() => setOptions({ pages: Math.min(20, options.pages + 1) })}>
                  <PlusIcon />
                </InputGroupButton>
              </InputGroupAddon>
            </InputGroup>
          </Field>
          <Popover>
            <PopoverTrigger render={<Button variant="outline" disabled={running || !linkedIn} />}>
              <ListFilterIcon data-icon="inline-start" />
              LinkedIn
              {filters ? <Badge variant="secondary">{filters}</Badge> : null}
            </PopoverTrigger>
            <PopoverContent align="end" className="w-72">
              <PopoverHeader>
                <PopoverTitle>Filter LinkedIn</PopoverTitle>
                <PopoverDescription>Hanya diteruskan ke LinkedIn. Portal lain disaring di tabel hasil.</PopoverDescription>
              </PopoverHeader>
              <FieldGroup>
                <Field>
                  <FieldLabel>Diposting</FieldLabel>
                  <Select items={AGE} value={options.posted_within} onValueChange={(v) => setOptions({ posted_within: (v ?? "") as typeof options.posted_within })}>
                    <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectGroup>{AGE.map((a) => <SelectItem key={a.value} value={a.value}>{a.label}</SelectItem>)}</SelectGroup></SelectContent>
                  </Select>
                </Field>
                <Field>
                  <FieldLabel>Pola kerja</FieldLabel>
                  <Select items={WORK} value={options.work_type} onValueChange={(v) => setOptions({ work_type: (v ?? "") as typeof options.work_type })}>
                    <SelectTrigger className="w-full"><SelectValue /></SelectTrigger>
                    <SelectContent><SelectGroup>{WORK.map((a) => <SelectItem key={a.value} value={a.value}>{a.label}</SelectItem>)}</SelectGroup></SelectContent>
                  </Select>
                  <FieldDescription>Lokasi pencarian juga hanya berlaku untuk LinkedIn dan Indeed.</FieldDescription>
                </Field>
              </FieldGroup>
            </PopoverContent>
          </Popover>
          <Button type="submit" disabled={running} className="md:col-span-2 xl:col-span-1">
            {running ? <Spinner data-icon="inline-start" /> : <SearchIcon data-icon="inline-start" />}
            {running ? "Mencari…" : "Cari lowongan"}
          </Button>
        </form>
      </CardContent>
    </Card>
  )
}

function PortalChip({ name, state }: { name: string; state: PortalState }) {
  const icons = {
    waiting: <ClockIcon className="text-muted-foreground" />,
    running: <Spinner className="text-primary" />,
    done: <CheckCircle2Icon className="text-success" />,
    partial: <CircleAlertIcon className="text-warning" />,
    failed: <OctagonXIcon className="text-destructive" />,
    stopped: <CircleDashedIcon className="text-muted-foreground" />,
  }
  const label = {
    waiting: "Menunggu", running: "Mencari…", done: `${state.count} hasil`, partial: `${state.count} • parsial`,
    failed: "Gagal", stopped: "Dihentikan",
  }[state.state]
  return (
    <div className="flex items-center gap-2.5 rounded-lg border bg-background px-3 py-2 [&_svg]:size-4" title={state.error}>
      {icons[state.state]}
      <div className="flex min-w-0 flex-col leading-tight">
        <span className="truncate text-sm font-medium">{portalName(name)}</span>
        <span className="truncate text-xs text-muted-foreground">{label}</span>
      </div>
    </div>
  )
}

function RunPanel({ run, onStop, onClose }: { run: Run; onStop: () => void; onClose?: () => void }) {
  const navigate = useNavigate()
  const percent = run.progress.total ? Math.round((100 * run.progress.done) / run.progress.total) : 0
  const issues = Object.entries(run.portals).filter(([, p]) => p.error)
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          {run.status === "running" ? <Spinner /> : <CheckCircle2Icon className="size-4 text-success" />}
          {run.kind === "search" ? (run.status === "running" ? "Pencarian berjalan" : "Pencarian selesai") : "Pengambilan detail"}
        </CardTitle>
        <CardDescription>{run.message}</CardDescription>
        <CardAction className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={() => navigate(`/log?run=${run.id}`)}>
            <ScrollTextIcon data-icon="inline-start" />
            Log sesi
          </Button>
          {run.status === "running" ? (
            <Button variant="destructive" size="sm" onClick={onStop}>
              <SquareIcon data-icon="inline-start" />
              Hentikan
            </Button>
          ) : onClose ? (
            <Button variant="ghost" size="icon-sm" aria-label="Tutup" onClick={onClose}>
              <XIcon />
            </Button>
          ) : null}
        </CardAction>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Progress value={percent} />
        {run.kind === "search" ? (
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 xl:grid-cols-7">
            {Object.entries(run.portals).map(([name, state]) => <PortalChip key={name} name={name} state={state} />)}
          </div>
        ) : null}
        {issues.length && run.status !== "running" ? (
          <Alert>
            <CircleAlertIcon />
            <AlertTitle>{issues.length} portal mengalami kendala</AlertTitle>
            <AlertDescription>
              {issues.map(([name, p]) => `${portalName(name)}: ${p.error}`).join(" · ")}. Hasil yang sudah diperoleh tetap ditampilkan.
            </AlertDescription>
          </Alert>
        ) : null}
      </CardContent>
    </Card>
  )
}

// Toast "Mengambil detail…" (tipe loading tidak pernah hilang sendiri). Disimpan di luar
// komponen agar tetap bisa ditutup walau pengguna pindah halaman selama proses berjalan.
let detailToast: string | null = null

function settleDetailToast(title: string, description: string, type: "success" | "error") {
  if (detailToast) {
    toast.update(detailToast, { title, description, type, timeout: 5000 })
    detailToast = null
  } else {
    toast.add({ title, description, type })
  }
}

export default function SearchPage() {
  const api = useApi()
  const session = useSession()
  const archive = useArchive(session.scope === "archive")
  const fileInput = React.useRef<HTMLInputElement>(null)
  const [lastRun, setLastRun] = React.useState<Run | null>(null)

  const finishSearch = React.useCallback((run: Run) => {
    useSession.getState().setResults(run.jobs, {
      known: run.known, historyId: run.historyId, scope: "new", label: run.message,
    })
    useSession.getState().setRun(null)
    setLastRun(run)
    toast.add({ title: run.status === "stopped" ? "Pencarian dihentikan" : "Pencarian selesai", description: run.message, type: "success" })
  }, [])
  const finishDetails = React.useCallback((run: Run) => {
    useSession.getState().mergeJobs(run.jobs)
    useSession.getState().setDetailRun(null)
    const failed = run.jobs.length > 0 && run.jobs.every((j) => j._state === "Gagal")
    settleDetailToast(failed ? "Detail gagal diambil" : "Detail diperbarui", run.message, failed ? "error" : "success")
  }, [])
  const lostSearch = React.useCallback(() => {
    useSession.getState().setRun(null)
    toast.add({ title: "Pencarian terputus", description: "Server dimulai ulang sebelum pencarian selesai. Jalankan pencarian lagi.", type: "error" })
  }, [])
  const lostDetails = React.useCallback(() => {
    useSession.getState().setDetailRun(null)
    settleDetailToast("Pengambilan detail terputus", "Server dimulai ulang sebelum proses selesai. Coba ambil detail lagi.", "error")
  }, [])
  const run = useRun(session.runId, finishSearch, lostSearch)
  const detailRun = useRun(session.detailRunId, finishDetails, lostDetails)
  const running = run?.status === "running" || detailRun?.status === "running"

  async function startSearch() {
    const { options } = useSession.getState()
    if (!options.keywords.trim() || !options.sources.length) {
      toast.add({ title: "Lengkapi pencarian", description: "Isi kata kunci dan pilih minimal satu portal.", type: "warning" })
      return
    }
    setLastRun(null)
    const { runId } = await api.startSearch({ ...options, keywords: options.keywords.trim() })
    session.setRun(runId)
  }

  async function fetchDetails(jobs: Job[]) {
    const targets = jobs.filter((j) => ["Ringkas", "Gagal"].includes(j._state ?? ""))
    if (!targets.length) {
      toast.add({ title: "Tidak ada yang perlu diambil", description: "Baris terpilih sudah punya detail atau tidak punya sumber yang valid.", type: "info" })
      return
    }
    if (detailToast) toast.close(detailToast)
    detailToast = toast.add({ title: `Mengambil detail ${targets.length} lowongan`, description: "Diproses satu per satu di latar belakang.", type: "loading" })
    try {
      const { runId } = await api.startDetails(session.historyId, targets)
      session.setDetailRun(runId)
    } catch (error) {
      settleDetailToast("Detail tidak bisa diambil", String((error as Error).message), "error")
    }
  }

  async function loadDemo() {
    session.setResults(await api.demoJobs(), { label: "Data contoh · lowongan fiktif" })
  }

  async function importFile(file: File) {
    try {
      const jobs = await api.importJobs(file)
      session.setResults(jobs, { label: `${jobs.length} lowongan dari ${file.name}` })
    } catch (error) {
      toast.add({ title: "Gagal membuka JSON", description: String((error as Error).message), type: "error" })
    }
  }

  const known = React.useMemo(() => new Set(session.known), [session.known])
  let jobs: Job[] = session.jobs
  if (run?.status === "running") jobs = run.jobs
  else if (session.scope === "new" && session.historyId !== null) jobs = session.jobs.filter((j) => !known.has(j._key))
  else if (session.scope === "archive") {
    const keys = session.subset ? new Set(session.subset.keys) : null
    jobs = (archive.data ?? []).filter((j) => !keys || keys.has(j._key))
  }
  const newCount = session.jobs.filter((j) => !known.has(j._key)).length

  const scopeToggle = (
    <ToggleGroup
      variant="outline"
      size="sm"
      value={[session.scope]}
      onValueChange={(value) => value[0] && session.setScope(value[0] as Scope)}
    >
      <ToggleGroupItem value="new" disabled={!session.jobs.length}>Baru{session.historyId !== null ? ` · ${newCount}` : ""}</ToggleGroupItem>
      <ToggleGroupItem value="all" disabled={!session.jobs.length}>Semua{session.jobs.length ? ` · ${session.jobs.length}` : ""}</ToggleGroupItem>
      <ToggleGroupItem value="archive"><ArchiveIcon data-icon="inline-start" />Arsip</ToggleGroupItem>
    </ToggleGroup>
  )

  const empty = session.scope === "archive" ? (
    <Empty className="rounded-xl border border-dashed">
      <EmptyHeader>
        <EmptyMedia variant="icon"><ArchiveIcon /></EmptyMedia>
        <EmptyTitle>Arsip masih kosong</EmptyTitle>
        <EmptyDescription>Setiap pencarian otomatis menyimpan lowongan unik ke arsip lokal.</EmptyDescription>
      </EmptyHeader>
    </Empty>
  ) : session.jobs.length ? (
    <Empty className="rounded-xl border border-dashed">
      <EmptyHeader>
        <EmptyMedia variant="icon"><CheckCircle2Icon /></EmptyMedia>
        <EmptyTitle>Tidak ada lowongan baru</EmptyTitle>
        <EmptyDescription>Semua hasil sudah pernah ditemukan. Pilih tampilan Semua untuk melihatnya.</EmptyDescription>
      </EmptyHeader>
      <EmptyContent><Button variant="outline" onClick={() => session.setScope("all")}>Tampilkan semua hasil</Button></EmptyContent>
    </Empty>
  ) : (
    <Empty className="rounded-xl border border-dashed py-16">
      <EmptyHeader>
        <EmptyMedia variant="icon"><SearchIcon /></EmptyMedia>
        <EmptyTitle>Mulai pencarian Anda</EmptyTitle>
        <EmptyDescription>
          Isi kata kunci di atas untuk mencari di LinkedIn, JobStreet, Loker.id, Indeed, Dealls, Glints, dan Kalibrr sekaligus.
        </EmptyDescription>
      </EmptyHeader>
      <EmptyContent>
        <div className="flex flex-wrap justify-center gap-2">
          {QUICK.map((q) => (
            <Button key={q} variant="outline" size="sm" className="rounded-full" onClick={() => session.setOptions({ keywords: q })}>
              <SparklesIcon data-icon="inline-start" />
              {q}
            </Button>
          ))}
        </div>
        <div className="flex gap-2">
          <Button variant="ghost" size="sm" onClick={loadDemo}>
            <FlaskConicalIcon data-icon="inline-start" />
            Coba data contoh
          </Button>
          <Button variant="ghost" size="sm" onClick={() => fileInput.current?.click()}>
            <FolderOpenIcon data-icon="inline-start" />
            Buka JSON
          </Button>
        </div>
      </EmptyContent>
    </Empty>
  )

  const shownRun = run ?? detailRun ?? lastRun
  return (
    <div className="flex flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-col gap-1">
        <h2 className="text-2xl font-semibold tracking-tight">Cari lowongan</h2>
        <p className="text-sm text-muted-foreground">Satu pencarian untuk tujuh portal. Hasil baru ditandai dan tersimpan di arsip lokal.</p>
      </div>
      <SearchBar running={running} onSearch={startSearch} />
      {shownRun ? (
        <RunPanel run={shownRun} onStop={() => api.stopRun(shownRun.id)} onClose={() => setLastRun(null)} />
      ) : null}
      {session.scope === "archive" && session.subset ? (
        <Alert>
          <ArchiveIcon />
          <AlertTitle>Dari Dashboard: {session.subset.title}</AlertTitle>
          <AlertDescription>{session.subset.keys.length} lowongan dari arsip lokal.</AlertDescription>
          <AlertAction>
            <Button variant="outline" size="sm" onClick={() => session.setScope("archive")}>Seluruh arsip</Button>
          </AlertAction>
        </Alert>
      ) : null}
      <JobsTable
        jobs={jobs}
        known={session.historyId !== null && session.scope !== "archive" ? known : undefined}
        toolbar={scopeToggle}
        empty={empty}
        storageKey="table:search"
        onFetchDetails={running ? undefined : fetchDetails}
      />
      {session.label && session.scope !== "archive" && !running ? (
        <p className="text-xs text-muted-foreground">{session.label}</p>
      ) : null}
      <input
        ref={fileInput}
        type="file"
        accept=".json,application/json"
        className="sr-only"
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (file) importFile(file)
          e.target.value = ""
        }}
      />
    </div>
  )
}
