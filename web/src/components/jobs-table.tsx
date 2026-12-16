import * as React from "react"
import {
  type Column, type ColumnDef, type FilterFn, type RowSelectionState, type SortingState, type VisibilityState,
  flexRender, getCoreRowModel, getFacetedUniqueValues, getFilteredRowModel, getPaginationRowModel,
  getSortedRowModel, useReactTable,
} from "@tanstack/react-table"
import {
  ArrowDownIcon, ArrowUpDownIcon, ArrowUpIcon, BookmarkIcon, ChevronLeftIcon, ChevronRightIcon,
  ChevronsLeftIcon, ChevronsRightIcon, ClipboardCheckIcon, DownloadIcon, ExternalLinkIcon, EyeIcon,
  MoreHorizontalIcon, PlusCircleIcon, SearchIcon, Settings2Icon, SparklesIcon, WalletIcon, XIcon,
} from "lucide-react"
import { local } from "@/lib/storage"

import { DeadlineBadge, DetailBadge, PortalBadge, ScoreBadge, StageBadge, portalName } from "@/components/job-badges"
import { JobSheet } from "@/components/job-sheet"
import { TrackDialog } from "@/components/track-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import {
  Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator,
} from "@/components/ui/command"
import {
  DropdownMenu, DropdownMenuCheckboxItem, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem,
  DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { InputGroup, InputGroupAddon, InputGroupInput } from "@/components/ui/input-group"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Separator } from "@/components/ui/separator"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { toast } from "@/components/ui/toast"
import { Toggle } from "@/components/ui/toggle"
import type { ExportFormat } from "@/lib/api"
import { DEADLINE_LABELS, deadlineState, formatDate, monthlyFloor, payText, workMode } from "@/lib/jobs"
import { useApi, useFavorite, useLibrary, useScores } from "@/lib/queries"
import { useSession } from "@/lib/store"
import type { Job, Score } from "@/lib/types"
import { cn } from "@/lib/utils"

const MODE_LABELS: Record<string, string> = { remote: "Remote", hybrid: "Hybrid", onsite: "Di kantor", "": "Tidak disebut" }

const includesFilter: FilterFn<Job> = (row, columnId, value: string[]) =>
  !value?.length || value.includes(String(row.getValue(columnId)))

const searchFilter: FilterFn<Job> = (row, _columnId, value: string) => {
  const q = value.trim().toLowerCase()
  if (!q) return true
  const job = row.original
  return [job.title, job.company, job.location, job.skills, portalName(job.source), job.work_arrangement]
    .some((v) => String(v ?? "").toLowerCase().includes(q))
}

function SortHeader({ column, title }: { column: Column<Job, unknown>; title: string }) {
  const sorted = column.getIsSorted()
  return (
    <Button variant="ghost" size="sm" className="-ml-2.5 font-medium" onClick={() => column.toggleSorting(sorted === "asc")}>
      {title}
      {sorted === "asc" ? <ArrowUpIcon data-icon="inline-end" /> : sorted === "desc" ? <ArrowDownIcon data-icon="inline-end" /> : <ArrowUpDownIcon data-icon="inline-end" className="opacity-40" />}
    </Button>
  )
}

