import * as React from "react"
import { useQueryClient } from "@tanstack/react-query"

import type { Api } from "@/lib/api"
import type { Resume, ResumeRecord } from "@/lib/types"

export const resumesQueryKey = ["resumes"] as const

type Drafts = Record<string, ResumeRecord>

/**
 * Satu simpan aktif per tab. Draft hidup di tingkat aplikasi dan dipisah per CV, agar navigasi
 * atau berpindah CV tidak membatalkan simpan yang tertunda.
 */
export function useResumeDraft(api: Api | undefined, canSave: boolean) {
  const client = useQueryClient()
  const [drafts, setDrafts] = React.useState<Drafts>({})
  const [failed, setFailed] = React.useState<Drafts>({})
  const [saving, setSaving] = React.useState(false)
  const next = Object.values(drafts).find((draft) => failed[draft.id] !== draft)

  React.useEffect(() => {
    if (!api || !canSave || !next || saving) return

    const timer = window.setTimeout(async () => {
      setSaving(true)
      try {
        await api.saveResume(next)
        client.setQueryData<ResumeRecord[]>(resumesQueryKey, (list) => list?.map((r) => (r.id === next.id ? next : r)))
        // Respons hanya menyelesaikan snapshot yang dikirim; edit yang lebih baru tetap menunggu.
        setDrafts((all) => (all[next.id] === next ? without(all, next.id) : all))
      } catch {
        setFailed((all) => ({ ...all, [next.id]: next }))
      } finally {
        setSaving(false)
      }
    }, 600)
    return () => window.clearTimeout(timer)
  }, [api, canSave, client, next, saving])

  const hasDraft = Object.keys(drafts).length > 0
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
    drafts,
    hasFailed: (id: string) => id in drafts && failed[id] === drafts[id],
    update: (base: ResumeRecord, patch: { label?: string; resume?: Partial<Resume> }) =>
      setDrafts((all) => {
        const latest = all[base.id] ?? base
        return {
          ...all,
          [base.id]: { ...latest, label: patch.label ?? latest.label, resume: { ...latest.resume, ...patch.resume } },
        }
      }),
    discard: (id: string) => setDrafts((all) => without(all, id)),
    retry: () => setFailed({}),
  }
}

function without(all: Drafts, id: string) {
  return Object.fromEntries(Object.entries(all).filter(([key]) => key !== id))
}

export const ResumeDraftContext = React.createContext<ReturnType<typeof useResumeDraft> | null>(null)
