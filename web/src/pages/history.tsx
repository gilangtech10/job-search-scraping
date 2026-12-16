import * as React from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { FolderOpenIcon, HistoryIcon, MoreHorizontalIcon, RotateCwIcon, ScrollTextIcon, TrashIcon } from "lucide-react"
import { useNavigate } from "react-router"

import { portalName } from "@/components/job-badges"
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter,
  AlertDialogHeader, AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import { toast } from "@/components/ui/toast"
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip"
import { useApi } from "@/lib/queries"
import { useSession } from "@/lib/store"
import type { HistoryEntry } from "@/lib/types"

const STATUS: Record<string, "success" | "warning" | "destructive" | "secondary"> = {
  Selesai: "success", Parsial: "warning", Gagal: "destructive", Dihentikan: "secondary",
}

export default function HistoryPage() {
  const api = useApi()
  const navigate = useNavigate()
  const client = useQueryClient()
  const session = useSession()
  const [removing, setRemoving] = React.useState<HistoryEntry | null>(null)
  const history = useQuery({ queryKey: ["history"], queryFn: () => api.history() })
  const remove = useMutation({
    mutationFn: (id: number) => api.deleteHistory(id),
    onSuccess: () => client.invalidateQueries({ queryKey: ["history"] }),
  })

  async function open(entry: HistoryEntry) {
    const { jobs } = await api.historyJobs(entry.id)
    session.setResults(jobs, { historyId: entry.id, label: `Riwayat · ${entry.options.keywords} · ${jobs.length} lowongan` })
    navigate("/")
  }

  function repeat(entry: HistoryEntry) {
    const { keywords, location, pages, sources, posted_within, work_type } = entry.options
    session.setOptions({ keywords, location, pages, sources, posted_within, work_type })
    navigate("/")
    toast.add({ title: "Pengaturan pencarian dipulihkan", description: "Klik Cari lowongan untuk menjalankan ulang.", type: "info" })
  }

  return (
    <div className="flex flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-col gap-1">
        <h2 className="text-2xl font-semibold tracking-tight">Riwayat pencarian</h2>
        <p className="text-sm text-muted-foreground">
          30 pencarian terakhir disimpan di perangkat ini. Hasilnya bisa dibuka lagi tanpa internet.
        </p>
      </div>
      {history.isLoading ? <Skeleton className="h-72 rounded-xl" /> : !history.data?.length ? (
        <Empty className="rounded-xl border border-dashed py-16">
          <EmptyHeader>
            <EmptyMedia variant="icon"><HistoryIcon /></EmptyMedia>
            <EmptyTitle>Belum ada pencarian</EmptyTitle>
            <EmptyDescription>Setiap pencarian yang selesai akan muncul di sini.</EmptyDescription>
          </EmptyHeader>
        </Empty>
      ) : (
        <div className="overflow-hidden rounded-xl border bg-card">
          <Table>
            <TableHeader className="bg-muted/50">
              <TableRow className="hover:bg-transparent">
                <TableHead className="pl-4">Waktu</TableHead>
                <TableHead>Kata kunci</TableHead>
                <TableHead>Lokasi</TableHead>
                <TableHead>Portal</TableHead>
                <TableHead className="text-right">Hasil</TableHead>
                <TableHead className="text-right">Baru</TableHead>
                <TableHead>Status</TableHead>
                <TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {history.data.map((entry) => (
                <TableRow key={entry.id} className="cursor-pointer" onClick={() => open(entry)}>
                  <TableCell className="pl-4 whitespace-nowrap text-muted-foreground tabular-nums">
                    {new Date(entry.time).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" })}
                  </TableCell>
                  <TableCell className="font-medium">{entry.options.keywords}</TableCell>
                  <TableCell>{entry.options.location || "—"}</TableCell>
                  <TableCell>
                    <Tooltip>
                      <TooltipTrigger render={<span className="cursor-help underline decoration-dotted underline-offset-4" />}>
                        {entry.options.sources.length} portal
                      </TooltipTrigger>
                      <TooltipContent>{entry.options.sources.map(portalName).join(", ")}</TooltipContent>
                    </Tooltip>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{entry.count}</TableCell>
                  <TableCell className="text-right tabular-nums">{entry.options.new_count ?? "—"}</TableCell>
                  <TableCell><Badge variant={STATUS[entry.status] ?? "secondary"}>{entry.status}</Badge></TableCell>
                  <TableCell className="w-12 pr-4" onClick={(e) => e.stopPropagation()}>
                    <DropdownMenu>
                      <DropdownMenuTrigger render={<Button variant="ghost" size="icon-sm" aria-label="Tindakan" />}>
                        <MoreHorizontalIcon />
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end" className="w-44">
                        <DropdownMenuGroup>
                          <DropdownMenuItem onClick={() => open(entry)}><FolderOpenIcon />Buka hasil</DropdownMenuItem>
                          <DropdownMenuItem onClick={() => repeat(entry)}><RotateCwIcon />Cari ulang</DropdownMenuItem>
                          <DropdownMenuItem onClick={() => navigate(`/log?run=${entry.options.run ?? ""}`)}><ScrollTextIcon />Log sesi</DropdownMenuItem>
                        </DropdownMenuGroup>
                        <DropdownMenuSeparator />
                        <DropdownMenuGroup>
                          <DropdownMenuItem variant="destructive" onClick={() => setRemoving(entry)}><TrashIcon />Hapus</DropdownMenuItem>
                        </DropdownMenuGroup>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
      <AlertDialog open={Boolean(removing)} onOpenChange={(open) => !open && setRemoving(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Hapus riwayat ini?</AlertDialogTitle>
            <AlertDialogDescription>
              Arsip lowongan, favorit, dan lamaran tetap tersimpan. Hanya catatan sesi pencarian ini yang dihapus.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Batal</AlertDialogCancel>
            <AlertDialogAction variant="destructive" onClick={() => removing && remove.mutate(removing.id)}>Hapus</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
