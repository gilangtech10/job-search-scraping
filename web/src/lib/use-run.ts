import * as React from "react"
import { useQuery, useQueryClient } from "@tanstack/react-query"

import { ApiError } from "@/lib/api"
import { useApi } from "@/lib/queries"
import type { Run } from "@/lib/types"

/**
 * Pantau proses pencarian/detail di server; panggil onFinish sekali saat selesai.
 * Bila proses tidak lagi dikenal server (404, mis. server dimulai ulang), panggil onLost
 * sekali dan berhenti memantau, alih-alih bertanya terus tanpa akhir.
 */
export function useRun(runId: string | null, onFinish: (run: Run) => void, onLost?: (runId: string) => void) {
  const api = useApi()
  const client = useQueryClient()
  const finished = React.useRef<string | null>(null)
  const query = useQuery({
    queryKey: ["run", runId],
    queryFn: () => api.run(runId!),
    enabled: Boolean(runId),
    retry: (count, error) => !(error instanceof ApiError && error.status === 404) && count < 3,
    refetchInterval: (q) => {
      if (q.state.error) return false
      return q.state.data?.status === "running" || !q.state.data ? 700 : false
    },
  })
  const run = query.data
  const lost = query.error instanceof ApiError && query.error.status === 404
  React.useEffect(() => {
    if (run && run.status !== "running" && finished.current !== run.id) {
      finished.current = run.id
      onFinish(run)
      for (const key of ["archive", "history", "dashboard", "library", "logs"]) client.invalidateQueries({ queryKey: [key] })
    }
  }, [run, onFinish, client])
  React.useEffect(() => {
    if (lost && runId && finished.current !== runId) {
      finished.current = runId
      onLost?.(runId)
    }
  }, [lost, runId, onLost])
  return lost ? undefined : run
}
