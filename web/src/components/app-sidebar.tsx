import { BriefcaseBusinessIcon, FileCheck2Icon, FlaskConicalIcon } from "lucide-react"
import { NavLink, useLocation } from "react-router"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupContent, SidebarGroupLabel, SidebarHeader,
  SidebarMenu, SidebarMenuBadge, SidebarMenuButton, SidebarMenuItem, SidebarRail,
} from "@/components/ui/sidebar"
import { NAV } from "@/lib/nav"
import { backendMissing } from "@/lib/api"
import { useApi, useLibrary } from "@/lib/queries"
import { useSession } from "@/lib/store"

export function AppSidebar({ onOpenCv }: { onOpenCv: () => void }) {
  const { pathname } = useLocation()
  const api = useApi()
  const library = useLibrary()
  const cv = useSession((s) => s.cv)
  const records = library.data ?? []
  const counts: Record<string, number> = {
    "/favorit": records.filter((r) => r.favorite).length,
    "/lamaran": records.filter((r) => r.stage).length,
  }
  const groups = [...new Set(NAV.map((n) => n.group))]

  return (
    <Sidebar collapsible="icon" variant="inset">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" render={<NavLink to="/" />} tooltip="LokerDesk">
              <div className="flex aspect-square size-8 items-center justify-center rounded-lg bg-sidebar-primary text-sidebar-primary-foreground">
                <BriefcaseBusinessIcon />
              </div>
              <div className="grid flex-1 text-left leading-tight">
                <span className="truncate font-semibold">LokerDesk</span>
                <span className="truncate text-xs text-muted-foreground">Pencarian lowongan · v6</span>
              </div>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>
      <SidebarContent>
        {groups.map((group) => (
          <SidebarGroup key={group}>
            <SidebarGroupLabel>{group}</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {NAV.filter((n) => n.group === group).map((item) => (
                  <SidebarMenuItem key={item.to}>
                    <SidebarMenuButton
                      render={<NavLink to={item.to} end />}
                      isActive={item.to === "/" ? pathname === "/" : pathname.startsWith(item.to)}
                      tooltip={item.title}
                    >
                      <item.icon />
                      <span>{item.title}</span>
                    </SidebarMenuButton>
                    {counts[item.to] ? <SidebarMenuBadge>{counts[item.to]}</SidebarMenuBadge> : null}
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        ))}
      </SidebarContent>
      <SidebarFooter>
        <div className="flex flex-col gap-2 rounded-lg border bg-sidebar-accent/40 p-3 group-data-[collapsible=icon]:hidden">
          <div className="flex items-center gap-2 text-sm font-medium">
            <FileCheck2Icon className="size-4 text-muted-foreground" />
            Pencocokan CV
            <Badge variant={cv ? "default" : "outline"} className="ml-auto">
              {cv ? "Aktif" : "Mati"}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            {cv ? "Skor kecocokan tampil di tabel lowongan." : "Unggah CV untuk melihat skor kecocokan setiap lowongan."}
          </p>
          <Button size="sm" variant="outline" onClick={onOpenCv}>
            {cv ? "Ubah CV" : "Cocokkan CV"}
          </Button>
        </div>
        {api.mode === "demo" ? (
          <Badge variant="secondary" className="mx-2 mb-1 w-fit group-data-[collapsible=icon]:hidden">
            <FlaskConicalIcon data-icon="inline-start" />
            Mode demo · data fiktif
          </Badge>
        ) : null}
        {api.mode === "demo" && backendMissing ? (
          <p className="mx-2 mb-1 text-xs text-muted-foreground group-data-[collapsible=icon]:hidden">
            Backend belum berjalan. Jalankan <code className="font-mono">python server.py</code> atau
            MULAI WEB.bat; halaman tersambung otomatis.
          </p>
        ) : null}
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  )
}
