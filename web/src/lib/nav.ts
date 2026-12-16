import {
  BookmarkIcon, ClipboardCheckIcon, FileUserIcon, HistoryIcon, LayoutDashboardIcon, ScrollTextIcon, SearchIcon,
  type LucideIcon,
} from "lucide-react"

export type NavItem = {
  to: string
  title: string
  description: string
  icon: LucideIcon
  group: "Lowongan" | "Wawasan" | "Karier"
  shortcut: string
}

export const NAV: NavItem[] = [
  { to: "/", title: "Pencarian", description: "Cari dari tujuh portal sekaligus dan bandingkan peluang.", icon: SearchIcon, group: "Lowongan", shortcut: "1" },
  { to: "/favorit", title: "Favorit", description: "Lowongan yang Anda tandai untuk ditinjau lagi.", icon: BookmarkIcon, group: "Lowongan", shortcut: "2" },
  { to: "/lamaran", title: "Lamaran", description: "Pantau tahap setiap lamaran dari disiapkan hingga diterima.", icon: ClipboardCheckIcon, group: "Lowongan", shortcut: "3" },
  { to: "/dashboard", title: "Dashboard", description: "Ringkasan arsip lowongan: tenggat, perusahaan, keahlian, dan gaji.", icon: LayoutDashboardIcon, group: "Wawasan", shortcut: "4" },
  { to: "/riwayat", title: "Riwayat", description: "30 pencarian terakhir, bisa dibuka tanpa internet.", icon: HistoryIcon, group: "Wawasan", shortcut: "5" },
  { to: "/log", title: "Log aktivitas", description: "Jejak proses pencarian, status portal, dan kendala.", icon: ScrollTextIcon, group: "Wawasan", shortcut: "6" },
  { to: "/cv", title: "Buat CV", description: "Susun CV ramah ATS dengan pratinjau A4 langsung.", icon: FileUserIcon, group: "Karier", shortcut: "7" },
]
