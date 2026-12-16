import * as React from "react"
import { FileCheck2Icon, MonitorIcon, MoonIcon, SearchIcon, SunIcon } from "lucide-react"
import { useLocation, useNavigate } from "react-router"

import { useTheme } from "@/components/theme-provider"
import { Button } from "@/components/ui/button"
import {
  CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList, CommandSeparator, CommandShortcut,
} from "@/components/ui/command"
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuLabel, DropdownMenuRadioGroup,
  DropdownMenuRadioItem, DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu"
import { Kbd, KbdGroup } from "@/components/ui/kbd"
import { Separator } from "@/components/ui/separator"
import { SidebarTrigger } from "@/components/ui/sidebar"
import { NAV } from "@/lib/nav"
import { useSession } from "@/lib/store"

export function ThemeToggle() {
  const { theme, setTheme } = useTheme()
  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="ghost" size="icon" aria-label="Ganti tema" />}>
        <SunIcon className="scale-100 rotate-0 transition-all dark:scale-0 dark:-rotate-90" />
        <MoonIcon className="absolute scale-0 rotate-90 transition-all dark:scale-100 dark:rotate-0" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-40">
        <DropdownMenuGroup>
          <DropdownMenuLabel>Tema</DropdownMenuLabel>
          <DropdownMenuRadioGroup value={theme} onValueChange={(value) => setTheme(value as typeof theme)}>
            <DropdownMenuRadioItem value="light">
              <SunIcon />
              Terang
            </DropdownMenuRadioItem>
            <DropdownMenuRadioItem value="dark">
              <MoonIcon />
              Gelap
            </DropdownMenuRadioItem>
            <DropdownMenuRadioItem value="system">
              <MonitorIcon />
              Ikuti sistem
            </DropdownMenuRadioItem>
          </DropdownMenuRadioGroup>
        </DropdownMenuGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export function CommandMenu({ open, onOpenChange, onOpenCv }: {
  open: boolean
  onOpenChange: (open: boolean) => void
  onOpenCv: () => void
}) {
  const navigate = useNavigate()
  const { setTheme } = useTheme()
  const run = (action: () => void) => {
    onOpenChange(false)
    action()
  }
  return (
    <CommandDialog open={open} onOpenChange={onOpenChange} title="Perintah" description="Cari halaman atau tindakan">
      <CommandInput placeholder="Ketik halaman atau perintah…" />
      <CommandList>
        <CommandEmpty>Tidak ada hasil.</CommandEmpty>
        <CommandGroup heading="Halaman">
          {NAV.map((item) => (
            <CommandItem key={item.to} onSelect={() => run(() => navigate(item.to))}>
              <item.icon />
              {item.title}
              <CommandShortcut>Alt {item.shortcut}</CommandShortcut>
            </CommandItem>
          ))}
        </CommandGroup>
        <CommandSeparator />
        <CommandGroup heading="Tindakan">
          <CommandItem onSelect={() => run(onOpenCv)}>
            <FileCheck2Icon />
            Cocokkan CV
          </CommandItem>
          <CommandItem onSelect={() => run(() => setTheme("light"))}>
            <SunIcon />
            Tema terang
          </CommandItem>
          <CommandItem onSelect={() => run(() => setTheme("dark"))}>
            <MoonIcon />
            Tema gelap
          </CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  )
}

export function SiteHeader({ onOpenCommand, onOpenCv }: { onOpenCommand: () => void; onOpenCv: () => void }) {
  const { pathname } = useLocation()
  const cv = useSession((s) => s.cv)
  const page = NAV.find((n) => (n.to === "/" ? pathname === "/" : pathname.startsWith(n.to))) ?? NAV[0]
  return (
    <header className="sticky top-0 z-10 flex h-14 shrink-0 items-center gap-2 rounded-t-xl border-b bg-background/80 px-4 backdrop-blur">
      <SidebarTrigger className="-ml-1" />
      <Separator orientation="vertical" className="mr-1 data-[orientation=vertical]:h-4" />
      <div className="flex min-w-0 items-center gap-2">
        <page.icon className="size-4 text-muted-foreground" />
        <h1 className="truncate text-sm font-medium">{page.title}</h1>
      </div>
      <div className="ml-auto flex items-center gap-1.5">
        <Button variant="outline" className="hidden w-56 justify-start text-muted-foreground md:flex" onClick={onOpenCommand}>
          <SearchIcon data-icon="inline-start" />
          Cari perintah…
          <KbdGroup className="ml-auto">
            <Kbd>Ctrl</Kbd>
            <Kbd>K</Kbd>
          </KbdGroup>
        </Button>
        <Button variant={cv ? "secondary" : "outline"} onClick={onOpenCv}>
          <FileCheck2Icon data-icon="inline-start" />
          {cv ? "CV aktif" : "Cocokkan CV"}
        </Button>
        <ThemeToggle />
      </div>
    </header>
  )
}

export function useShortcuts(onCommand: () => void) {
  const navigate = useNavigate()
  React.useEffect(() => {
    const handle = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault()
        onCommand()
        return
      }
      if (event.altKey && !event.ctrlKey) {
        const item = NAV.find((n) => n.shortcut === event.key)
        if (item) {
          event.preventDefault()
          navigate(item.to)
        }
      }
    }
    window.addEventListener("keydown", handle)
    return () => window.removeEventListener("keydown", handle)
  }, [navigate, onCommand])
}
