import * as React from "react"
import { useQuery } from "@tanstack/react-query"
import { CalendarClockIcon, CalendarX2Icon, CircleHelpIcon, FolderOpenIcon, LayersIcon, type LucideIcon } from "lucide-react"
import { Bar, BarChart, LabelList, XAxis, YAxis } from "recharts"
import { useNavigate } from "react-router"

import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from "@/components/ui/chart"
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty"
import { Select, SelectContent, SelectGroup, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { useApi, useMeta } from "@/lib/queries"
import { useSession } from "@/lib/store"
import type { DashboardItem } from "@/lib/types"

const chartConfig = { count: { label: "Lowongan", color: "var(--chart-1)" } } satisfies ChartConfig

function Kpi({ title, value, note, icon: Icon, onOpen }: {
  title: string; value: number; note: string; icon: LucideIcon; onOpen: () => void
}) {
  return (
    <Card className="cursor-pointer transition-colors hover:bg-accent/40" onClick={onOpen}>
      <CardHeader>
        <CardDescription>{title}</CardDescription>
        <CardTitle className="text-3xl font-semibold tabular-nums">{value.toLocaleString("id-ID")}</CardTitle>
        <CardAction><Icon className="size-4 text-muted-foreground" /></CardAction>
      </CardHeader>
      <CardFooter className="text-xs text-muted-foreground">{note}</CardFooter>
    </Card>
  )
}

function Distribution({ title, description, items, onOpen }: {
  title: string; description: string; items: DashboardItem[]; onOpen: (item: DashboardItem) => void
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        {items.length ? (
          <ChartContainer config={chartConfig} className="aspect-auto w-full" style={{ height: Math.max(120, items.length * 38) }}>
            <BarChart data={items} layout="vertical" margin={{ left: 0, right: 36 }} barCategoryGap={6}>
              <YAxis
                dataKey="label"
                type="category"
                width={176}
                tickLine={false}
                axisLine={false}
                tickFormatter={(value: string) => (value.length > 24 ? `${value.slice(0, 23)}…` : value)}
              />
              <XAxis type="number" dataKey="count" hide allowDecimals={false} />
              <ChartTooltip cursor={{ fill: "var(--muted)" }} content={<ChartTooltipContent hideIndicator />} />
              <Bar
                dataKey="count"
                fill="var(--color-count)"
                radius={4}
                className="cursor-pointer"
                onClick={(data) => onOpen(data.payload as DashboardItem)}
              >
                <LabelList dataKey="count" position="right" className="fill-foreground text-xs tabular-nums" />
              </Bar>
            </BarChart>
          </ChartContainer>
        ) : (
          <Empty className="py-8">
            <EmptyHeader>
              <EmptyTitle className="text-sm">Belum ada data</EmptyTitle>
              <EmptyDescription>Ubah filter atau jalankan pencarian.</EmptyDescription>
            </EmptyHeader>
          </Empty>
        )}
      </CardContent>
    </Card>
  )
}

export default function DashboardPage() {
  const api = useApi()
  const meta = useMeta()
  const navigate = useNavigate()
  const openSubset = useSession((s) => s.openSubset)
  const [source, setSource] = React.useState("")
  const [days, setDays] = React.useState("0")
  const query = useQuery({
    queryKey: ["dashboard", source, days],
    queryFn: () => api.dashboard({ source, days: Number(days) }),
  })
  const data = query.data
  const open = (keys: string[], title: string) => {
    openSubset(keys, title)
    navigate("/")
  }
  const portals = [{ label: "Semua portal", value: "" }, ...Object.entries(meta.data?.portals ?? {}).map(([value, label]) => ({ label, value }))]

  return (
    <div className="flex flex-col gap-4 p-4 md:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-2xl font-semibold tracking-tight">Dashboard</h2>
          <p className="text-sm text-muted-foreground">
            Arsip lokal{data?.lastSeen ? ` · terakhir diperbarui ${new Date(data.lastSeen).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" })}` : ""}.
            Klik angka atau batang untuk membuka daftarnya.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Select items={portals} value={source} onValueChange={(v) => setSource(String(v ?? ""))}>
            <SelectTrigger className="w-40"><SelectValue /></SelectTrigger>
            <SelectContent><SelectGroup>{portals.map((p) => <SelectItem key={p.value} value={p.value}>{p.label}</SelectItem>)}</SelectGroup></SelectContent>
          </Select>
          <ToggleGroup variant="outline" value={[days]} onValueChange={(v) => v[0] && setDays(v[0])}>
            <ToggleGroupItem value="0">Semua</ToggleGroupItem>
            <ToggleGroupItem value="1">Hari ini</ToggleGroupItem>
            <ToggleGroupItem value="7">7 hari</ToggleGroupItem>
            <ToggleGroupItem value="30">30 hari</ToggleGroupItem>
          </ToggleGroup>
          <Button variant="outline" disabled={!data?.totals.all} onClick={() => data && open(data.keys.all, "Pilihan dashboard")}>
            <FolderOpenIcon data-icon="inline-start" />
            Buka di tabel
          </Button>
        </div>
      </div>

      {!data ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-32 rounded-xl" />)}
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Kpi title="Lowongan unik" value={data.totals.all} note="Sesuai filter di atas" icon={LayersIcon} onOpen={() => open(data.keys.all, "Semua lowongan")} />
            <Kpi title="Tutup dalam 7 hari" value={data.totals.soon} note="Termasuk hari ini" icon={CalendarClockIcon} onOpen={() => open(data.keys.soon, "Tutup dalam 7 hari")} />
            <Kpi title="Kedaluwarsa" value={data.totals.expired} note="Batas lamaran sudah lewat" icon={CalendarX2Icon} onOpen={() => open(data.keys.expired, "Kedaluwarsa")} />
            <Kpi title="Tanpa tanggal" value={data.totals.unknown} note="Tenggat belum diketahui" icon={CircleHelpIcon} onOpen={() => open(data.keys.unknown, "Tanpa tanggal")} />
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Distribution title="Perusahaan teratas" description="Jumlah lowongan per perusahaan · lima teratas" items={data.companies} onOpen={(i) => open(i.keys, i.label)} />
            <Distribution title="Keahlian yang dicari" description={`${data.skillJobs} lowongan mencantumkan keahlian`} items={data.skills} onOpen={(i) => open(i.keys, i.label)} />
            <Distribution title="Sumber lowongan" description="Lowongan unik per portal" items={data.portals} onOpen={(i) => open(i.keys, i.label)} />
            <Distribution title="Gaji minimum per bulan" description={`${data.salaryJobs} dari ${data.totals.all} lowongan punya batas bawah gaji bulanan (IDR)`} items={data.salaries} onOpen={(i) => open(i.keys, i.label)} />
          </div>
        </>
      )}
    </div>
  )
}
