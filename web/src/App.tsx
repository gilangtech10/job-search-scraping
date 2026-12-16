import * as React from "react"
import { createHashRouter, Outlet, RouterProvider } from "react-router"

import { AppSidebar } from "@/components/app-sidebar"
import { CvDialog } from "@/components/cv-dialog"
import { CommandMenu, SiteHeader, useShortcuts } from "@/components/site-header"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Input } from "@/components/ui/input"
import { SidebarInset, SidebarProvider } from "@/components/ui/sidebar"
import { Spinner } from "@/components/ui/spinner"
import { ApiError, getApi, SIGN_IN_REQUIRED, signIn } from "@/lib/api"
import { ApiContext } from "@/lib/queries"
import { ResumeDraftContext, useResumeDraft } from "@/lib/use-resume-draft"
import SearchPage from "@/pages/search"

function Layout() {
  const [command, setCommand] = React.useState(false)
  const [cvOpen, setCvOpen] = React.useState(false)
  const openCommand = React.useCallback(() => setCommand(true), [])
  useShortcuts(openCommand)
  return (
    <SidebarProvider>
      <AppSidebar onOpenCv={() => setCvOpen(true)} />
      <SidebarInset className="min-w-0">
        <SiteHeader onOpenCommand={openCommand} onOpenCv={() => setCvOpen(true)} />
        <div className="flex min-w-0 flex-1 flex-col">
          <Outlet />
        </div>
      </SidebarInset>
      <CommandMenu open={command} onOpenChange={setCommand} onOpenCv={() => setCvOpen(true)} />
      <CvDialog open={cvOpen} onOpenChange={setCvOpen} />
    </SidebarProvider>
  )
}

// Hash router: berjalan sama baiknya di server lokal, hosting statis, maupun pratinjau.
// Halaman selain Pencarian dimuat saat pertama dibuka agar bundle awal tetap kecil
// (mis. recharts hanya diunduh untuk Dashboard).
const page = (load: () => Promise<{ default: React.ComponentType }>) =>
  async () => ({ Component: (await load()).default })

function PageLoading() {
  return (
    <div className="flex min-h-svh items-center justify-center gap-2 text-sm text-muted-foreground">
      <Spinner />
      Memuat halaman…
    </div>
  )
}

const router = createHashRouter([
  {
    element: <Layout />,
    HydrateFallback: PageLoading,
    children: [
      { path: "/", element: <SearchPage /> },
      { path: "/favorit", lazy: page(() => import("@/pages/favorites")) },
      { path: "/lamaran", lazy: page(() => import("@/pages/applications")) },
      { path: "/dashboard", lazy: page(() => import("@/pages/dashboard")) },
      { path: "/riwayat", lazy: page(() => import("@/pages/history")) },
      { path: "/log", lazy: page(() => import("@/pages/log")) },
      { path: "/cv", lazy: page(() => import("@/pages/resume")) },
    ],
  },
])

function SignIn({ onSuccess }: { onSuccess: () => void }) {
  const [pending, setPending] = React.useState(false)
  const [failure, setFailure] = React.useState<"invalid" | "network" | null>(null)
  const invalid = failure === "invalid"

  async function submit(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    const code = new FormData(event.currentTarget).get("code")
    if (typeof code !== "string" || !code || pending) return
    setPending(true)
    setFailure(null)
    try {
      await signIn(code)
      onSuccess()
    } catch (error) {
      setFailure(error instanceof ApiError && error.status === 401 ? "invalid" : "network")
    } finally {
      setPending(false)
    }
  }

  return (
    <main className="grid min-h-svh place-items-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle><h1>Masuk ke LokerDesk</h1></CardTitle>
          <CardDescription>Masukkan kode akses dari pengelola server.</CardDescription>
        </CardHeader>
        <CardContent>
          <form method="post" onSubmit={submit}>
            <FieldGroup>
              <Field data-invalid={invalid || undefined}>
                <FieldLabel htmlFor="access-code">Kode akses</FieldLabel>
                <Input id="access-code" name="code" type="password" autoComplete="off" required
                  aria-invalid={invalid || undefined} aria-describedby={failure ? "sign-in-error" : undefined} />
                {failure ? <FieldError id="sign-in-error">
                  {invalid ? "Kode akses tidak valid." : "Tidak bisa masuk. Periksa koneksi lalu coba lagi."}
                </FieldError> : null}
              </Field>
              <Button type="submit" disabled={pending}>
                {pending ? <Spinner data-icon="inline-start" /> : null}
                {pending ? "Memeriksa…" : "Masuk"}
              </Button>
            </FieldGroup>
          </form>
        </CardContent>
      </Card>
    </main>
  )
}

export default function App() {
  const [connection, setConnection] = React.useState<Awaited<ReturnType<typeof getApi>> | null>(null)
  const [needsSignIn, setNeedsSignIn] = React.useState(false)
  const resumeDraft = useResumeDraft(connection?.api, !needsSignIn)
  React.useEffect(() => {
    getApi().then((result) => {
      setNeedsSignIn(result.needsSignIn)
      setConnection(result)
    })
    const requireSignIn = () => setNeedsSignIn(true)
    window.addEventListener(SIGN_IN_REQUIRED, requireSignIn)
    return () => window.removeEventListener(SIGN_IN_REQUIRED, requireSignIn)
  }, [])
  if (!connection) {
    return (
      <div className="flex min-h-svh items-center justify-center gap-2 text-sm text-muted-foreground">
        <Spinner />
        Memuat LokerDesk…
      </div>
    )
  }
  if (needsSignIn) {
    return <SignIn onSuccess={() => {
      resumeDraft.retry()
      setNeedsSignIn(false)
    }} />
  }
  return (
    <ApiContext.Provider value={connection.api}>
      <ResumeDraftContext.Provider value={resumeDraft}>
        <RouterProvider router={router} />
      </ResumeDraftContext.Provider>
    </ApiContext.Provider>
  )
}