function FacetFilter({ column, title, labels }: {
  column: Column<Job, unknown> | undefined
  title: string
  labels: Record<string, string>
}) {
  if (!column) return null
  const facets = column.getFacetedUniqueValues()
  const selected = new Set((column.getFilterValue() as string[]) ?? [])
  const options = Object.keys(labels).filter((k) => facets.has(k) || selected.has(k))
  const toggle = (value: string) => {
    const next = new Set(selected)
    if (next.has(value)) next.delete(value)
    else next.add(value)
    column.setFilterValue(next.size ? [...next] : undefined)
  }
  return (
    <Popover>
      <PopoverTrigger render={<Button variant="outline" size="sm" className="border-dashed" />}>
        <PlusCircleIcon data-icon="inline-start" />
        {title}
        {selected.size ? (
          <>
            <Separator orientation="vertical" className="mx-0.5 data-[orientation=vertical]:h-4" />
            <Badge variant="secondary" className="rounded-sm px-1 font-normal">
              {selected.size > 2 ? `${selected.size} dipilih` : [...selected].map((v) => labels[v] ?? v).join(", ")}
            </Badge>
          </>
        ) : null}
      </PopoverTrigger>
      <PopoverContent className="w-56 p-0" align="start">
        <Command>
          <CommandInput placeholder={title} />
          <CommandList>
            <CommandEmpty>Tidak ada pilihan.</CommandEmpty>
            <CommandGroup>
              {options.map((value) => (
                <CommandItem key={value} onSelect={() => toggle(value)}>
                  <Checkbox checked={selected.has(value)} tabIndex={-1} className="pointer-events-none" />
                  <span className="truncate">{labels[value] ?? value}</span>
                  <span className="ml-auto font-mono text-xs text-muted-foreground">{facets.get(value) ?? 0}</span>
                </CommandItem>
              ))}
            </CommandGroup>
            {selected.size ? (
              <>
                <CommandSeparator />
                <CommandGroup>
                  <CommandItem onSelect={() => column.setFilterValue(undefined)} className="justify-center">
                    Hapus filter
                  </CommandItem>
                </CommandGroup>
              </>
            ) : null}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  )
}

const COLUMN_TITLES: Record<string, string> = {
  company: "Perusahaan", location: "Lokasi", deadline: "Batas lamaran", salary: "Gaji", source: "Portal",
  score: "Skor CV", stage: "Tahap", detail: "Detail", posted: "Diposting", mode: "Pola kerja", type: "Tipe kerja",
}

