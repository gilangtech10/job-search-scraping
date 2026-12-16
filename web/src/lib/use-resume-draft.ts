import * as React from "react"
import { useQueryClient } from "@tanstack/react-query"

import type { Api } from "@/lib/api"
import type { Resume } from "@/lib/types"

export const resumeQueryKey = ["resume"] as const

/** Satu simpan aktif per tab. Draft hidup di tingkat aplikasi agar navigasi tidak membatalkan simpan. */
export function useResumeDraft(api: Api | undefined, canSave: boolean) {
  const client = useQueryClient()
  const [draft, setDraft] = React.useState<Resume | null>(null)
  const [saving, setSaving] = React.useState(false)
  const [failedDraft, setFailedDraft] = React.useState<Resume | null>(null)

  React.useEffect(() => {
    if (!api || !canSave || !draft || saving || draft === failedDraft) return

    const timer = window.setTimeout(async () => {
      setSaving(true)
      try {
        await api.saveResume(draft)
        client.setQueryData(resumeQueryKey, draft)
        // Respons hanya menyelesaikan snapshot yang dikirim; edit yang lebih baru tetap menunggu.
        setDraft((latest) => latest === draft ? null : latest)
      } catch {
        setFailedDraft(draft)
      } finally {
        setSaving(false)
      }
    }, 600)
    return () => window.clearTimeout(timer)
  }, [api, canSave, client, draft, failedDraft, saving])

  const hasDraft = draft !== null
  React.useEffect(() => {
    if (!hasDraft) return
    const warnUnsaved = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = ""
    }
    window.addEventListener("beforeunload", warnUnsaved)
    return () => window.removeEventListener("beforeunload", warnUnsaved)
  }, [hasDraft])

  return {
    draft,
    failed: hasDraft && failedDraft === draft,
    update: (base: Resume, patch: Partial<Resume>) => {
      setFailedDraft(null)
      setDraft((latest) => ({ ...(latest ?? base), ...patch }))
    },
    retry: () => setFailedDraft(null),
  }
}

export const ResumeDraftContext = React.createContext<ReturnType<typeof useResumeDraft> | null>(null)
