import * as React from "react"
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ChevronLeftIcon, ChevronRightIcon, DownloadIcon, RefreshCwIcon, SearchIcon, TrashIcon } from "lucide-react"
import { useSearchParams } from "react-router"

import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { InputGroup, InputGroupAddon, InputGroupInput } from "@/components/ui/input-group"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { useApi, useMeta } from "@/lib/queries"

const LEVELS = ["", "Info", "Detail", "Peringatan", "Gagal"]
const LEVEL_VARIANT: Record<string, "secondary" | "info" | "warning" | "destructive"> = {
  Info: "secondary", Detail: "info", Peringatan: "warning", Gagal: "destructive",
}
const PAGE = 100

export default function LogPage() {
  const api = useApi()
  const meta = useMeta()
  const client = useQueryClient()
  const [params] = useSearchParams()
  const [query, setQuery] = React.useState(params.get("run") ?? "")
  const [level, setLevel] = React.useState("")
  const [source, setSource] = React.useState("")
  const [debounced, setDebounced] = React.useState(query)
  // Halaman kembali ke 0 setiap kali filter berubah (tanpa efek yang memicu render berantai).
  const filterKey = JSON.stringify([debounced, level, source])
  const [pager, setPager] = React.useState({ key: filterKey, page: 0 })
  const page = pager.key === filterKey ? pager.page : 0
  const setPage = (next: number) => setPager({ key: filterKey, page: next })

  React.useEffect(() => {
    const timer = setTimeout(() => setDebounced(query), 250)
    return () => clearTimeout(timer)
  }, [query])

  const filters = { level, source, query: debounced, offset: page * PAGE, limit: PAGE }
  const logs = useQuery({ queryKey: ["logs", filters], queryFn: () => api.logs(filters), placeholderData: keepPreviousData })
  const clear = useMutation({ mutationFn: () => api.clearLogs(), onSuccess: () => client.invalidateQueries({ queryKey: ["logs"] }) })
  const total = logs.data?.total ?? 0
  const sources = ["", ...Object.values(meta.data?.portals ?? {}), "Sistem", "Pencarian", "Favorit", "Lamaran", "Riwayat", "CV", "Berkas"]

  return (
    <div className="flex flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-2xl font-semibold tracking-tight">Log aktivitas</h2>
          <p className="text-sm text-muted-foreground">
            10.000 kejadian terbaru. URL, isi CV, dan catatan pribadi tidak pernah dicatat.
          </p>
        </div>
        <div className="flex gap-2">
          <AlertDialog>
            <AlertDialogTrigger render={<Button variant="outline" />}>
              <TrashIcon data-icon="inline-start" />
              Bersihkan
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Hapus seluruh log?</AlertDialogTitle>
                <AlertDialogDescription>Semua kejadian dihapus, termasuk yang tidak tampil karena filter.</AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Batal</AlertDialogCancel>
                <AlertDialogAction variant="destructive" onClick={() => clear.mutate()}>Hapus log</AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
          <Button onClick={() => api.exportLogs(filters)}>
            <DownloadIcon data-icon="inline-start" />
            Ekspor CSV
          </Button>
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <InputGroup className="w-full max-w-sm">
          <InputGroupInput placeholder="Cari aktivitas, ID sesi, atau kode HTTP" value={query} onChange={(e) => setQuery(e.target.value)} />
          <InputGroupAddon><SearchIcon /></InputGroupAddon>
        </InputGroup>
        <Select items={LEVELS.map((l) => ({ label: l || "Semua level", value: l }))} value={level} onValueChange={(v) => setLevel(String(v ?? ""))}>
          <SelectTrigger className="w-36"><SelectValue /></SelectTrigger>
          <SelectContent><SelectGroup>{LEVELS.map((l) => <SelectItem key={l} value={l}>{l || "Semua level"}</SelectItem>)}</SelectGroup></SelectContent>
        </Select>
        <Select items={sources.map((s) => ({ label: s || "Semua sumber", value: s }))} value={source} onValueChange={(v) => setSource(String(v ?? ""))}>
          <SelectTrigger className="w-40"><SelectValue /></SelectTrigger>
          <SelectContent><SelectGroup>{sources.map((s) => <SelectItem key={s} value={s}>{s || "Semua sumber"}</SelectItem>)}</SelectGroup></SelectContent>
        </Select>
        <Button variant="ghost" size="icon" aria-label="Segarkan" onClick={() => logs.refetch()}>
          <RefreshCwIcon />
        </Button>
      </div>
      <div className="overflow-hidden rounded-xl border bg-card">
        <Table>
          <TableHeader className="bg-muted/50">
            <TableRow className="hover:bg-transparent">
              <TableHead className="w-44 pl-4">Waktu</TableHead>
              <TableHead className="w-28">Level</TableHead>
              <TableHead className="w-32">Sumber</TableHead>
              <TableHead className="w-28">Sesi</TableHead>
              <TableHead>Aktivitas</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {(logs.data?.items ?? []).map((entry, i) => (
              <TableRow key={`${entry.time}-${i}`}>
                <TableCell className="pl-4 whitespace-nowrap text-muted-foreground tabular-nums">
                  {new Date(entry.time).toLocaleString("id-ID", { dateStyle: "short", timeStyle: "medium" })}
                </TableCell>
                <TableCell><Badge variant={LEVEL_VARIANT[entry.level] ?? "secondary"}>{entry.level}</Badge></TableCell>
                <TableCell>{entry.source}</TableCell>
                <TableCell>
                  {entry.run ? (
                    <Button variant="link" size="xs" className="h-auto p-0 font-mono" onClick={() => setQuery(entry.run)}>{entry.run}</Button>
                  ) : <span className="text-muted-foreground">—</span>}
                </TableCell>
                <TableCell className="max-w-xl whitespace-normal">{entry.message}</TableCell>
              </TableRow>
            ))}
            {!logs.isLoading && !total ? (
              <TableRow>
                <TableCell colSpan={5} className="h-32 text-center text-muted-foreground">Tidak ada log yang sesuai.</TableCell>
              </TableRow>
            ) : null}
          </TableBody>
        </Table>
      </div>
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span className="tabular-nums">{total ? `${page * PAGE + 1}–${Math.min(total, (page + 1) * PAGE)} dari ${total.toLocaleString("id-ID")}` : ""}</span>
        <div className="flex gap-1">
          <Button variant="outline" size="sm" disabled={page === 0} onClick={() => setPage(page - 1)}>
            <ChevronLeftIcon data-icon="inline-start" />Lebih baru
          </Button>
          <Button variant="outline" size="sm" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>
            Lebih lama<ChevronRightIcon data-icon="inline-end" />
          </Button>
        </div>
      </div>
    </div>
  )
}