export function JobsTable({ jobs, known, toolbar, empty, storageKey, onFetchDetails, defaultHidden = [] }: {
  jobs: Job[]
  known?: Set<string>
  toolbar?: React.ReactNode
  empty: React.ReactNode
  storageKey: string
  onFetchDetails?: (jobs: Job[]) => void
  defaultHidden?: string[]
}) {
  const api = useApi()
  const library = useLibrary()
  const favorite = useFavorite()
  const cv = useSession((s) => s.cv)
  const scores = useScores(jobs)
  const [sorting, setSorting] = React.useState<SortingState>([])
  const [selection, setSelection] = React.useState<RowSelectionState>({})
  const [search, setSearch] = React.useState("")
  const [payOnly, setPayOnly] = React.useState(false)
  const [compact, setCompact] = React.useState(() => local.get(`${storageKey}:compact`) !== "0")
  const [visibility, setVisibility] = React.useState<VisibilityState>(() => {
    try {
      const saved = local.get(`${storageKey}:columns`)
      if (saved) return JSON.parse(saved)
    } catch {
      /* abaikan */
    }
    return Object.fromEntries(["company", "detail", "posted", "type", "mode", ...defaultHidden].map((k) => [k, false]))
  })
  const [open, setOpen] = React.useState<Job | null>(null)
  const [tracking, setTracking] = React.useState<Job | null>(null)

  React.useEffect(() => local.set(`${storageKey}:columns`, JSON.stringify(visibility)), [visibility, storageKey])
  React.useEffect(() => local.set(`${storageKey}:compact`, compact ? "1" : "0"), [compact, storageKey])
  React.useEffect(() => setSelection({}), [jobs])

  const data = React.useMemo(() => (payOnly ? jobs.filter((j) => j.salary) : jobs), [jobs, payOnly])
  const scoreOf = React.useCallback((job: Job): Score | undefined => scores.data?.[job._key], [scores.data])

  const columns = React.useMemo<ColumnDef<Job>[]>(() => [
    {
      id: "select",
      header: ({ table }) => (
        <Checkbox
          checked={table.getIsAllRowsSelected()}
          indeterminate={table.getIsSomeRowsSelected()}
          onCheckedChange={(value) => table.toggleAllRowsSelected(Boolean(value))}
          aria-label="Pilih semua"
        />
      ),
      cell: ({ row }) => (
        <Checkbox
          checked={row.getIsSelected()}
          onCheckedChange={(value) => row.toggleSelected(Boolean(value))}
          onClick={(e) => e.stopPropagation()}
          aria-label="Pilih baris"
        />
      ),
      enableSorting: false,
      enableHiding: false,
      size: 36,
    },
    {
      id: "title",
      accessorKey: "title",
      header: ({ column }) => <SortHeader column={column} title="Posisi" />,
      cell: ({ row }) => {
        const job = row.original
        const record = library.byKey.get(job._key)
        return (
          <div className="flex min-w-56 max-w-[26rem] flex-col gap-0.5">
            <div className="flex items-center gap-1.5">
              {record?.favorite ? <BookmarkIcon className="size-3.5 shrink-0 fill-primary text-primary" /> : null}
              <span className="truncate font-medium">{job.title}</span>
              {known && !known.has(job._key) ? <Badge variant="info" className="shrink-0">Baru</Badge> : null}
            </div>
            {compact ? null : <span className="truncate text-xs text-muted-foreground">{job.company || "—"}</span>}
          </div>
        )
      },
      enableHiding: false,
    },
    {
      id: "company",
      accessorFn: (j) => j.company ?? "",
      header: ({ column }) => <SortHeader column={column} title="Perusahaan" />,
      cell: ({ getValue }) => <span className="block max-w-48 truncate">{String(getValue() || "—")}</span>,
    },
    {
      id: "location",
      accessorFn: (j) => j.location ?? "",
      header: ({ column }) => <SortHeader column={column} title="Lokasi" />,
      cell: ({ row }) => (
        <div className="flex max-w-44 flex-col gap-0.5">
          <span className="truncate">{row.original.location || "—"}</span>
          {compact || !row.original.work_arrangement ? null : (
            <span className="truncate text-xs text-muted-foreground">{row.original.work_arrangement}</span>
          )}
        </div>
      ),
    },
    {
      id: "deadline",
      accessorFn: (j) => deadlineState(j),
      header: ({ column }) => <SortHeader column={column} title="Batas lamaran" />,
      cell: ({ row }) => <DeadlineBadge job={row.original} />,
      sortingFn: (a, b) => String(a.original.deadline || "9999").localeCompare(String(b.original.deadline || "9999")),
      filterFn: includesFilter,
    },
    {
      id: "salary",
      accessorFn: (j) => monthlyFloor(j) ?? -1,
      header: ({ column }) => <SortHeader column={column} title="Gaji" />,
      cell: ({ row }) => {
        const text = payText(row.original)
        const numeric = /\d/.test(text)
        return <span className={cn("whitespace-nowrap tabular-nums", numeric ? "font-medium" : "text-muted-foreground")} title={String(row.original.salary ?? "")}>{text || "—"}</span>
      },
    },
    {
      id: "source",
      accessorFn: (j) => j.source,
      header: ({ column }) => <SortHeader column={column} title="Portal" />,
      cell: ({ row }) => <PortalBadge source={row.original.source} />,
      filterFn: includesFilter,
    },
    {
      id: "mode",
      accessorFn: (j) => workMode(j),
      header: "Pola kerja",
      cell: ({ getValue }) => MODE_LABELS[String(getValue())] ?? String(getValue()),
      filterFn: includesFilter,
    },
    {
      id: "score",
      accessorFn: (j) => scoreOf(j)?.score ?? -1,
      header: ({ column }) => <SortHeader column={column} title="Skor CV" />,
      cell: ({ row }) => <ScoreBadge score={scoreOf(row.original)?.score} />,
    },
    {
      id: "stage",
      accessorFn: (j) => library.byKey.get(j._key)?.stage ?? "",
      header: "Tahap",
      cell: ({ getValue }) => <StageBadge stage={String(getValue())} />,
    },
    {
      id: "detail",
      accessorFn: (j) => j._state ?? "",
      header: "Detail",
      cell: ({ getValue }) => <DetailBadge state={String(getValue())} />,
    },
    {
      id: "posted",
      accessorFn: (j) => j.posted_date ?? "",
      header: ({ column }) => <SortHeader column={column} title="Diposting" />,
      cell: ({ row }) => <span className="whitespace-nowrap">{formatDate(row.original.posted_date)}</span>,
    },
    {
      id: "type",
      accessorFn: (j) => j.employment_type ?? "",
      header: "Tipe kerja",
      cell: ({ getValue }) => String(getValue() || "—"),
    },
    {
      id: "actions",
      enableHiding: false,
      enableSorting: false,
      cell: ({ row }) => {
        const job = row.original
        const record = library.byKey.get(job._key)
        return (
          <DropdownMenu>
            <DropdownMenuTrigger
              render={<Button variant="ghost" size="icon-sm" aria-label="Tindakan" onClick={(e) => e.stopPropagation()} />}
            >
              <MoreHorizontalIcon />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-44">
              <DropdownMenuGroup>
                <DropdownMenuItem onClick={() => setOpen(job)}><EyeIcon />Lihat detail</DropdownMenuItem>
                <DropdownMenuItem onClick={() => favorite.mutate({ jobs: [job], favorite: !record?.favorite })}>
                  <BookmarkIcon />{record?.favorite ? "Hapus favorit" : "Favorit"}
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => setTracking(job)}>
                  <ClipboardCheckIcon />{record?.stage ? "Ubah tahap" : "Lacak lamaran"}
                </DropdownMenuItem>
              </DropdownMenuGroup>
              {job.url ? (
                <>
                  <DropdownMenuSeparator />
                  <DropdownMenuGroup>
                    <DropdownMenuItem onClick={() => window.open(job.url, "_blank", "noopener")}>
                      <ExternalLinkIcon />Buka lowongan
                    </DropdownMenuItem>
                  </DropdownMenuGroup>
                </>
              ) : null}
            </DropdownMenuContent>
          </DropdownMenu>
        )
      },
    },
  ], [library.byKey, known, compact, scoreOf, favorite])

  const table = useReactTable({
    data,
    columns,
    state: { sorting, rowSelection: selection, globalFilter: search, columnVisibility: { ...visibility, score: Boolean(cv) && visibility.score !== false } },
    getRowId: (row) => row._key,
    onSortingChange: setSorting,
    onRowSelectionChange: setSelection,
    onGlobalFilterChange: setSearch,
    onColumnVisibilityChange: setVisibility,
    globalFilterFn: searchFilter,
    getCoreRowModel: getCoreRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    getFacetedUniqueValues: getFacetedUniqueValues(),
    initialState: { pagination: { pageSize: 25 } },
    autoResetPageIndex: true,
  })

  const selected = table.getSelectedRowModel().rows.map((r) => r.original)
  const visible = table.getFilteredRowModel().rows.map((r) => r.original)
  const filtered = table.getState().columnFilters.length > 0 || Boolean(search) || payOnly

  async function exportJobs(format: ExportFormat) {
    const rows = selected.length ? selected : visible
    try {
      await api.exportJobs(rows, format, { cv: cv || undefined })
      toast.add({ title: `${rows.length} lowongan diekspor`, description: `Format ${format.toUpperCase()}`, type: "success" })
    } catch (error) {
      toast.add({ title: "Ekspor gagal", description: String((error as Error).message), type: "error" })
    }
  }

  const deadlineLabels = DEADLINE_LABELS as Record<string, string>
  const portalLabels = Object.fromEntries([...new Set(jobs.map((j) => j.source))].map((s) => [s, portalName(s)]))

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        {toolbar}
        <InputGroup className="w-full max-w-60">
          <InputGroupInput
            placeholder="Saring posisi, perusahaan, keahlian…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <InputGroupAddon>
            <SearchIcon />
          </InputGroupAddon>
        </InputGroup>
        <FacetFilter column={table.getColumn("source")} title="Portal" labels={portalLabels} />
        <FacetFilter column={table.getColumn("mode")} title="Pola kerja" labels={MODE_LABELS} />
        <FacetFilter column={table.getColumn("deadline")} title="Tenggat" labels={deadlineLabels} />
        <Toggle variant="outline" size="sm" pressed={payOnly} onPressedChange={setPayOnly} aria-label="Hanya yang mencantumkan gaji">
          <WalletIcon data-icon="inline-start" />
          Gaji tercantum
        </Toggle>
        {filtered ? (
          <Button variant="ghost" size="sm" onClick={() => { table.resetColumnFilters(); setSearch(""); setPayOnly(false) }}>
            Reset
            <XIcon data-icon="inline-end" />
          </Button>
        ) : null}
        <div className="ml-auto flex items-center gap-2">
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button variant="outline" size="sm" />}>
              <Settings2Icon data-icon="inline-start" />
              Tampilan
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-48">
              <DropdownMenuGroup>
                <DropdownMenuLabel>Kerapatan</DropdownMenuLabel>
                <DropdownMenuCheckboxItem checked={compact} onCheckedChange={setCompact}>Baris ringkas</DropdownMenuCheckboxItem>
              </DropdownMenuGroup>
              <DropdownMenuSeparator />
              <DropdownMenuGroup>
                <DropdownMenuLabel>Kolom</DropdownMenuLabel>
                {table.getAllColumns().filter((c) => c.getCanHide() && (c.id !== "score" || cv)).map((column) => (
                  <DropdownMenuCheckboxItem
                    key={column.id}
                    checked={column.getIsVisible()}
                    onCheckedChange={(value) => column.toggleVisibility(Boolean(value))}
                  >
                    {COLUMN_TITLES[column.id] ?? column.id}
                  </DropdownMenuCheckboxItem>
                ))}
              </DropdownMenuGroup>
            </DropdownMenuContent>
          </DropdownMenu>
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button size="sm" disabled={!visible.length} />}>
              <DownloadIcon data-icon="inline-start" />
              Ekspor{selected.length ? ` (${selected.length})` : ""}
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuGroup>
                <DropdownMenuLabel>{selected.length ? `${selected.length} baris dipilih` : `${visible.length} baris tampil`}</DropdownMenuLabel>
                <DropdownMenuItem onClick={() => exportJobs("xlsx")}>Excel (.xlsx)</DropdownMenuItem>
                <DropdownMenuItem onClick={() => exportJobs("csv")}>CSV (.csv)</DropdownMenuItem>
                <DropdownMenuItem onClick={() => exportJobs("json")}>JSON (.json)</DropdownMenuItem>
              </DropdownMenuGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      {jobs.length === 0 ? empty : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader className="bg-muted/50">
              {table.getHeaderGroups().map((group) => (
                <TableRow key={group.id} className="hover:bg-transparent">
                  {group.headers.map((header) => (
                    <TableHead key={header.id} className={cn(header.column.id === "select" && "w-10 pl-4")}>
                      {header.isPlaceholder ? null : flexRender(header.column.columnDef.header, header.getContext())}
                    </TableHead>
                  ))}
                </TableRow>
              ))}
            </TableHeader>
            <TableBody>
              {table.getRowModel().rows.length ? table.getRowModel().rows.map((row) => (
                <TableRow
                  key={row.id}
                  data-state={row.getIsSelected() ? "selected" : undefined}
                  className="cursor-pointer"
                  onClick={() => setOpen(row.original)}
                >
                  {row.getVisibleCells().map((cell) => (
                    <TableCell key={cell.id} className={cn(compact ? "py-2" : "py-3", cell.column.id === "select" && "pl-4")}>
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </TableCell>
                  ))}
                </TableRow>
              )) : (
                <TableRow>
                  <TableCell colSpan={columns.length} className="h-32 text-center text-muted-foreground">
                    Tidak ada lowongan yang cocok dengan filter.
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </div>
      )}

      {jobs.length ? (
        <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted-foreground">
          <span>
            {selected.length ? `${selected.length} dari ` : ""}{visible.length} lowongan
            {visible.length !== jobs.length ? ` (dari ${jobs.length})` : ""}
          </span>
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <span className="hidden sm:inline">Baris per halaman</span>
              <Select
                items={[25, 50, 100].map((n) => ({ label: String(n), value: n }))}
                value={table.getState().pagination.pageSize}
                onValueChange={(value) => table.setPageSize(Number(value))}
              >
                <SelectTrigger size="sm" className="w-18"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {[25, 50, 100].map((n) => <SelectItem key={n} value={n}>{n}</SelectItem>)}
                  </SelectGroup>
                </SelectContent>
              </Select>
            </div>
            <span className="tabular-nums">
              Hal. {table.getState().pagination.pageIndex + 1} / {Math.max(1, table.getPageCount())}
            </span>
            <div className="flex items-center gap-1">
              <Button variant="outline" size="icon-sm" onClick={() => table.setPageIndex(0)} disabled={!table.getCanPreviousPage()} aria-label="Halaman pertama"><ChevronsLeftIcon /></Button>
              <Button variant="outline" size="icon-sm" onClick={() => table.previousPage()} disabled={!table.getCanPreviousPage()} aria-label="Sebelumnya"><ChevronLeftIcon /></Button>
              <Button variant="outline" size="icon-sm" onClick={() => table.nextPage()} disabled={!table.getCanNextPage()} aria-label="Berikutnya"><ChevronRightIcon /></Button>
              <Button variant="outline" size="icon-sm" onClick={() => table.setPageIndex(table.getPageCount() - 1)} disabled={!table.getCanNextPage()} aria-label="Halaman terakhir"><ChevronsRightIcon /></Button>
            </div>
          </div>
        </div>
      ) : null}

      {selected.length ? (
        <div className="fixed inset-x-0 bottom-6 z-20 mx-auto flex w-fit items-center gap-2 rounded-full border bg-popover p-1.5 pl-4 text-sm shadow-lg">
          <span className="font-medium tabular-nums">{selected.length} dipilih</span>
          <Separator orientation="vertical" className="mx-1 data-[orientation=vertical]:h-5" />
          {onFetchDetails ? (
            <Button size="sm" variant="ghost" onClick={() => onFetchDetails(selected)}>
              <SparklesIcon data-icon="inline-start" />
              Ambil detail
            </Button>
          ) : null}
          <Button size="sm" variant="ghost" onClick={() => {
            favorite.mutate({ jobs: selected, favorite: true })
            toast.add({ title: `${selected.length} lowongan disimpan di Favorit`, type: "success" })
            setSelection({})
          }}>
            <BookmarkIcon data-icon="inline-start" />
            Favorit
          </Button>
          <Button size="sm" variant="ghost" onClick={() => exportJobs("xlsx")}>
            <DownloadIcon data-icon="inline-start" />
            Ekspor
          </Button>
          <Button size="icon-sm" variant="ghost" className="rounded-full" onClick={() => setSelection({})} aria-label="Batal pilih">
            <XIcon />
          </Button>
        </div>
      ) : null}

      <JobSheet
        job={open}
        score={open ? scoreOf(open) : undefined}
        onOpenChange={(value) => !value && setOpen(null)}
        onTrack={(job) => setTracking(job)}
      />
      <TrackDialog job={tracking} onOpenChange={(value) => !value && setTracking(null)} />
    </div>
  )
}
