import { BookmarkIcon } from "lucide-react"
import { useNavigate } from "react-router"

import { JobsTable } from "@/components/jobs-table"
import { Button } from "@/components/ui/button"
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from "@/components/ui/empty"
import { Skeleton } from "@/components/ui/skeleton"
import { useLibrary } from "@/lib/queries"

export default function FavoritesPage() {
  const navigate = useNavigate()
  const library = useLibrary()
  const jobs = (library.data ?? []).filter((r) => r.favorite).map((r) => r.job)
  return (
    <div className="flex flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-col gap-1">
        <h2 className="text-2xl font-semibold tracking-tight">Favorit</h2>
        <p className="text-sm text-muted-foreground">Lowongan yang Anda tandai tersimpan di perangkat ini.</p>
      </div>
      {library.isLoading ? <Skeleton className="h-72 w-full rounded-xl" /> : (
        <JobsTable
          jobs={jobs}
          storageKey="table:favorites"
          empty={
            <Empty className="rounded-xl border border-dashed py-16">
              <EmptyHeader>
                <EmptyMedia variant="icon"><BookmarkIcon /></EmptyMedia>
                <EmptyTitle>Belum ada favorit</EmptyTitle>
                <EmptyDescription>Tandai lowongan menarik dari hasil pencarian untuk ditinjau lagi nanti.</EmptyDescription>
              </EmptyHeader>
              <EmptyContent><Button onClick={() => navigate("/")}>Cari lowongan</Button></EmptyContent>
            </Empty>
          }
        />
      )}
    </div>
  )
}
